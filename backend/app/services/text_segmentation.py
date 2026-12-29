import re

_ABBREVIATIONS = frozenset({
    "mr", "mrs", "ms", "dr", "prof", "hon", "sh", "shri", "smt",
    "gen", "lt", "maj", "col", "brig", "capt", "cmdr", "adm", "radm", "vadm",
    "mshl", "sqn", "ldr", "wg", "flt", "sub", "hav", "nk", "sep", "retd",
    "no", "nos", "rs", "ref", "vol", "vs", "etc", "approx", "dept", "min",
    "govt", "hq", "hqs", "para", "sec", "cl", "art", "pt", "fig", "pg", "pp",
    "advt", "sr", "jr", "st", "mt", "ft",
    "jan", "feb", "mar", "apr", "jun", "jul", "aug", "sep", "sept", "oct", "nov", "dec",
})

_PARAGRAPH_SPLIT_RE = re.compile(r"\n[ \t]*\n+")
_BULLET_LINE_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s+")
_SENTENCE_CANDIDATE_RE = re.compile(r"([.!?]+[\"'”’)\]]*)\s+")
_WORD_BEFORE_DOT_RE = re.compile(r"([A-Za-z][A-Za-z.]*)$")


def _is_non_breaking_period(prefix: str, punctuation: str) -> bool:
    """Return True when punctuation looks like an abbreviation, rank, month, or initial."""
    if not punctuation.startswith(".") or len(punctuation.rstrip("\"'”’)]")) > 1:
        return False
    match = _WORD_BEFORE_DOT_RE.search(prefix)
    if not match:
        return False
    token = match.group(1)
    # Multi-dot abbreviations such as e.g., i.e., a.m., p.m., U.S., S.No., Ph.D.
    if "." in token:
        return True
    lowered = token.casefold()
    # Single-letter initials (e.g. V. Kamat, C. R. Patil)
    if len(token) == 1:
        return True
    return lowered in _ABBREVIATIONS


def _split_prose_block(block: str) -> list[str]:
    collapsed = re.sub(r"\s+", " ", block).strip()
    if not collapsed:
        return []
    sentences: list[str] = []
    start = 0
    for match in _SENTENCE_CANDIDATE_RE.finditer(collapsed):
        punct = match.group(1)
        punct_start = match.start(1)
        prefix = collapsed[start:punct_start]
        if _is_non_breaking_period(prefix, punct):
            continue
        candidate = collapsed[start : match.end(1)].strip()
        if candidate:
            sentences.append(candidate)
        start = match.end()
    remainder = collapsed[start:].strip()
    if remainder:
        sentences.append(remainder)
    return sentences


def _split_paragraph(paragraph: str) -> list[str]:
    lines = [line.strip() for line in paragraph.split("\n") if line.strip()]
    if not lines:
        return []
    # Treat bullet/numbered lists as separate entries while preserving wrapped continuations.
    if any(_BULLET_LINE_RE.match(line) for line in lines):
        items: list[str] = []
        current: list[str] = []
        for line in lines:
            if _BULLET_LINE_RE.match(line):
                if current:
                    items.append(" ".join(current))
                current = [_BULLET_LINE_RE.sub("", line, count=1).strip()]
            else:
                current.append(line)
        if current:
            items.append(" ".join(current))
        results: list[str] = []
        for item in items:
            results.extend(_split_prose_block(item))
        return results
    # Soft single-newline line wraps inside prose belong to the same sentence/paragraph.
    return _split_prose_block(" ".join(lines))


def split_sentences(text: str) -> list[str]:
    """Segment text into complete factual sentences without breaking wrapped lines or titles."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not normalized:
        return []
    results: list[str] = []
    for paragraph in _PARAGRAPH_SPLIT_RE.split(normalized):
        results.extend(_split_paragraph(paragraph))
    return results
