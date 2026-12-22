# Phase 3E Baseline Report — Existing OCR & Document Intelligence Audit

**Date:** 2026-12-22  
**Pre-Phase-3E Backup:** `scratch/Nyaya_Veda_PrePhase3E_Backup.zip` (`346` files, `7.10 MB`)

## Runtime OCR Environment Verified
- **OCR Engine:** Tesseract `v5.4.0.20240606` (Leptonica 1.84.1, AVX2, libpng 1.6.43, libjpeg-turbo 3.0.1, libtiff 4.6.0, libwebp 1.4.0)
- **Installed Traineddata Packs (7):** `eng`, `tel`, `hin`, `tam`, `kan`, `mal`, `ben`
- **Installed Lightweight Python Libraries:** `Pillow 13.0.0`, `pypdfium2`, `pypdf 7.4.1`, `pytesseract 0.3.13`, `python-docx`
- **Not Installed (Honored — No Heavyweight Installs):** `opencv-python`, `numpy`, `PyMuPDF/fitz`, `pdf2image`, `rapidfuzz`, `torch`, `sentence-transformers`, `redis`

## Existing Workflow Gaps Identified
1. **PDF rendering fallback:** `ocr_service.py` previously used `pypdf`'s `page.images` only — scanned PDFs without discrete embedded image objects returned empty text; `pypdfium2` page rendering was used only inside `knowledge_index.py`.
2. **Preprocessing:** Pure-Pillow `deskew_image()` existed (`-10..+10°`), but lacked quality assessment, illumination/shadow normalization, noise reduction, adaptive contrast/binarization, `90°/180°/270°` orientation detection, safe dark-border cropping, and rescan warnings.
3. **Document classification:** No explicit classification across `digital_pdf`, `scanned_pdf`, `mixed_pdf`, `image_document`, `photo_document`, `docx`, `plain_text`, `rotated_document`, `low_quality_scan`, `multilingual_document`.
4. **Language selection:** `resolve_tesseract_options()` always sent all 7 `OCR_LANGUAGES` packs at once — hurting accuracy & speed on single-language or bilingual pages and lacking selectable modes (`auto`, `eng`, `tel`, `hin`, `eng+tel`, `eng+hin`, `tel+hin`, `eng+tel+hin`).
5. **Confidence & bounding boxes:** `image_to_string()` discarded word/line/page confidence scores and bounding-box coordinates needed for review highlighting.
6. **Legal numbers & Telugu legal terms:** No suspicious OCR confusion detector (`0↔O`, `1↔I`, `5↔S`, `8↔B`, `2↔Z`, malformed survey/currency strings) and no review-only Telugu legal term suggestion helper.
7. **Tables:** Only DOCX tables were extracted; pipe/aligned-column text tables lacked structured extraction & manual-review flags.
8. **OCR Review Workspace:** `documents.py` had basic `manual_text` update (`PATCH`), with no preserved encrypted raw OCR text, revision history, review states (`unreviewed`..`approved`..`superseded`), concurrency check, side-by-side original-vs-extracted review UI, or explicit approval/reindex gate.
