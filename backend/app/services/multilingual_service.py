"""Module 15 Service: Multilingual Legal NLP & Terminology-Safe Translation."""

import re

from app.agents.llm_helper import call_openrouter_json
from app.schemas.onboarding_multilingual import TranslateRequest, TranslateResponse
from app.services.ocr_service import detect_language

# Offline legal phrase & term glossary for deterministic fallback when OpenRouter is not configured
LEGAL_GLOSSARY: dict[str, dict[str, str]] = {
    "Hindi": {
        "bail": "जमानत",
        "anticipatory bail": "अग्रिम जमानत",
        "fir": "प्राथमिकी (FIR)",
        "petition": "याचिका",
        "court": "न्यायालय",
        "lawyer": "अधिवक्ता",
        "advocate": "अधिवक्ता",
        "evidence": "साक्ष्य",
        "notice": "विधिक सूचना",
        "accused": "अभियुक्त",
        "complainant": "शिकायतकर्ता",
        "judgment": "निर्णय",
        "affidavit": "शपथ पत्र",
    },
    "Telugu": {
        "bail": "బెయిల్",
        "anticipatory bail": "ముందస్తు బెయిల్",
        "fir": "ఎఫ్‌ఐఆర్ (FIR)",
        "petition": "పిటిషన్",
        "court": "న్యాయస్థానం",
        "lawyer": "న్యాయవాది",
        "advocate": "న్యాయవాది",
        "evidence": "సాక్ష్యం",
        "notice": "లీగల్ నోటీసు",
        "accused": "నిందితుడు",
        "complainant": "ఫిర్యాదుదారు",
        "judgment": "తీర్పు",
        "affidavit": "అఫిడవిట్",
    },
    "Tamil": {
        "bail": "பிணை (ஜாமீன்)",
        "petition": "மனு",
        "court": "நீதிமன்றம்",
        "lawyer": "வழக்கறிஞர்",
        "evidence": "ஆதாரம்",
        "notice": "சட்ட அறிவிப்பு",
        "judgment": "தீர்ப்பு",
    },
    "Kannada": {
        "bail": "ಜಾಮೀನು",
        "petition": "ಅರ್ಜಿ",
        "court": "ನ್ಯಾಯಾಲಯ",
        "lawyer": "ವಕೀಲರು",
        "evidence": "ಸಾಕ್ಷ್ಯ",
        "notice": "ಕಾನೂನು ನೋಟಿಸ್",
        "judgment": "ತೀರ್ಪು",
    },
    "Marathi": {
        "bail": "जामीन",
        "petition": "याचिका",
        "court": "न्यायालय",
        "lawyer": "वकील",
        "evidence": "पुरावा",
        "notice": "कायदेशीर नोटीस",
        "judgment": "निकाल",
    },
    "Bengali": {
        "bail": "জামিন",
        "petition": "আবেদন",
        "court": "আদালত",
        "lawyer": "আইনজীবী",
        "evidence": "সাক্ষ্য",
        "notice": "আইনি নোটিশ",
        "judgment": "রায়",
    },
    "Malayalam": {
        "bail": "ജാമ്യം",
        "petition": "ഹർജി",
        "court": "കോടതി",
        "lawyer": "അഭിഭാഷകൻ",
        "evidence": "തെളിവ്",
        "notice": "നിയമ നോട്ടീസ്",
        "judgment": "വിധി",
    },
}


def translate_legal_text(payload: TranslateRequest) -> TranslateResponse:
    source_lang = payload.source_language or detect_language(payload.text)

    if source_lang.lower() == payload.target_language.lower():
        return TranslateResponse(
            source_language=source_lang,
            target_language=payload.target_language,
            translated_text=payload.text,
            engine_source="glossary_fallback",
        )

    llm_data = call_openrouter_json(
        system_prompt=(
            "You are NYAYAVEDA's Multilingual Legal Translator. "
            f"Translate the following legal text from {source_lang} to {payload.target_language}, "
            "preserving statutory references, section numbers, dates, and party names accurately. "
            'Return strict JSON: {"translated_text": "..."}.'
        ),
        user_prompt=payload.text,
        agent_key="multilingual_translator",
        required_keys=("translated_text",),
    )
    if llm_data and llm_data.get("translated_text"):
        return TranslateResponse(
            source_language=source_lang,
            target_language=payload.target_language,
            translated_text=str(llm_data["translated_text"]),
            engine_source="openrouter_llm",
        )

    # Deterministic terminology-aware fallback
    translated = payload.text
    glossary = LEGAL_GLOSSARY.get(payload.target_language, {})
    for eng_term, target_term in sorted(glossary.items(), key=lambda kv: len(kv[0]), reverse=True):
        translated = re.sub(
            rf"\b{re.escape(eng_term)}\b",
            f"{eng_term} ({target_term})",
            translated,
            flags=re.IGNORECASE,
        )

    return TranslateResponse(
        source_language=source_lang,
        target_language=payload.target_language,
        translated_text=f"[{payload.target_language} Legal Summary] {translated}",
        engine_source="glossary_fallback",
    )
