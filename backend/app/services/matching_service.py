"""Module 3 Service: AI Legal Problem Classification & Hybrid Verified Lawyer Matching."""

import json
import re

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.db.models import LawyerProfile, User
from app.schemas.discovery import (
    LawyerDiscoveryRequest,
    LawyerDiscoveryResponse,
    MatchedLawyerItem,
    ProblemClassification,
)
from app.services.lawyer_service import to_lawyer_with_user_response

DOMAIN_TAXONOMY: dict[str, tuple[str, ...]] = {
    "Criminal Law": (
        "fir",
        "bail",
        "anticipatory",
        "arrest",
        "police",
        "theft",
        "assault",
        "fraud",
        "cheating",
        "420",
        "bns",
        "ipc",
        "crpc",
        "bnss",
        "cybercrime",
        "murder",
        "harassment",
        "criminal",
        "chargesheet",
    ),
    "Family & Matrimonial Law": (
        "divorce",
        "alimony",
        "maintenance",
        "custody",
        "marriage",
        "dowry",
        "domestic violence",
        "498a",
        "matrimonial",
        "adoption",
        "inheritance",
        "will",
        "family",
    ),
    "Property & Civil Law": (
        "property",
        "land",
        "tenant",
        "landlord",
        "eviction",
        "rent",
        "lease",
        "title",
        "encroachment",
        "partition",
        "suit",
        "injunction",
        "deed",
        "rera",
        "civil",
        "contract",
        "breach",
        "recovery",
        "cheque bounce",
        "138",
    ),
    "Corporate & Commercial Law": (
        "company",
        "startup",
        "shareholder",
        "director",
        "mca",
        "roc",
        "merger",
        "acquisition",
        "commercial",
        "nda",
        "intellectual property",
        "trademark",
        "copyright",
        "patent",
        "insolvency",
        "nclt",
        "arbitration",
    ),
    "Labour & Employment Law": (
        "salary",
        "termination",
        "wrongful",
        "pf",
        "gratuity",
        "posh",
        "workplace",
        "employer",
        "employee",
        "labour",
        "employment",
        "severance",
    ),
    "Consumer Protection": (
        "consumer",
        "refund",
        "defective",
        "warranty",
        "insurance",
        "claim",
        "bank",
        "deficiency",
        "service",
    ),
    "Cyber Law & IT": (
        "hacked",
        "phishing",
        "online scam",
        "upi",
        "deepfake",
        "data breach",
        "defamation online",
        "it act",
        "cyber",
    ),
    "Constitutional & Writ": (
        "writ",
        "fundamental rights",
        "pil",
        "high court",
        "supreme court",
        "article 226",
        "article 32",
        "government order",
        "constitutional",
    ),
}

HIGH_URGENCY_KEYWORDS = ("arrest", "fir", "bail", "eviction", "detained", "warrant", "urgent", "notice")


def _classify_with_deterministic_nlp(problem_text: str) -> ProblemClassification:
    lowered = problem_text.lower()
    tokens = set(re.findall(r"[a-z0-9]+", lowered))

    scores: list[tuple[str, int, list[str]]] = []
    for domain, keywords in DOMAIN_TAXONOMY.items():
        matched = [kw for kw in keywords if (" " in kw and kw in lowered) or (kw in tokens)]
        if matched:
            scores.append((domain, len(matched), matched))

    scores.sort(key=lambda item: item[1], reverse=True)

    if scores:
        primary_domain = scores[0][0]
        secondary_domains = [s[0] for s in scores[1:3]]
        extracted = list(dict.fromkeys(kw for _, _, kws in scores[:3] for kw in kws))[:8]
    else:
        primary_domain = "General Legal Consultation"
        secondary_domains = []
        extracted = []

    urgency = "high" if any(kw in lowered for kw in HIGH_URGENCY_KEYWORDS) else "medium"
    summary = (
        f"Classified under {primary_domain}"
        + (f" (also touches {', '.join(secondary_domains)})" if secondary_domains else "")
        + f" with {urgency} urgency."
    )
    return ProblemClassification(
        primary_domain=primary_domain,
        secondary_domains=secondary_domains,
        urgency=urgency,
        extracted_keywords=extracted,
        summary=summary,
        classifier_source="deterministic_nlp",
    )


def _classify_with_openrouter(problem_text: str) -> ProblemClassification | None:
    from app.agents.llm_helper import call_openrouter_json

    system_prompt = (
        "You are an Indian legal intake classifier for NYAYAVEDA. "
        "Given a citizen's legal problem description, return strict JSON with keys: "
        'primary_domain (e.g. "Criminal Law", "Family & Matrimonial Law", "Property & Civil Law", '
        '"Corporate & Commercial Law", "Labour & Employment Law", "Consumer Protection", '
        '"Cyber Law & IT", "Constitutional & Writ"), '
        "secondary_domains (array of strings), "
        'urgency ("low" | "medium" | "high"), '
        "extracted_keywords (array of up to 6 concise legal terms), "
        "summary (1-sentence plain summary)."
    )
    parsed = call_openrouter_json(
        system_prompt=system_prompt,
        user_prompt=problem_text,
        timeout=12.0,
        confidential=False,
        agent_key="lawyer_matching",
        required_keys=("primary_domain",),
    )
    if not parsed:
        return None
    urgency = parsed.get("urgency", "medium")
    if urgency not in {"low", "medium", "high"}:
        urgency = "medium"
    return ProblemClassification(
        primary_domain=str(parsed.get("primary_domain") or "General Legal Consultation"),
        secondary_domains=[str(x) for x in (parsed.get("secondary_domains") or [])][:3],
        urgency=urgency,
        extracted_keywords=[str(x) for x in (parsed.get("extracted_keywords") or [])][:8],
        summary=str(parsed.get("summary") or "Legal issue classified via AI."),
        classifier_source="openrouter_llm",
    )


def classify_legal_problem(problem_text: str) -> ProblemClassification:
    """Classify a legal problem via OpenRouter LLM with deterministic NLP fallback."""
    llm_result = _classify_with_openrouter(problem_text)
    if llm_result is not None:
        return llm_result
    return _classify_with_deterministic_nlp(problem_text)


def _score_lawyer(
    profile: LawyerProfile,
    req: LawyerDiscoveryRequest,
    classification: ProblemClassification,
) -> MatchedLawyerItem:
    score = 0
    reasons: list[str] = []

    spec_text = f"{profile.specialization} {profile.bio or ''}".lower()
    target_spec = (req.preferred_specialization or classification.primary_domain).lower()
    primary_tokens = [tok for tok in re.findall(r"[a-z]+", target_spec) if len(tok) > 2 and tok != "law"]

    # 1. Specialization match (up to 45 pts)
    if target_spec in profile.specialization.lower():
        score += 45
        reasons.append(f"Direct specialization match ({profile.specialization})")
    elif any(tok in spec_text for tok in primary_tokens):
        score += 34
        reasons.append(f"Domain keyword alignment ({profile.specialization})")
    elif any(
        tok in spec_text
        for sec in classification.secondary_domains
        for tok in re.findall(r"[a-z]+", sec.lower())
        if len(tok) > 2 and tok != "law"
    ):
        score += 22
        reasons.append(f"Secondary legal domain overlap ({profile.specialization})")
    elif any(kw.lower() in spec_text for kw in classification.extracted_keywords):
        score += 18
        reasons.append("Relevant case keyword experience")

    # 2. Location & Jurisdiction match (up to 25 pts)
    if req.location and req.location.strip().lower() in profile.location.lower():
        score += 15
        reasons.append(f"Location match ({profile.location})")
    elif not req.location:
        score += 8

    if req.jurisdiction and req.jurisdiction.strip().lower() in profile.jurisdiction.lower():
        score += 10
        reasons.append(f"Jurisdiction match ({profile.jurisdiction})")
    elif not req.jurisdiction:
        score += 5

    # 3. Language preference (up to 15 pts)
    lawyer_langs = profile.languages.lower()
    if req.language:
        if req.language.strip().lower() in lawyer_langs:
            score += 15
            reasons.append(f"Speaks {req.language.strip()}")
    else:
        score += 10

    # 4. Consultation mode + Experience (up to 15 pts)
    modes = profile.consultation_modes.lower()
    if req.consultation_mode == "any" or req.consultation_mode in modes:
        score += 8
        if req.consultation_mode != "any":
            reasons.append(f"Supports {req.consultation_mode.replace('_', ' ')} consultation")

    exp_pts = min(7, profile.experience_years // 2)
    score += exp_pts
    if profile.experience_years > 0:
        reasons.append(f"{profile.experience_years} yrs experience")

    return MatchedLawyerItem(
        lawyer=to_lawyer_with_user_response(profile),
        match_score=min(100, score),
        match_reasons=reasons,
    )


def discover_and_match_lawyers(
    db: Session,
    payload: LawyerDiscoveryRequest,
) -> LawyerDiscoveryResponse:
    """Classify the user's legal problem and rank verified active lawyers."""
    classification = classify_legal_problem(payload.problem_description)

    stmt = (
        select(LawyerProfile)
        .options(joinedload(LawyerProfile.user))
        .join(User, LawyerProfile.user_id == User.user_id)
        .where(
            LawyerProfile.verification_status == "verified",
            User.status == "active",
        )
    )
    verified_profiles = db.scalars(stmt).all()

    scored = [_score_lawyer(p, payload, classification) for p in verified_profiles]
    scored.sort(key=lambda item: (item.match_score, item.lawyer.experience_years), reverse=True)

    return LawyerDiscoveryResponse(
        classification=classification,
        total_verified_evaluated=len(verified_profiles),
        matches=scored[: payload.limit],
    )
