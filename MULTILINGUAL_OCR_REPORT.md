# Multilingual OCR Report — Phase 3E

## Installed Language Packs (7)
`eng`, `tel`, `hin`, `tam`, `kan`, `mal`, `ben` (Tesseract `v5.4.0.20240606`). No external packs downloaded.

## Selectable Presets
`auto`, `eng`, `tel`, `hin`, `eng+tel`, `eng+hin`, `tel+hin`, `eng+tel+hin` (plus preserved `tam`, `kan`, `mal`, `ben`). Missing packs emit honest warnings without crashing.

## Telugu Legal Vocabulary Review Helper (`TELUGU_LEGAL_TERMS`)
Covers all 14 canonical terms (`బెయిల్`, `న్యాయస్థానం`, `న్యాయవాది`, `పిటిషన్`, `ప్రతివాది`, `పోలీస్ స్టేషన్`, `ఆస్తి వివాదం`, `భూమి`, `సర్వే నంబర్`, `సాక్ష్యాలు`, `న్యాయమూర్తి`, `ఫిర్యాదుదారు`, `కుటుంబ న్యాయస్థానం`, `కోర్టు ఉత్తర్వులు`). Near-matches generate **non-silent suggestions (`auto_applied=False`)** — never silently modifying names, sections, amounts, or survey numbers.

## Real Measured Accuracy (HarfBuzz-Shaped 60-Page Benchmark)
- **English (15p):** `100.0%` clean char acc (`CER 0.0`, `WER 0.0`)
- **Telugu (15p):** `97.72%` clean char acc (`CER 0.0228`, `WER 0.1821`)
- **Hindi (15p):** `99.63%` clean char acc (`CER 0.0037`, `WER 0.024`)
- **Mixed (15p):** `95.0%` char acc (`CER 0.05`, `WER 0.0695`)
