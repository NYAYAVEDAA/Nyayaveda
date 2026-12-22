# Petition Comparison Report — Without PLKI vs With Approved PLKI

> All drafts use synthetic demonstration cases and fictional training judgments (`FICTIONAL TRAINING DOCUMENT — NOT A REAL COURT AUTHORITY`).

| Petition Type | Petition A (Without PLKI) | Petition B (With Approved PLKI) | Training Marker Included | Citation Grounded |
|---|---|---|---|---|
| Regular Bail Petition | 2521 chars / 12 refs | 4169 chars / 13 refs | `False` → **`True`** | `True` |
| Property Partition Suit | 2292 chars / 5 refs | 4217 chars / 6 refs | `False` → **`True`** | `True` |
| Police Custody Objections | 1773 chars / 3 refs | 3612 chars / 4 refs | `False` → **`True`** | `True` |
| Maintenance Petition | 1777 chars / 4 refs | 3539 chars / 5 refs | `False` → **`True`** | `True` |

## Key Improvements Observed in Petition B (Bail — Regular Bail Petition)
- **Substantive Grounds Integration:** Petition B inserts `APPROVED LEGAL AUTHORITIES & REASONING` directly *before* the Prayer clause, connecting `Case Fact → Supporting Evidence → Applicable Provision → Approved Authority → Legal Reasoning → Relief Connection`.
- **Source Traceability:** Petition B adds `plki_approved_reference` entries with exact `ref_id`, `revision`, `page_no`, and `para_no`.
- **Strict Approval Gate:** Unapproved private notes (`Senior Private Confidential Strategy`) and Independent Advocate notes (`INDEPENDENT-ADVOCATE-SECRET-OMEGA`) are excluded from both petitions.
