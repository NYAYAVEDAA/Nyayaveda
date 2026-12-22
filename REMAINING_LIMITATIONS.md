# Remaining Limitations — Post Phase 3E

1. **No Handwritten OCR:** Pipeline targets printed/typed Indian legal documents; cursive/handwritten notes are NOT claimed supported.
2. **Real-World Noisy Scanned Court Stamps:** Benchmark uses HarfBuzz-shaped synthetic scans (clean + controlled skew/blur/shadow/rotation), not real crumpled/stamped photocopy archives.
3. **Telugu Word Error Rate (`18.21%`):** High char accuracy (`97.72%`), but minor vowel-sign/conjunct errors cause whole-word mismatches — lawyer review remains mandatory.
4. **No OpenCV / Perspective Homography:** Adaptive Pillow 13 handles rotation, deskew, shadow leveling, border crop, blur sharpening; extreme perspective trapezoid warps on angled mobile photos remain limited.
5. **External Research, Neural Embeddings & Live Neon Migrations:** Intentionally disabled/pending per safety boundaries.
6. **Upstream Starlette Deprecation Warning:** Unchanged inside `starlette.testclient`.
