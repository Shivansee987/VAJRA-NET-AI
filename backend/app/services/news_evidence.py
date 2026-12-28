import re
from urllib.parse import urlparse

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import NewsEvidenceArticle
from app.services.embeddings import embed_texts, embedding_status
from app.services.reference_service import cosine_similarity


def search_approved_news_articles(db: Session, query: str, *, top_k: int) -> list[dict]:
    records = db.scalars(
        select(NewsEvidenceArticle)
        .where(
            NewsEvidenceArticle.review_status == "approved",
            NewsEvidenceArticle.correction_status == "none_known",
            NewsEvidenceArticle.source_type.in_(("official_statement", "independent_reporting")),
        )
        .order_by(NewsEvidenceArticle.publication_timestamp.desc())
        .limit(1000)
    ).all()
    if not records:
        return []

    def tokenize(value: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]{2,}", value.casefold()))

    query_tokens = tokenize(query)
    candidates = []
    for record in records:
        text = f"{record.title} {record.content}"
        tokens = tokenize(text)
        lexical = len(query_tokens & tokens) / max(1, len(query_tokens))
        if lexical > 0:
            candidates.append((lexical, record, text))
    candidates.sort(key=lambda result: result[0], reverse=True)
    candidates = candidates[:100]
    if not candidates:
        return []

    semantic_available = embedding_status()["status"] != "unavailable"
    vectors = embed_texts([query] + [text for _, _, text in candidates]) if semantic_available else []
    ranked = []
    for index, (lexical, record, _) in enumerate(candidates):
        semantic = cosine_similarity(vectors[0], vectors[index + 1]) if semantic_available else 0.0
        score = 0.55 * lexical + 0.45 * max(0.0, semantic)
        if score <= 0:
            continue
        ranked.append((score, lexical, record))
    ranked.sort(key=lambda result: (result[0], result[1]), reverse=True)

    results = []
    for score, _, record in ranked[:top_k]:
        results.append({
            "news_article_id": record.id,
            "source_name": record.source_name,
            "source_url": record.source_url,
            "source_type": record.source_type,
            "title": record.title,
            "content": record.content,
            "assessment_text": f"{record.title}\n{record.content}",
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
        "snippet": article["content"],
        "correction_status": article["correction_status"],
        "domain": article["domain"],
        "citation_type": "news_article",
    }
