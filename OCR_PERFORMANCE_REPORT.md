# OCR Performance Report — Phase 3E

| Metric | Measured Value (60-Page Benchmark) |
| --- | :---: |
| Total pages processed | **60** |
| Failed pages | **0** |
| Average processing time / page | **`0.294s`** |
| P95 processing time / page | **`0.365s`** |
| Peak Python memory (`tracemalloc`) | **`15.15 MB`** |
| English avg / page | `0.34s` |
| Telugu avg / page | `0.251s` |
| Hindi avg / page | `0.257s` |
| Mixed avg / page | `0.33s` |

Bounded page-by-page processing uses `PLKI_MAX_SCANNED_PAGES`, safe `pdfium_doc.close()` cleanup, and zero Redis/cloud queues.
