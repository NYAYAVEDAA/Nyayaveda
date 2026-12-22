"""Dense multilingual embedding generation with batching, retry handling, and dimension validation."""

from collections import OrderedDict
import hashlib
import logging
import math
import re
from threading import Lock
import time

from fastapi import HTTPException, status
import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_EMBED_CACHE_LOCK = Lock()
_EMBED_CACHE: OrderedDict[tuple[str, str, int, str], list[float]] = OrderedDict()
_EMBED_CACHE_MAX = 1024


def clear_embedding_cache() -> None:
    with _EMBED_CACHE_LOCK:
        _EMBED_CACHE.clear()

# Canonical multilingual Indian legal concept clusters to improve cross-script & synonym recall
_LEGAL_CONCEPT_MAP: dict[str, str] = {
    "bail": "concept_bail",
    "anticipatory": "concept_bail",
    "जमानत": "concept_bail",
    "अग्रिम": "concept_bail",
    "బెయిల్": "concept_bail",
    "பிணை": "concept_bail",
    "fir": "concept_fir",
    "complaint": "concept_fir",
    "प्रथम": "concept_fir",
    "रिपोर्ट": "concept_fir",
    "cheque": "concept_negotiable",
    "dishonour": "concept_negotiable",
    "dishonored": "concept_negotiable",
    "138": "concept_negotiable",
    "payment": "concept_payment",
    "receipt": "concept_payment",
    "paid": "concept_payment",
    "settlement": "concept_payment",
    "transfer": "concept_payment",
    "invoice": "concept_payment",
    "evidence": "concept_evidence",
    "proof": "concept_evidence",
    "subpoena": "concept_evidence",
    "साक्ष्य": "concept_evidence",
    "सबूत": "concept_evidence",
    "సాక్ష్యం": "concept_evidence",
    "contract": "concept_contract",
    "agreement": "concept_contract",
    "breach": "concept_contract",
    "indemnity": "concept_contract",
    "injunction": "concept_injunction",
    "stay": "concept_injunction",
    "affidavit": "concept_affidavit",
    "petition": "concept_petition",
    "writ": "concept_petition",
    "याचिका": "concept_petition",
    "arrest": "concept_custody",
    "custody": "concept_custody",
    "detention": "concept_custody",
    "438": "concept_bail",
    "482": "concept_quash",
    "quash": "concept_quash",
    "528": "concept_quash",
    "bnss": "concept_bnss",
    "crpc": "concept_bnss",
    "bns": "concept_bns",
    "ipc": "concept_bns",
    "bsa": "concept_bsa",
}


_TRANSFORMER_MODEL_LOCK = Lock()
_TRANSFORMER_MODEL = None
_TRANSFORMER_FAILED = False


def get_retrieval_mode_label() -> str:
    """Honestly report the active embedding/retrieval mode (never mislabel hash fallback as neural)."""
    provider = get_settings().EMBEDDING_PROVIDER
    if provider == "openai_compatible" and get_settings().ALLOW_EXTERNAL_EMBEDDINGS:
        return "remote_openai_compatible"
    if provider == "local_transformer" and _get_local_transformer_model() is not None:
        return "neural_local_transformer"
    return "hash_lexical_fallback"


def _get_local_transformer_model():
    """Lazily load sentence-transformers multilingual model if optionally installed."""
    global _TRANSFORMER_MODEL, _TRANSFORMER_FAILED
    if _TRANSFORMER_MODEL is not None:
        return _TRANSFORMER_MODEL
    if _TRANSFORMER_FAILED:
        return None
    with _TRANSFORMER_MODEL_LOCK:
        if _TRANSFORMER_MODEL is not None:
            return _TRANSFORMER_MODEL
        if _TRANSFORMER_FAILED:
            return None
        try:
            from sentence_transformers import SentenceTransformer

            model_name = get_settings().EMBEDDING_MODEL
            if model_name == "nyaya-legal-multilingual-v1":
                model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
            _TRANSFORMER_MODEL = SentenceTransformer(model_name)
            return _TRANSFORMER_MODEL
        except Exception as exc:
            _TRANSFORMER_FAILED = True
            logger.info("Optional local transformer unavailable (%s); using hash_lexical_fallback.", type(exc).__name__)
            return None


def get_active_embedding_spec() -> tuple[str, str, int]:
    """Return (provider, model_name, dimension) from runtime settings."""
    settings = get_settings()
    return settings.EMBEDDING_PROVIDER, settings.EMBEDDING_MODEL, int(settings.EMBEDDING_DIM)


def validate_embedding_vector(vec: list[float], expected_dim: int) -> list[float]:
    """Ensure vector matches expected pgvector dimension and is finite."""
    if len(vec) != expected_dim:
        raise ValueError(f"Embedding dimension mismatch: expected {expected_dim}, got {len(vec)}.")
    cleaned: list[float] = []
    for val in vec:
        fval = float(val)
        if not math.isfinite(fval):
            fval = 0.0
        cleaned.append(fval)
    return cleaned


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    """Compute cosine similarity between two equal-dimension dense vectors."""
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(a * b for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(a * a for a in vec_a))
    norm_b = math.sqrt(sum(b * b for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return max(-1.0, min(1.0, dot / (norm_a * norm_b)))


def _project_feature(bucket_vec: list[float], feature: str, weight: float, dim: int) -> None:
    """Deterministic signed projection via blake2b into fixed-dim dense space."""
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    raw = int.from_bytes(digest, "big")
    idx = raw % dim
    sign = 1.0 if ((raw >> 63) & 1) == 0 else -1.0
    bucket_vec[idx] += sign * weight
    # Second orthogonal projection reduces collision noise cleanly
    idx2 = (raw // dim) % dim
    sign2 = 1.0 if ((raw >> 62) & 1) == 0 else -1.0
    bucket_vec[idx2] += sign2 * (weight * 0.5)


def _embed_local_multilingual_dense(text: str, dim: int) -> list[float]:
    """Generate a fixed-dim L2-normalized multilingual dense embedding offline."""
    vec = [0.0] * dim
    norm_text = re.sub(r"\s+", " ", (text or "").lower()).strip()
    if not norm_text:
        return vec

    # Word & Unicode-script tokens
    tokens = re.findall(r"[^\W_]{2,}", norm_text, flags=re.UNICODE)
    for idx, tok in enumerate(tokens):
        _project_feature(vec, f"w:{tok}", 1.5, dim)
        concept = _LEGAL_CONCEPT_MAP.get(tok)
        if concept:
            _project_feature(vec, f"c:{concept}", 2.2, dim)
        if idx + 1 < len(tokens):
            _project_feature(vec, f"bi:{tok}_{tokens[idx + 1]}", 1.1, dim)

    # Character 3-grams & 4-grams capture morphology and regional Indian scripts
    compact = norm_text[:3000]
    for n in (3, 4):
        if len(compact) >= n:
            for i in range(len(compact) - n + 1):
                gram = compact[i : i + n]
                if not gram.isspace():
                    _project_feature(vec, f"g{n}:{gram}", 0.35, dim)

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0.0:
        return [round(v / norm, 6) for v in vec]
    return vec


def _embed_via_openai_compatible_batch(
    texts: list[str],
    *,
    api_base: str,
    api_key: str,
    model: str,
    dim: int,
    max_retries: int = 3,
) -> list[list[float]]:
    """Call OpenAI/OpenRouter-compatible /embeddings endpoint with retries & dimension check."""
    if not get_settings().ALLOW_EXTERNAL_EMBEDDINGS or not api_base.startswith("https://"):
        raise RuntimeError("Remote embedding disabled or missing HTTPS.")
    if not api_base or not api_key:
        raise RuntimeError("External embedding provider selected without EMBEDDING_API_BASE or EMBEDDING_API_KEY.")

    last_exc: Exception | None = None
    url = api_base.rstrip("/") + "/embeddings"
    for attempt in range(1, max_retries + 1):
        try:
            resp = httpx.post(
                url,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": model,
                    "input": [t[:8000] for t in texts],
                    "dimensions": dim,
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            data = resp.json().get("data") or []
            if len(data) != len(texts):
                raise ValueError(f"Expected {len(texts)} embeddings, received {len(data)}.")
            ordered = sorted(data, key=lambda item: item.get("index", 0))
            vectors: list[list[float]] = []
            for item in ordered:
                raw_vec = item.get("embedding") or []
                vec = validate_embedding_vector(raw_vec, dim)
                norm = math.sqrt(sum(x * x for x in vec))
                vectors.append([round(x / norm, 6) for x in vec] if norm > 0 else vec)
            return vectors
        except Exception as exc:
            last_exc = exc
            logger.warning("Embedding API attempt %s/%s failed (%s)", attempt, max_retries, type(exc).__name__)
            if attempt < max_retries:
                time.sleep(0.3 * attempt)

    raise HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail=f"Embedding generation failed after retries: {type(last_exc).__name__}",
    )


def embed_texts(texts: list[str]) -> list[list[float]]:
    """Generate fixed-dimension dense embeddings in batches using the configured provider."""
    if not texts:
        return []
    settings = get_settings()
    provider, model, dim = get_active_embedding_spec()

    if provider == "openai_compatible":
        api_key = settings.EMBEDDING_API_KEY or settings.OPENROUTER_API_KEY
        api_base = settings.EMBEDDING_API_BASE or settings.OPENROUTER_BASE_URL
        batch_size = max(1, int(settings.EMBEDDING_BATCH_SIZE))
        out: list[list[float]] = []
        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]
            out.extend(
                _embed_via_openai_compatible_batch(
                    batch,
                    api_base=api_base,
                    api_key=api_key,
                    model=model,
                    dim=dim,
                )
            )
        return out

    if provider == "local_transformer":
        tmodel = _get_local_transformer_model()
        if tmodel is not None:
            encoded = tmodel.encode([t[:4000] for t in texts], normalize_embeddings=True)
            out_vecs: list[list[float]] = []
            for row in encoded:
                vals = [round(float(x), 6) for x in row]
                if len(vals) > dim:
                    vals = vals[:dim]
                elif len(vals) < dim:
                    vals.extend([0.0] * (dim - len(vals)))
                out_vecs.append(validate_embedding_vector(vals, dim))
            return out_vecs

    results: list[list[float]] = []
    for t in texts:
        text_hash = hashlib.sha256((t or "").encode("utf-8")).hexdigest()
        ckey = (provider, model, dim, text_hash)
        with _EMBED_CACHE_LOCK:
            cached = _EMBED_CACHE.get(ckey)
            if cached is not None:
                _EMBED_CACHE.move_to_end(ckey)
                results.append(list(cached))
                continue
        vec = validate_embedding_vector(_embed_local_multilingual_dense(t, dim), dim)
        with _EMBED_CACHE_LOCK:
            _EMBED_CACHE[ckey] = vec
            if len(_EMBED_CACHE) > _EMBED_CACHE_MAX:
                _EMBED_CACHE.popitem(last=False)
        results.append(vec)
    return results


def embed_query(query: str) -> list[float]:
    """Generate a single dense query embedding matching stored vectors."""
    vecs = embed_texts([query])
    return vecs[0] if vecs else [0.0] * int(get_settings().EMBEDDING_DIM)
