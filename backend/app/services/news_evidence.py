import re
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import NewsEvidenceArticle
from app.services.embeddings import embed_cached_documents, embed_texts, embedding_status
from app.services.reference_service import cosine_similarity
from app.services.text_segmentation import split_sentences

_TOKEN_RE = re.compile(r"[a-z0-9]{2,}")


_STOPWORDS = frozenset({
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "by", "for", "from",
    "has", "have", "had", "he", "her", "hers", "him", "his", "in", "into", "is", "it",
    "its", "of", "on", "or", "our", "she", "that", "the", "their", "them", "they", "this",
    "to", "was", "were", "will", "with", "who", "whom", "whose",
})


def _tokenize_significant(value: str) -> set[str]:
    raw = set(_TOKEN_RE.findall(value.casefold()))
    significant = raw - _STOPWORDS
    return significant or raw


def _split_sentences(value: str) -> list[str]:
    sentences = split_sentences(value)
    return sentences or ([value.strip()] if value.strip() else [])


def _best_matching_passage(query_tokens: set[str], title: str, content: str) -> tuple[str, float]:
    sentences = _split_sentences(content)
    best_sentence = content.strip()
    best_overlap = -1.0
    for sentence in sentences:
        sent_tokens = _tokenize_significant(sentence)
        overlap = len(query_tokens & sent_tokens) / max(1, len(query_tokens))
        if overlap > best_overlap:
            best_overlap = overlap
            best_sentence = sentence
    if best_overlap <= 0 and title.strip():
        title_tokens = _tokenize_significant(title)
        if query_tokens & title_tokens:
            return title.strip(), len(query_tokens & title_tokens) / max(1, len(query_tokens))
    return best_sentence, max(0.0, best_overlap)


def _passes_relevance_gate(query_tokens: set[str], matched_tokens: int) -> bool:
    if matched_tokens <= 0:
        return False
    # Avoid sending loosely overlapping unrelated claims (e.g. matching only "Indian")
    # to NLI models, which can emit high-confidence false contradictions on unrelated pairs.
    if len(query_tokens) >= 4:
        return matched_tokens >= 2 and (matched_tokens / len(query_tokens)) >= 0.30
    return True


def load_approved_news_articles(db: Session) -> list[NewsEvidenceArticle]:
    return list(
        db.scalars(
            select(NewsEvidenceArticle)
            .where(
                NewsEvidenceArticle.review_status == "approved",
                NewsEvidenceArticle.correction_status == "none_known",
                NewsEvidenceArticle.source_type.in_(("official_statement", "independent_reporting")),
            )
            .order_by(NewsEvidenceArticle.publication_timestamp.desc())
            .limit(1000)
        ).all()
    )


def select_news_candidates(
    records: list[NewsEvidenceArticle],
    query: str,
) -> list[tuple[float, float, NewsEvidenceArticle, str, str]]:
    if not records:
        return []
    query_tokens = _tokenize_significant(query)
    if not query_tokens:
        return []
    candidates = []
    for record in records:
        text = f"{record.title} {record.content}"
        tokens = _tokenize_significant(text)
        matched = len(query_tokens & tokens)
        if not _passes_relevance_gate(query_tokens, matched):
            continue
        lexical = matched / max(1, len(query_tokens))
        passage, passage_overlap = _best_matching_passage(query_tokens, record.title, record.content)
        candidates.append((max(lexical, passage_overlap), lexical, record, text, passage))
    candidates.sort(key=lambda result: (result[0], result[1]), reverse=True)
    return candidates[:100]


def search_approved_news_articles(
    db: Session,
    query: str,
    *,
    top_k: int,
    approved_articles: list[NewsEvidenceArticle] | None = None,
    query_vector: list[float] | None = None,
    preselected_candidates: list[tuple[float, float, NewsEvidenceArticle, str, str]] | None = None,
) -> list[dict]:
    records = approved_articles if approved_articles is not None else load_approved_news_articles(db)
    candidates = (
        preselected_candidates
        if preselected_candidates is not None
        else select_news_candidates(records, query)
    )
    if not candidates:
        return []

    semantic_available = embedding_status()["status"] != "unavailable"
    if semantic_available:
        active_query_vector = (
            query_vector if query_vector is not None else embed_texts([query])[0]
        )
        doc_vectors = embed_cached_documents(
            [(f"news:{record.content_hash}", text) for _, _, record, text, _ in candidates],
            embed_fn=embed_texts,
        )
    else:
        active_query_vector = []
        doc_vectors = []

    ranked = []
    for index, (best_lex, lexical, record, _, passage) in enumerate(candidates):
        semantic = (
            cosine_similarity(active_query_vector, doc_vectors[index])
            if semantic_available
            else 0.0
        )
        score = 0.55 * best_lex + 0.45 * max(0.0, semantic)
        if score <= 0:
            continue
        ranked.append((score, lexical, record, passage))
    ranked.sort(key=lambda result: (result[0], result[1]), reverse=True)

    results = []
    for score, _, record, passage in ranked[:top_k]:
        results.append({
            "news_article_id": record.id,
            "source_name": record.source_name,
            "source_url": record.source_url,
            "source_type": record.source_type,
            "title": record.title,
            "content": record.content,
            "matched_passage": passage,
            "assessment_text": passage,
            "similarity": round(score, 6),
            "publication_timestamp": record.publication_timestamp,
            "retrieval_timestamp": record.retrieval_timestamp,
            "content_hash": record.content_hash,
            "correction_status": record.correction_status,
            "domain": (urlparse(record.source_url).hostname or "").casefold(),
        })
    return results


def article_citation(article: dict) -> dict:
    published_at = article["publication_timestamp"]
    retrieved_at = article["retrieval_timestamp"]
    return {
        "article_id": article["news_article_id"],
        "title": article["title"],
        "authority": article["source_name"],
        "source_url": article["source_url"],
        "source_type": article["source_type"],
        "published_at": published_at.isoformat() if published_at else None,
        "retrieved_at": retrieved_at.isoformat() if retrieved_at else None,
        "content_sha256": article["content_hash"],
        "snippet": article.get("matched_passage") or article["content"],
        "correction_status": article["correction_status"],
        "domain": article["domain"],
        "citation_type": "news_article",
    }
