# PHASE 3C — BASELINE DRAFTING AUDIT REPORT

> Audited directly from live source files and captured real **Version A (pre-Phase 3C)** outputs (`scratch/phase3c_version_a.json`). Zero production Neon access, zero `backend/.env` changes (`SHA-256: c1a51b111b12d8f3`), zero Redis, zero neural embedding installs.

## 1. Template Registry Audit (30 Existing Types)
- **Total templates:** `30` (`draft_template_service.py`).
- **Specialized body composers (9):** `Police Custody Objections`, `Bail Application`, `Legal Notice`, `Counter Affidavit`, `Written Statement`, `Reply`, `Affidavit`, `Memorandum of Understanding`, `Agreement` (plus `court_format.py` / `pleading_service.py` advocate copy).
- **Generic fallback body sharing `else:` branch (21):** `Regular Bail Petition`, `Anticipatory Bail Petition`, `Criminal Petition`, `Civil Petition`, `Writ Petition`, `Appeal Petition`, `Property Partition Suit`, `Family Court Petition`, `Maintenance Petition`, `Divorce Petition`, `Child Custody Petition`, `Interim Application`, `Consumer Complaint`, `Injunction Application`, `Criminal Revision Petition`, `Discharge Petition`, `Petition`, `Civil Application`, `Case Summary`, `Legal Opinion`, `Custom Document`.

## 2. Real Version A Baseline Word Counts (Captured Pre-Phase 3C)
| Case Key | Document Type | Version A Words | Version A Chars | Validation Status |
|---|---|---|---|---|
| `bail` | `Regular Bail Petition` | `483` | `3,522` | `contains_conflicting_information` / `needs_information` |
| `custody` | `Police Custody Objections` | `425` | `3,098` | `needs_information` |
| `partition` | `Property Partition Suit` | `478` | `3,489` | `needs_information` |
| `maintenance` | `Maintenance Petition` | `424` | `3,104` | `needs_information` |
| `writ` | `Writ Petition` | `445` | `3,221` | `needs_information` |

## 3. Concrete Defects Found in Version A
1. **Identical Generic Prose Structure:** All 21 structured templates emitted the exact same `TEMPLATE STRUCTURE: ... / 1. LAWYER INSTRUCTIONS / 2. ESTABLISHED FACTS / 3. ALLEGATIONS / 4. GROUNDS / 7. PRAYER` skeleton instead of proceeding-specific headings, chronology, jurisdiction, maintainability, and relief clauses.
2. **Mechanical Internal Labels Leaked into Draft Prose:** `_weave_approved_plki_section()` literally printed `- Case Fact:`, `- Supporting Evidence:`, `- Applicable Provision / Citation:`, `- Legal Reasoning:`, and `- Relief Connection:` directly inside the court-facing text instead of flowing natural advocate paragraphs.
3. **Missing List of Dates & Chronology Extraction:** Version A did not extract an ordered event chronology table directly from case description + authorized documents.
4. **Fictional Training Authorities Not Explicitly Guarded:** Fictional training judgments (e.g., `FICTIONAL TRAINING DOCUMENT`) were woven without a mandatory non-authority warning banner distinguishing them from real court precedents.
5. **No Dedicated Case-Specific Missing Information Engine:** Pre-generation checklist was not classified into `Required`, `Recommended`, `Optional`, and `Requires Legal Verification`.
6. **No 10 Interactive Drafting Tools:** Only a single dropdown (`AI Improve`) existed; lacked `Strengthen Argument`, `Expand Paragraph`, `Find Weaknesses`, `Improve Legal Language`, `Check Missing Grounds`, `Generate Counterarguments`, `Validate Citations`, `Explain Draft`, `Regenerate Section`, and paragraph-level `Compare Drafts` with Accept/Reject/Undo.
7. **Plaintext `localStorage` Autosave (Confidentiality Gap):** Phase 3A stored confidential draft text inside browser `localStorage` instead of encrypted, owner-scoped backend autosave storage (`draft_autosaves`).
8. **Missing Separate Internal Source / Quality Review Export:** Court-facing draft and internal lawyer quality/citation audit were not cleanly separated.
9. **No Transparent 14-Check Draft Quality Review Panel:** Missing structured panel with clickable field/paragraph jump links.
10. **Model Fallback Transparency:** Offline demo runs deterministic/template/retrieval engines — every tool and draft must explicitly label `engine_source` (`local_rule_based`, `template_processing`, `retrieval_extraction`, or `openrouter_llm`).

## 4. Pre-Change Backup
- **Archive:** `scratch/Nyaya_Veda_PrePhase3C_Backup.zip` (`319` files, `7,189.0 KB`, `backend/.env` SHA-256: `c1a51b111b12d8f3`).
