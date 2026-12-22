"""Dynamic, privacy-safe external legal research with PII stripping, official domains, caching & SSRF guards."""

from collections import OrderedDict
from datetime import datetime, timezone
import html
import logging
import re
from threading import Lock
import time
from typing import Any
from urllib.parse import urlsplit

import httpx
from lxml import html as lxml_html

from app.core.config import get_settings
from app.core.rate_limit import check_rate_limit
from app.core.url_security import validate_external_url

logger = logging.getLogger(__name__)

# 14 Indian legal domains (dynamic query generation — no longer restricted to 5 hardcoded topics)
DOMAIN_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Criminal": ("bail", "anticipatory", "fir", "arrest", "remand", "custody", "bnss", "bns", "crpc", "ipc", "charge", "discharge", "revision"),
    "Civil": ("suit", "plaint", "written statement", "injunction", "cpc", "decree", "limitation", "specific relief"),
    "Property": ("partition", "survey", "title", "mutation", "encroachment", "possession", "easement", "sale deed", "lease"),
    "Family": ("divorce", "maintenance", "alimony", "custody", "child", "guardianship", "matrimonial", "domestic violence"),
    "Constitutional": ("writ", "article 226", "article 32", "article 21", "fundamental right", "habeas", "mandamus", "certiorari"),
    "Consumer": ("consumer", "deficiency", "unfair trade", "ncdrc", "scdrc", "dcdrc", "product liability"),
    "Commercial": ("contract", "breach", "damages", "arbitration", "mou", "indemnity", "commercial court", "tender"),
    "Labour": ("termination", "gratuity", "pf", "industrial dispute", "wages", "retrenchment", "workmen"),
    "Cyber": ("cyber", "it act", "phishing", "data breach", "deepfake", "electronic evidence", "section 63"),
    "Corporate": ("company", "director", "shareholder", "nclt", "oppression", "mismanagement", "insolvency", "ibc"),
    "Banking": ("cheque", "138", "sarfaesi", "drt", "npa", "loan", "recovery", "negotiable instrument"),
    "Intellectual Property": ("trademark", "copyright", "patent", "design", "infringement", "passing off"),
    "Motor Accident": ("mact", "motor accident", "compensation", "multiplier", "third party insurance"),
    "Taxation": ("gst", "income tax", "assessment", "notice", "tribunal", "itat"),
}

OFFICIAL_DOMAINS: tuple[str, ...] = (
    "indiacode.nic.in",
    "sci.gov.in",
    "ecourts.gov.in",
    "legislative.gov.in",
    "egazette.gov.in",
    "lawmin.gov.in",
    "tshc.gov.in",
    "aphc.gov.in",
    "delhihighcourt.nic.in",
    "bombayhighcourt.nic.in",
    "madras.highcourt.gov.in",
    "karnatakajudiciary.kar.nic.in",
)

SECONDARY_DOMAINS = {"www.livelaw.in", "www.barandbench.com", "www.scconline.com", "indiankanoon.org"}

_CACHE_LOCK = Lock()
_CACHE: OrderedDict[str, tuple[float, list[dict[str, Any]]]] = OrderedDict()
_CACHE_TTL_SECONDS = 900
_CACHE_MAX = 128

_STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were", "have", "has",
    "had", "what", "how", "can", "could", "should", "would", "please", "tell", "about", "client",
    "my", "our", "his", "her", "their", "matter", "file", "case", "need", "help", "latest", "current",
}


def detect_legal_domain(query: str) -> str:
    ql = (query or "").lower()
    best_domain = "General Indian Law"
    best_hits = 0
    for domain, kws in DOMAIN_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in ql)
        if hits > best_hits:
            best_hits = hits
            best_domain = domain
    return best_domain


def sanitize_external_query(
    raw_query: str,
    *,
    client_names: tuple[str, ...] = (),
    case_numbers: tuple[str, ...] = (),
) -> tuple[str, list[str]]:
    """Strip PII & confidential case identifiers before showing query for lawyer approval."""
    text = str(raw_query or "").strip()
    redactions: list[str] = []

    patterns = [
        ("email", r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b"),
        ("aadhaar", r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b"),
        ("pan", r"\b[A-Z]{5}\d{4}[A-Z]\b"),
        ("phone", r"(?:\+91[\s-]?)?\b[6-9]\d{9}\b"),
        ("case_or_fir_no", r"(?i)\b(?:fir|crime|case|suit|petition|wp|os|cs|crp|crl\.?p)\s*(?:no\.?|#)?\s*[A-Z0-9/\-]*\d+[A-Z0-9/\-]*"),
        ("address", r"(?i)\b(?:h\.?no\.?|door\s*no\.?|plot\s*no\.?|flat\s*no\.?|street|colony|nagar)\s*[^,.;\n]{1,40}"),
        ("amount", r"(?i)\b(?:rs\.?|inr|₹)\s*[\d,]+(?:\.\d+)?"),
    ]
    for label, pat in patterns:
        if re.search(pat, text):
            redactions.append(label)
            text = re.sub(pat, " ", text)

    for cname in client_names:
        if cname and len(cname.strip()) >= 3:
            if re.search(re.escape(cname.strip()), text, re.I):
                redactions.append("client_name")
                text = re.sub(re.escape(cname.strip()), " ", text, flags=re.I)
    for cnum in case_numbers:
        if cnum and len(cnum.strip()) >= 3:
            if re.search(re.escape(cnum.strip()), text, re.I):
                redactions.append("case_number")
                text = re.sub(re.escape(cnum.strip()), " ", text, flags=re.I)

    # Keep concise legal terms only (max 12 keywords)
    tokens = re.findall(r"[A-Za-z0-9]{2,}", text)
    kept = [t for t in tokens if t.lower() not in _STOPWORDS and not re.fullmatch(r"\d{5,}", t)]
    domain = detect_legal_domain(raw_query)
    if not kept:
        sanitized = f"India {domain} statute precedent"
    else:
        sanitized = "India " + " ".join(dict.fromkeys(kept[:12]))
    return sanitized[:180], sorted(set(redactions))


def extract_clean_text_from_html(raw_html: str, max_chars: int = 4000) -> str:
    """Safely extract readable passage text from permitted HTML using lxml (scripts/styles removed)."""
    if not raw_html:
        return ""
    try:
        doc = lxml_html.fromstring(raw_html)
        for bad in doc.xpath("//script|//style|//noscript|//nav|//footer|//header"):
            bad.getparent().remove(bad)
        text = " ".join(doc.text_content().split())
        return text[:max_chars]
    except Exception:
        cleaned = html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
        return " ".join(cleaned.split())[:max_chars]


def fetch_permitted_official_text(url: str, *, timeout: float = 6.0) -> str | None:
    """Fetch readable excerpt from an explicitly allowed HTTPS official domain with SSRF validation."""
    try:
        safe_url = validate_external_url(url)
        host = (urlsplit(safe_url).hostname or "").lower()
        if not any(host == d or host.endswith("." + d) for d in OFFICIAL_DOMAINS):
            return None
        resp = httpx.get(
            safe_url,
            headers={"User-Agent": "NyayaVedaLegalResearch/2.0 (respects-robots)"},
            timeout=timeout,
            follow_redirects=False,
        )
        if resp.status_code != 200:
            return None
        ctype = (resp.headers.get("content-type") or "").lower()
        if "text/html" in ctype:
            return extract_clean_text_from_html(resp.text)
        if "application/pdf" in ctype and len(resp.content) <= 5 * 1024 * 1024:
            import pypdfium2 as pdfium

            src = pdfium.PdfDocument(resp.content)
            try:
                pages = []
                for idx in range(min(3, len(src))):
                    p = src[idx]
                    pages.append(p.get_textpage().get_text_bounded().strip())
                    p.close()
                return "\n".join(pages)[:4000] or None
            finally:
                src.close()
        return None
    except Exception:
        return None


def _classify_host(host: str) -> tuple[str, str]:
    h = host.lower()
    if any(h == d or h.endswith("." + d) for d in OFFICIAL_DOMAINS):
        return "Official source awaiting verification", "Official source awaiting verification"
    if h in SECONDARY_DOMAINS:
        return "Secondary legal commentary", "Unverified external information"
    return "Unverified external information", "Unverified external information"


def search_external_sanitized(
    sanitized_query: str,
    *,
    user_id: int | None = None,
    fetch_official_text: bool = False,
) -> tuple[list[dict[str, Any]], str]:
    """Run provider-rate-limited, cached, official-prioritized Brave Search on an already-sanitized query."""
    from app.services.knowledge_index import signals

    cfg = get_settings()
    if not cfg.ENABLE_EXTERNAL_RESEARCH or not cfg.BRAVE_SEARCH_KEY:
        return [], "External research disabled or provider key not configured"
    if not sanitized_query or len(sanitized_query.strip()) < 4:
        return [], "Sanitized query too short"

    if user_id is not None:
        check_rate_limit(
            f"ext_research:{user_id}",
            max_requests=20,
            window_seconds=3600,
            detail="External research hourly limit reached.",
        )

    cache_key = f"{sanitized_query.strip().lower()}|full={int(fetch_official_text)}"
    now = time.monotonic()
    with _CACHE_LOCK:
        cached = _CACHE.get(cache_key)
        if cached and cached[0] > now:
            _CACHE.move_to_end(cache_key)
            return list(cached[1]), "Cached external excerpts (awaiting verification)"

    official_filter = " (" + " OR ".join("site:" + d for d in OFFICIAL_DOMAINS[:8]) + ")"
    results: list[dict[str, Any]] = []
    last_err = None
    for attempt in range(2):
        try:
            for suffix in (official_filter, ""):
                resp = httpx.get(
                    "https://api.search.brave.com/res/v1/web/search",
                    headers={"X-Subscription-Token": cfg.BRAVE_SEARCH_KEY},
                    params={"q": sanitized_query + suffix, "country": "IN", "count": 5, "text_decorations": "false"},
                    timeout=6.0,
                    follow_redirects=False,
                )
                resp.raise_for_status()
                for item in resp.json().get("web", {}).get("results", [])[:5]:
                    url = item.get("url") or ""
                    link = urlsplit(url)
                    host = (link.hostname or "").lower()
                    if link.scheme != "https" or not host or link.username or "\\" in url:
                        continue
                    if any(r["url"] == url for r in results):
                        continue
                    desc = html.unescape(re.sub(r"<[^>]*>", "", item.get("description") or ""))[:900].strip()
                    if not desc:
                        continue
                    title = str(item.get("title") or host)[:220]
                    category, verification = _classify_host(host)
                    passage = desc
                    if fetch_official_text and "Official source" in category:
                        extracted = fetch_permitted_official_text(url)
                        if extracted and len(extracted) > len(desc):
                            passage = extracted[:1800]
                            category = "Official source awaiting verification (extracted text)"
                    results.append(
                        dict(
                            title=title,
                            url=url,
                            host=host,
                            passage=passage,
                            origin="Web",
                            category=category,
                            accessed=datetime.now(timezone.utc).date().isoformat(),
                            verification=verification,
                            source_trust="unverified_external",
                            **signals(title + " " + passage),
                        )
                    )
                if results:
                    break
            break
        except Exception as exc:
            last_err = type(exc).__name__
            if attempt == 0:
                time.sleep(0.25)

    if last_err and not results:
        return [], f"External provider unavailable ({last_err})"

    with _CACHE_LOCK:
        _CACHE[cache_key] = (now + _CACHE_TTL_SECONDS, list(results))
        if len(_CACHE) > _CACHE_MAX:
            _CACHE.popitem(last=False)

    return results, "Search excerpts only (never auto-verified)" if results else "No public results"
