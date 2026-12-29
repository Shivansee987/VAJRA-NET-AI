import hashlib
import ipaddress
import json
import re
import socket
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from time import monotonic
from typing import Literal
from urllib.parse import urlparse
from xml.etree import ElementTree

import httpx
from pydantic import BaseModel, ConfigDict, Field, HttpUrl, ValidationError

from app.config import get_settings
from app.schemas import validate_public_https_url

MAX_FEED_BYTES = 2 * 1024 * 1024
MAX_FEED_ITEMS = 100
MAX_FEED_EXCERPT = 2000


class FeedConfigurationError(ValueError):
    pass


class FeedFetchError(RuntimeError):
    pass


class FeedSource(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id: str = Field(pattern=r"^[a-z0-9][a-z0-9_-]{1,63}$")
    name: str = Field(min_length=2, max_length=255)
    url: HttpUrl
    source_type: Literal["official_statement", "independent_reporting"]
    terms_url: HttpUrl | None = None


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []

    def handle_data(self, data: str) -> None:
        text = data.strip()
        if text:
            self.parts.append(text)


def _host_is_public(host: str) -> bool:
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def _validate_feed_url(url: HttpUrl, allowed_hosts: set[str]) -> str:
    parsed = urlparse(str(url))
    host = (parsed.hostname or "").casefold().rstrip(".")
    if (
        parsed.scheme != "https"
        or not host
        or parsed.username
        or parsed.password
        or parsed.port not in (None, 443)
        or host not in allowed_hosts
        or not _host_is_public(host)
        or host == "localhost"
        or host.endswith((".localhost", ".local", ".internal"))
    ):
        raise FeedConfigurationError("Feed URL is not an allowed public HTTPS endpoint.")
    try:
        addresses = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    except OSError as error:
        raise FeedFetchError("The configured feed hostname could not be resolved.") from error
    if not addresses or any(not _host_is_public(result[4][0]) for result in addresses):
        raise FeedConfigurationError("The configured feed resolves to a private or reserved address.")
    return str(url)


def configured_feed_sources() -> list[FeedSource]:
    settings = get_settings()
    try:
        raw_sources = json.loads(settings.news_feed_sources_json)
        if not isinstance(raw_sources, list) or len(raw_sources) > 20:
            raise ValueError("NEWS_FEED_SOURCES_JSON must be a list of at most 20 sources.")
        sources = [FeedSource.model_validate(item) for item in raw_sources]
    except (json.JSONDecodeError, ValidationError, ValueError) as error:
        raise FeedConfigurationError("NEWS_FEED_SOURCES_JSON is invalid.") from error

    ids = [source.id for source in sources]
    if len(ids) != len(set(ids)):
        raise FeedConfigurationError("Configured news feed IDs must be unique.")
    for source in sources:
        if source.terms_url:
            _validate_feed_url(source.terms_url, {
                (urlparse(str(source.terms_url)).hostname or "").casefold().rstrip(".")
            })
        _validate_feed_url(source.url, settings.allowed_news_feed_hosts)
    return sources


def _tag_text(element: ElementTree.Element, *names: str) -> str:
    for node in element.iter():
        if node.tag.rsplit("}", 1)[-1].casefold() in names:
            if node.text and node.text.strip():
                return node.text.strip()
            if node.attrib.get("href"):
                return node.attrib["href"].strip()
    return ""


def _parse_timestamp(value: str) -> datetime | None:
    if not value:
        return None
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            timestamp = parsedate_to_datetime(value)
        except (TypeError, ValueError, OverflowError):
            return None
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return timestamp.astimezone(timezone.utc)


def _clean_excerpt(value: str) -> str:
    extractor = _TextExtractor()
    extractor.feed(value[:MAX_FEED_EXCERPT * 4])
    return re.sub(r"\s+", " ", " ".join(extractor.parts)).strip()[:MAX_FEED_EXCERPT]


def parse_feed_entries(content: bytes, source: FeedSource) -> tuple[list[dict], list[dict], dict[str, int]]:
    """Parse RSS/Atom XML into excerpt-bearing pending articles and headline-only discovery candidates.

    Linked article pages are never fetched, and headline-only entries never contain fabricated content.
    """
    if not content or len(content) > MAX_FEED_BYTES:
        raise FeedFetchError("Feed response was empty or exceeded the size limit.")
    normalized_content = content.lstrip(b"\xef\xbb\xbf")
    upper_content = normalized_content.upper()
    if b"<!DOCTYPE" in upper_content or b"<!ENTITY" in upper_content:
        raise FeedFetchError("Feed contains a prohibited DTD or entity declaration.")
    try:
        root = ElementTree.fromstring(normalized_content)
    except ElementTree.ParseError as error:
        raise FeedFetchError("Feed response was not valid RSS or Atom XML.") from error

    root_name = root.tag.rsplit("}", 1)[-1].casefold()
    if root_name == "feed":
        entries = [node for node in root if node.tag.rsplit("}", 1)[-1].casefold() == "entry"]
    elif root_name == "rss":
        entries = [
            node for parent in root
            if parent.tag.rsplit("}", 1)[-1].casefold() == "channel"
            for node in parent
            if node.tag.rsplit("}", 1)[-1].casefold() == "item"
        ]
    elif root_name == "rdf":
        entries = [node for node in root if node.tag.rsplit("}", 1)[-1].casefold() == "item"]
    else:
        raise FeedFetchError("Feed root element must be RSS or Atom.")

    articles: list[dict] = []
    discovery_candidates: list[dict] = []
    seen_hashes: set[str] = set()
    seen_discovery_hashes: set[str] = set()
    skipped_missing_excerpt = 0
    skipped_invalid_url = 0
    skipped_incomplete = 0
    for entry in entries[:MAX_FEED_ITEMS]:
        title = _tag_text(entry, "title")
        link = _tag_text(entry, "link")
        excerpt = _clean_excerpt(_tag_text(entry, "description", "summary", "content", "encoded"))
        if not title or not link:
            skipped_incomplete += 1
            continue
        try:
            canonical_url = str(validate_public_https_url(HttpUrl(link)))
        except (ValueError, ValidationError):
            skipped_invalid_url += 1
            continue
        publication_timestamp = _parse_timestamp(
            _tag_text(entry, "pubdate", "published", "updated", "date")
        )
        if not excerpt:
            skipped_missing_excerpt += 1
            discovery_hash = hashlib.sha256(canonical_url.encode("utf-8")).hexdigest()
            if discovery_hash in seen_discovery_hashes:
                continue
            seen_discovery_hashes.add(discovery_hash)
            discovery_candidates.append({
                "feed_id": source.id,
                "source_name": source.name,
                "source_type": source.source_type,
                "source_url": canonical_url,
                "title": title[:1000],
                "discovery_hash": discovery_hash,
                "publication_timestamp": publication_timestamp,
            })
            continue
        content_hash = hashlib.sha256(f"{title}\n{excerpt}".encode("utf-8")).hexdigest()
        if content_hash in seen_hashes:
            continue
        seen_hashes.add(content_hash)
        articles.append({
            "source_name": source.name,
            "source_url": canonical_url,
            "publication_timestamp": publication_timestamp,
            "title": title[:1000],
            "source_type": source.source_type,
            "ingestion_method": "rss",
            "content_hash": content_hash,
            "content": excerpt,
        })
    stats = {
        "total_entries": min(len(entries), MAX_FEED_ITEMS),
        "discovery_candidates": len(discovery_candidates),
        "skipped_missing_excerpt": skipped_missing_excerpt,
        "skipped_invalid_url": skipped_invalid_url,
        "skipped_incomplete": skipped_incomplete,
    }
    return articles, discovery_candidates, stats


def parse_feed_with_stats(content: bytes, source: FeedSource) -> tuple[list[dict], dict[str, int]]:
    articles, _, stats = parse_feed_entries(content, source)
    return articles, stats


def parse_feed(content: bytes, source: FeedSource) -> list[dict]:
    articles, _ = parse_feed_with_stats(content, source)
    return articles


def fetch_configured_feed_entries(source: FeedSource) -> tuple[list[dict], list[dict], dict[str, int]]:
    settings = get_settings()
    url = _validate_feed_url(source.url, settings.allowed_news_feed_hosts)
    deadline = monotonic() + 8.0
    try:
        with httpx.Client(
            timeout=httpx.Timeout(3.0, connect=2.0),
            follow_redirects=False,
            trust_env=False,
            headers={"User-Agent": "VAJRA-NET-AI/1.0 (public RSS ingestion; contact: project operator)"},
        ) as client:
            with client.stream("GET", url) as response:
                if response.is_redirect:
                    location = (response.headers.get("location") or "").strip()[:300]
                    detail = f" -> {location}" if location else ""
                    raise FeedFetchError(
                        f"Feed redirects are blocked (HTTP {response.status_code}{detail}); "
                        "update the configured source URL to its canonical non-redirecting HTTPS endpoint."
                    )
                response.raise_for_status()
                content_type = response.headers.get("content-type", "").casefold()
                if content_type and not any(
                    allowed in content_type
                    for allowed in ("xml", "rss", "atom", "text/plain", "octet-stream")
                ):
                    raise FeedFetchError("Feed response did not have an XML-compatible content type.")
                chunks = []
                total = 0
                for chunk in response.iter_bytes():
                    if monotonic() > deadline:
                        raise FeedFetchError("Configured feed retrieval exceeded the 8-second total time limit.")
                    total += len(chunk)
                    if total > MAX_FEED_BYTES:
                        raise FeedFetchError("Feed response exceeded the size limit.")
                    chunks.append(chunk)
    except FeedFetchError:
        raise
    except httpx.HTTPStatusError as error:
        raise FeedFetchError(
            f"Configured feed returned HTTP {error.response.status_code}; no articles were ingested."
        ) from error
    except httpx.TimeoutException as error:
        raise FeedFetchError("Configured feed retrieval timed out; no articles were ingested.") from error
    except httpx.HTTPError as error:
        raise FeedFetchError("Configured feed retrieval failed; no articles were ingested.") from error
    return parse_feed_entries(b"".join(chunks), source)


def fetch_configured_feed_with_stats(source: FeedSource) -> tuple[list[dict], dict[str, int]]:
    articles, _, stats = fetch_configured_feed_entries(source)
    return articles, stats


def fetch_configured_feed(source: FeedSource) -> list[dict]:
    articles, _ = fetch_configured_feed_with_stats(source)
    return articles
