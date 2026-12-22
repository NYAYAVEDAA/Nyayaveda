# Petition Comparison Report — Version A (Pre-Phase 3C) vs Version B (Phase 3C)

Generated from identical synthetic cases, identical uploaded documents, and identical approved fictional PLKI training references using an isolated SQLite database (`scratch/phase3c_compare_ab.py` & `scratch/export_cmp_pdfs.py`), updated after fixing Indian legal abbreviation splitting (`Rs.`, `No.`, `Sec.`, `Art.`, `Smt.`, `Sri.`, etc.) in `_extract_sentences()`. Both DOCX and PDF side-by-side comparisons are stored in `NYAYA_VEDA_DEMO/phase3c_comparisons/`.

## Measured Side-by-Side Comparison
| Case Key | Document Type | Version A Words | Version B Total / Court Words | Mech. Labels (A → B) | Case Fact Anchors | Uniq. Sentence Ratio | 14-Pt Quality | Exports (DOCX & PDF) |
| --- | --- | ---: | ---: | :---: | :---: | :---: | :---: | --- |
| `bail` | Regular Bail Petition | 483 | **714 / 669** | **3 → 0** | **5/5** | 0.971 | 11/14 (79%) | `bail_before_vs_after.docx`, `bail_before_vs_after.pdf` |
| `custody` | Police Custody Objections | 425 | **415 / 415** *(court copy)* | **3 → 0** | **4/4** | 1.000 | 11/14 (79%) | `custody_before_vs_after.docx`, `custody_before_vs_after.pdf` |
| `partition` | Property Partition Suit | 478 | **697 / 651** | **3 → 0** | **5/5** | 1.000 | 11/14 (79%) | `partition_before_vs_after.docx`, `partition_before_vs_after.pdf` |
| `maintenance` | Maintenance Petition | 424 | **613 / 568** | **3 → 0** | **5/5** | 1.000 | 11/14 (79%) | `maintenance_before_vs_after.docx`, `maintenance_before_vs_after.pdf` |
| `writ` | Writ Petition | 445 | **694 / 642** | **3 → 0** | **5/5** | 1.000 | 11/14 (79%) | `writ_before_vs_after.docx`, `writ_before_vs_after.pdf` |

## Why All Five Sample Petitions Received 11/14 (79%)
Every sample petition honestly failed the exact same **three non-bug workflow/safety checks**:
1. **`placeholders`** — unresolved `[VERIFY ...]` fields requiring counsel confirmation before filing.
2. **`fictional_authority_guard`** — intentional safety flag detecting the attached synthetic `FICTIONAL TRAINING DOCUMENT`.
3. **`lawyer_approval`** — draft has not yet been approved by a qualified advocate.

Dynamic quality sensitivity testing (`phase3c_full_audit.py`) verified:
- **Degraded draft:** `5/14 (36%)`
- **Complete, non-fictional, approved draft:** **`14/14 (100%)`** (`+64%` delta)
