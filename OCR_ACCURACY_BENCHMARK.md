# OCR Accuracy Benchmark — Phase 3E (60-Page HarfBuzz-Shaped Synthetic Corpus)

Rendered via `LegalPDF` (`fpdf2` + HarfBuzz shaping) → `pypdfium2` (`2.4x` scale) so Telugu and Devanagari glyphs are authentically shaped. Metrics computed after Unicode NFC normalization using standard character and word-token Levenshtein distances.

**Important:** Engine confidence (`avg_conf`) is kept strictly separate from measured accuracy (`1 - CER`). Manually corrected results are NOT mixed into raw OCR accuracy below.

| Language Group | Pages (Clean) | Clean Char Acc | Clean CER | Clean WER | Target | Met? | All Pages Char Acc | Avg Engine Conf |
| --- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **English** | 15 (10) | **100.0%** | `0.0` | `0.0` | ≥98% | **YES** | 100.0% | 94.8% |
| **Telugu** | 15 (13) | **97.72%** | `0.0228` | `0.1821` | ≥95% | **YES** | 97.92% | 94.0% |
| **Hindi** | 15 (13) | **99.63%** | `0.0037` | `0.024` | ≥95% | **YES** | 99.68% | 90.7% |
| **Mixed (EN+TE/HI)** | 15 (15) | **95.0%** | `0.05` | `0.0695` | — | — | 95.0% | 92.5% |

- **Exact Legal Fields:** **`73/75 (97.3%)`**
- **Honest Observation:** Telugu clean character accuracy reached **`97.72%`**, while word error rate (`WER`) was **`18.21%`** (single conjunct/vowel-sign errors penalize whole Telugu words). Human review of Telugu legal pleadings remains mandatory.
