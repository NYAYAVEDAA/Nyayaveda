# Phase 3C.1 Baseline Report — Complete 30-Template Inventory

**Date:** 2026-12-22  
**Pre-Phase-3C.1 Backup:** `scratch/Nyaya_Veda_PrePhase3C1_Backup.zip` (`335` files, `7.07 MB`)  
**Baseline Drafts Captured:** `scratch/phase3c1_baseline_18.json` (18 generic-fallback templates generated against synthetic baseline case before any edits).

## Exact Inventory of All 30 Registered Templates
| # | Template ID | Document Type | Baseline Status | Baseline Implementation | Missing Drafting Logic |
| ---: | --- | --- | --- | --- | --- |
| 1 | `tpl_custody_objections_v1` | Police Custody Objections | Specialized | `court_format.py` + `_PROCEEDING_PROFILES` | Preserve |
| 2 | `tpl_legal_notice_in_v2` | Legal Notice | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 3 | `tpl_petition_hc_v2` | Petition | Specialized | `pleading_service.py` (court copy) | Preserve |
| 4 | `tpl_counter_affidavit_v2` | Counter Affidavit | **Generic Fallback** | Shared framing | Needs Preliminary Objections, Para-wise Traversal, Deponent Affirmation |
| 5 | `tpl_affidavit_gen_v2` | Affidavit | **Generic Fallback** | Shared framing | Needs Sworn First-Person Statements & Oath Commissioner Jurat |
| 6 | `tpl_bail_bnss_v2` | Bail Application | Specialized | `pleading_service.py` (court copy) | Preserve |
| 7 | `tpl_civil_app_cpc_v2` | Civil Application | Specialized | `pleading_service.py` (court copy) | Preserve |
| 8 | `tpl_written_statement_cpc_v2` | Written Statement | **Generic Fallback** | Shared framing | Needs Order VIII Rule 2–5 Specific Denials, Limitation/Jurisdiction Objections |
| 9 | `tpl_mou_in_v2` | Memorandum of Understanding | **Generic Fallback** | Shared court-style framing | Non-court instrument: Recitals, Mutual Scope, Confidentiality, Term, Dispute Resolution, Witnesses |
| 10 | `tpl_agreement_contract_in_v2` | Agreement | **Generic Fallback** | Shared court-style framing | Non-court contract: Recitals, Consideration, Warranties, Indemnity, Termination, Governing Law, Execution |
| 11 | `tpl_case_summary_in_v2` | Case Summary | **Generic Fallback** | Shared court-style framing | Advisory brief: Executive Summary, Evidence Inventory, Issues, Gaps, Procedural Next Steps |
| 12 | `tpl_legal_opinion_in_v2` | Legal Opinion | **Generic Fallback** | Shared court-style framing | Advisory opinion: Questions Presented, Brief Answer, Analysis, Risks, Caveats |
| 13 | `tpl_reply_in_v2` | Reply | **Generic Fallback** | Shared framing | Refutation of Notice Claims, Without-Prejudice Reservation, Documentary Counter-Schedule |
| 14 | `tpl_custom_in_v2` | Custom Document | **Generic Fallback** | Shared framing | User-instructed custom instrument framing, custom section support, completeness checklist |
| 15 | `tpl_regular_bail_bnss_v2` | Regular Bail Petition | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 16 | `tpl_anticipatory_bail_bnss_v2` | Anticipatory Bail Petition | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 17 | `tpl_criminal_petition_bnss_v2` | Criminal Petition | **Generic Fallback** | Shared framing | Section 528 BNSS inherent jurisdiction, FIR/proceedings abuse analysis, quashing/stay prayers |
| 18 | `tpl_civil_petition_cpc_v2` | Civil Petition | **Generic Fallback** | Shared framing | CPC cause of action, maintainability, valuation/court fee, substantive civil decree prayer |
| 19 | `tpl_writ_petition_art226_v2` | Writ Petition | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 20 | `tpl_appeal_petition_v2` | Appeal Petition | **Generic Fallback** | Shared framing | Impugned decree/judgment identification, limitation check, Memorandum of Appeal grounds, stay prayer |
| 21 | `tpl_property_partition_v2` | Property Partition Suit | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 22 | `tpl_family_court_v2` | Family Court Petition | **Generic Fallback** | Shared framing | Family Courts Act jurisdiction, conciliation readiness, privacy safeguards, holistic relief |
| 23 | `tpl_maintenance_petition_v2` | Maintenance Petition | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 24 | `tpl_divorce_petition_v2` | Divorce Petition | **Generic Fallback** | Shared framing | Statutory ground verification, separation chronology, non-collusion & conciliation statement |
| 25 | `tpl_child_custody_v2` | Child Custody Petition | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 26 | `tpl_interim_app_v2` | Interim Application | **Generic Fallback** | Shared framing | Main suit linkage, urgent prejudice, interlocutory direction sought pending main matter |
| 27 | `tpl_consumer_complaint_cpa2019_v2` | Consumer Complaint | Specialized | `_PROCEEDING_PROFILES` | Preserve |
| 28 | `tpl_injunction_o39_v2` | Injunction Application | **Generic Fallback** | Shared framing | Order XXXIX Rule 1–2 CPC triad: Prima Facie Case, Balance of Convenience, Irreparable Injury |
| 29 | `tpl_criminal_revision_v2` | Criminal Revision Petition | **Generic Fallback** | Shared framing | Section 438/442 BNSS revisional scope: illegality, impropriety, jurisdictional error (no re-appreciation of facts) |
| 30 | `tpl_discharge_petition_v2` | Discharge Petition | **Generic Fallback** | Shared framing | Section 250/262 BNSS standard: absence of prima facie grave suspicion from prosecution record |

## Baseline Counts
- Total registered templates: **30**
- Specialized prior to Phase 3C.1: **12** (`4` court-copy + `8` dedicated profiles)
- Using generic fallback prior to Phase 3C.1: **18**
