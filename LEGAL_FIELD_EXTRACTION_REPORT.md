# Legal Field Extraction & Financial Accuracy Report — Phase 3E

## Measured Exact-Match Legal Field Accuracy (60-Page Benchmark)
- **Exact Match:** **`73/75 (97.3%)`** (`FIR No.`, `Survey No.`, `Hearing Date`, `Rs./INR` amounts).

## Suspicious OCR Confusion Protection (`extract_structured_legal_fields`)
Flags (without silently altering) classic OCR confusions inside legal identifiers:
- `O↔0`, `I/l↔1`, `S↔5`, `B↔8`, `Z↔2` in `monetary_amount` (e.g., `Rs. 8,5O,000/-` → suggests `Rs. 8,50,000/-`).
- `O/I/l/S/B` in `case_number` (e.g., `FIR No. 12O/2026` → suggests `FIR No. 120/2026`).
- Pure-digit survey sub-division suffixes in OCR mode (e.g., `Survey No. 45/4` flagged for manual verification against original deed).
- Low engine confidence (`< 80%`) tagged `requires_manual_review` alongside physical `page_no`, `paragraph_no`, and word `bbox`.
