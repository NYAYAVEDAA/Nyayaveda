# Table & Layout Extraction Report — Phase 3E

## Implementation
- **DOCX Tables:** Native `python-docx` row/cell matrix preserving headers, row count, and column uniformity.
- **Text / OCR Tables (`extract_tables_from_text`):** Detects pipe-delimited (`|`) and multi-space aligned column blocks (`>= 3` columns), preserving physical `page_no`, `headers`, `rows`, `column_count`, and flagging ragged tables `needs_manual_review=True`.
- **UI Preview:** Dedicated `Tables` tab inside `OcrReviewWorkspace.jsx` displaying responsive horizontal-scroll tables without merging unrelated columns.
- **Limitation:** Heavily merged-cell scanned court tables or faded gridlines require manual lawyer review/correction.
