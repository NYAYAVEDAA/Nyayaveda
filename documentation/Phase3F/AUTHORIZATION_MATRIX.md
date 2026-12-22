# NYAYAVEDA — Phase 3F: Authorization Matrix

All checks executed via live HTTP calls against isolated SQLite using 6 synthetic accounts (`Senior Lawyer A`, `Junior Lawyer A`, `Senior Lawyer B`, `Independent Lawyer`, `Public Client`, `Audit Admin`).

| Resource / Action | Owner (`Sr A`) | Assigned `Jr A` (Active) | Assigned `Jr A` (Revoked) | Unrelated `Sr B` | Independent Lawyer | `public_user` | `admin` |
|---|---|---|---|---|---|---|---|
| `GET /cases` / `GET /cases/{cid_a}` | **200 Allow** | 200 Allow (assigned) | **403 Deny** | **403/404 Deny** | **403/404 Deny** | **403 Deny** | Role-scoped |
| `GET /documents/{doc_a}` | **200 Allow** | 200 Allow (active) | **403 Deny** | **403/404 Deny** | **403/404 Deny** | **403 Deny** | Owner/Admin ACL |
| `GET /documents/{doc_a}/ocr-review` | **200 Allow** | 200 Allow (active) | **403 Deny** | **403/404 Deny** | **403/404 Deny** | **403 Deny** | Owner/Admin ACL |
| `GET /documents/{doc_a}/preview-page` | **200 Allow** | 200 Allow (active) | **403 Deny** | **403/404 Deny** | **403/404 Deny** | **403 Deny** | Owner/Admin ACL |
| `GET /knowledge` (Sr A private note) | **Visible** | **Visible only when granted & unexpired** | **Hidden** (revoked/expired) | **Hidden** | **Hidden** | **403 Deny** | **Hidden** (private PLKI isolated even from admin!) |
| `GET /drafts/{did_a}` | **200 Allow** | Active case access | **403 Deny** | **403/404 Deny** | **403/404 Deny** | **403 Deny** | Role-scoped |
| `GET /admin/users` | **403/404 Deny** | **403/404 Deny** | **403/404 Deny** | **403/404 Deny** | **403/404 Deny** | **403/404 Deny** | **200 Allow** |

## Senior–Junior PLKI Sharing Lifecycle Verified
1. **Grant created** (`POST /knowledge/{ref_a}/share/{jr_a}?firm={fid_a}&version={rev}&expires_in_days=7`): `200 OK`; `Jr A` sees shared reference.
2. **Grant expired** (`expires_at` moved to past): `Jr A` immediately stops seeing reference.
3. **Case membership revoked** (`access_status = "revoked"`): `Jr A` immediately receives `403` on both document read and OCR review.
4. **Cross-firm isolation & revision invalidation:** Verified in Playwright `plki_permissions.spec.js` (cross-firm lawyer blocked; v2 revision wipes prior grant; reader cannot download original or view old version).
