# Specialized Template Implementation — Phase 3C.1

## Summary
Upgraded all **18 previously generic-fallback templates** by creating [proceeding_profiles_extended.py](backend/app/services/proceeding_profiles_extended.py) and wiring it into [drafting_intelligence_service.py](backend/app/services/drafting_intelligence_service.py).

## Architecture (Zero Duplication, Preserved Legacy Court Format)
- **30/30 Registered Templates Specialized (`0/30` Generic Fallback):**
  - `3` exclusive court-copy composers (`Petition`, `Civil Application`, `Bail Application`) via `pleading_service.py` / `court_format.py`.
  - `4` dual-path templates (`Police Custody Objections`, `Counter Affidavit`, `Affidavit`, `Written Statement`): authentic `court_format.py` advocate copy preserved on default `advocate` layout; bespoke Phase 3C.1 archetype profiles engaged on `structured` layout.
  - `23` dedicated proceeding profiles (`8` Phase 3C + `15` new Phase 3C.1) inside `_PROCEEDING_PROFILES`.
- **Generic Fallback Preserved Safely** only for unexpected/unsupported document names outside the 30 registered types.

## Seven Distinct Document Archetypes Implemented (`build_archetype_sections`)
1. `commercial` (`Memorandum of Understanding`, `Agreement`) — Recitals, Scope, Deliverables, Consideration, Risk Allocation/Indemnity, Dispute Resolution, Witness Execution (NO court prayers).
2. `advisory` (`Case Summary`, `Legal Opinion`) — Executive Summary, Questions Presented / Posture, Record Inventory, Facts vs Allegations, Analysis, Risks/Gaps, Recommendations & Caveats (NO court prayers).
3. `sworn_affidavit` (`Affidavit`) — Deponent Affirmation, Source-Demarcated Sworn Statements, Evidentiary Notes, Annexures, Notary / Oath Commissioner Jurat.
4. `responsive` (`Counter Affidavit`, `Written Statement`, `Reply`) — Preliminary Objections, Para-wise Traverse (Order VIII Rules 3–5 CPC for WS; Without-Prejudice for Reply), Documentary Rebuttal, Dismissal/Reservation Prayer.
5. `appellate_revisional` (`Appeal Petition`, `Criminal Revision Petition`, `Discharge Petition`) — Impugned Order / Statutory Review Standard, Limitation Check, Record Exhibits, Grounds of Challenge, Stay/Discharge Prayer.
6. `litigation` (`Criminal Petition`, `Civil Petition`, `Family Court Petition`, `Divorce Petition`, `Interim Application`, `Injunction Application`) — Tailored blocks (`Order XXXIX` triad for Injunction, conciliation & non-collusion for Family/Divorce, main-suit linkage for IA).
7. `custom` (`Custom Document`) — Mandate-driven custom section structure & operative clauses.

## Files Created / Modified
- **Created:** `backend/app/services/proceeding_profiles_extended.py`, `backend/tests/test_phase3c1_templates.py`, `NYAYA_VEDA_DEMO/phase3c1_comparisons/*.{docx,pdf}` (36 files: 18 DOCX + 18 PDF).
- **Modified:** `backend/app/services/drafting_intelligence_service.py` (merged `EXTENDED_PROCEEDING_PROFILES`, wired `build_archetype_sections()`, hooked profile `counterarguments`, widened `prayer_completeness` regex for commercial/advisory operative clauses).
