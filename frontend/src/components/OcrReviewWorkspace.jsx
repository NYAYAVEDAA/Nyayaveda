import { useEffect, useState } from "react";
import {
  X,
  ZoomIn,
  ZoomOut,
  RotateCw,
  ChevronLeft,
  ChevronRight,
  CheckCircle2,
  AlertTriangle,
  Undo2,
  Redo2,
  RotateCcw,
  ShieldCheck,
  Table2,
  History,
  Save,
} from "lucide-react";
import { documentApi } from "../api/documentApi";

function confBadgeClass(category = "") {
  const c = String(category).toLowerCase();
  if (c.includes("high")) return "bg-emerald-100 text-emerald-900 border-emerald-200";
  if (c.includes("medium") || c.includes("legacy") || c.includes("manual")) return "bg-amber-100 text-amber-900 border-amber-200";
  return "bg-rose-100 text-rose-900 border-rose-200";
}

export function OcrReviewWorkspace({ documentId, onClose, onUpdated }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  const [page, setPage] = useState(1);
  const [rotate, setRotate] = useState(0);
  const [zoom, setZoom] = useState(100);
  const [previewUrl, setPreviewUrl] = useState("");
  const [previewErr, setPreviewErr] = useState("");

  const [text, setText] = useState("");
  const [undoStack, setUndoStack] = useState([]);
  const [redoStack, setRedoStack] = useState([]);
  const [findStr, setFindStr] = useState("");
  const [replaceStr, setReplaceStr] = useState("");
  const [summary, setSummary] = useState("");
  const [saving, setSaving] = useState(false);
  const [bottomTab, setBottomTab] = useState("fields"); // fields | tables | history

  const loadDetail = async () => {
    setLoading(true);
    setError("");
    try {
      const detail = await documentApi.getOcrReview(documentId);
      setData(detail);
      setText(detail.current_text || "");
      setUndoStack([]);
      setRedoStack([]);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load OCR review details.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadDetail();
  }, [documentId]);

  useEffect(() => {
    if (!data) return;
    let active = true;
    let objUrl = "";
    setPreviewErr("");
    documentApi
      .getPreviewPageBlob(documentId, page, rotate)
      .then((res) => {
        if (!active) return;
        objUrl = window.URL.createObjectURL(new Blob([res.data], { type: "image/png" }));
        setPreviewUrl(objUrl);
      })
      .catch(() => {
        if (!active) return;
        setPreviewUrl("");
        setPreviewErr("Visual preview available for PDF / PNG / JPG documents.");
      });
    return () => {
      active = false;
      if (objUrl) window.URL.revokeObjectURL(objUrl);
    };
  }, [documentId, data?.document_id, page, rotate]);

  const applyEdit = (nextText) => {
    setUndoStack((s) => [...s.slice(-24), text]);
    setRedoStack([]);
    setText(nextText);
  };

  const runAction = async (action, overrideText = null) => {
    if (!data) return;
    setSaving(true);
    setError("");
    setBanner("");
    try {
      const updated = await documentApi.submitOcrReview(documentId, {
        action,
        extracted_text: overrideText !== null ? overrideText : text,
        change_summary: summary.trim() || null,
        expected_revision: data.ocr_revision,
        reindex: action === "save_correction" || action === "approve" || action === "restore_raw",
      });
      setData(updated);
      setText(updated.current_text || "");
      setSummary("");
      setBanner(
        action === "approve"
          ? `Approved revision #${updated.ocr_revision} and reindexed for RAG/PLKI.`
          : action === "restore_raw"
            ? `Restored raw OCR text as revision #${updated.ocr_revision}.`
            : `Saved revision #${updated.ocr_revision} (${updated.ocr_review_status.replaceAll("_", " ")}).`
      );
      if (onUpdated) onUpdated();
    } catch (err) {
      setError(
        err.response?.status === 409
          ? err.response.data?.detail || "Revision conflict — reload to view the latest revision."
          : err.response?.data?.detail || "Could not update OCR transcription."
      );
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/60 p-2 sm:p-4 overflow-y-auto">
      <div className="flex max-h-[95vh] w-full max-w-6xl flex-col overflow-hidden rounded-2xl bg-white shadow-2xl border border-slate-200">
        {/* Header */}
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-slate-50 px-4 py-3">
          <div className="min-w-0">
            <h3 className="truncate text-base font-bold text-slate-900">
              OCR Review Workspace — {data?.file_name || "Loading…"}
            </h3>
            {data && (
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px]">
                <span className={`rounded-full border px-2 py-0.5 font-semibold ${confBadgeClass(data.confidence_category)}`}>
                  {data.confidence_category}
                  {data.confidence_avg !== null ? ` (${data.confidence_avg}%)` : ""}
                </span>
                <span className="rounded bg-indigo-50 px-2 py-0.5 font-semibold text-indigo-800">
                  {data.document_classification} • {data.language} • rev #{data.ocr_revision}
                </span>
                <span className="rounded bg-slate-200 px-2 py-0.5 font-semibold uppercase text-slate-800">
                  {String(data.ocr_review_status || "unreviewed").replaceAll("_", " ")}
                </span>
              </div>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close OCR review"
            className="rounded-lg border border-slate-300 bg-white p-1.5 text-slate-700 hover:bg-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Content */}
        <div className="flex-1 overflow-y-auto p-3 sm:p-4 space-y-4">
          {banner && <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-900">{banner}</div>}
          {error && <div className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800">{error}</div>}
          {data?.rescan_recommended && (
            <div className="flex items-center gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-950">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              Low image quality / confidence detected — rescan at 300 DPI or verify manually before relying in court drafts.
            </div>
          )}

          {loading ? (
            <p className="py-10 text-center text-sm text-slate-500">Loading encrypted OCR review details…</p>
          ) : data ? (
            <>
              <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                {/* LEFT PANEL — Original Document Preview */}
                <div className="flex min-w-0 flex-col rounded-xl border border-slate-200 bg-slate-50 overflow-hidden">
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-3 py-2 text-xs">
                    <span className="inline-flex items-center gap-1 font-semibold text-slate-800">
                      <ShieldCheck className="h-3.5 w-3.5 text-emerald-700" />
                      Original (Protected)
                    </span>
                    <div className="flex items-center gap-1">
                      <button type="button" onClick={() => setPage((p) => Math.max(1, p - 1))} disabled={page <= 1} className="rounded border border-slate-300 p-1 disabled:opacity-40" aria-label="Previous page"><ChevronLeft className="h-3.5 w-3.5" /></button>
                      <span className="px-1 font-mono">{page}/{data.page_count || 1}</span>
                      <button type="button" onClick={() => setPage((p) => Math.min(data.page_count || 1, p + 1))} disabled={page >= (data.page_count || 1)} className="rounded border border-slate-300 p-1 disabled:opacity-40" aria-label="Next page"><ChevronRight className="h-3.5 w-3.5" /></button>
                      <button type="button" onClick={() => setZoom((z) => Math.max(50, z - 25))} className="rounded border border-slate-300 p-1" aria-label="Zoom out"><ZoomOut className="h-3.5 w-3.5" /></button>
                      <span className="px-1 font-mono">{zoom}%</span>
                      <button type="button" onClick={() => setZoom((z) => Math.min(200, z + 25))} className="rounded border border-slate-300 p-1" aria-label="Zoom in"><ZoomIn className="h-3.5 w-3.5" /></button>
                      <button type="button" onClick={() => setRotate((r) => (r + 90) % 360)} className="rounded border border-slate-300 p-1" aria-label="Rotate preview"><RotateCw className="h-3.5 w-3.5" /></button>
                    </div>
                  </div>
                  <div className="max-h-[400px] min-h-[260px] overflow-auto p-3 flex items-start justify-center bg-slate-100">
                    {previewUrl ? (
                      <img
                        src={previewUrl}
                        alt={`Page ${page} preview`}
                        style={{ width: `${zoom}%`, maxWidth: zoom <= 100 ? "100%" : "none" }}
                        className="rounded border border-slate-300 bg-white shadow-xs"
                      />
                    ) : (
                      <p className="py-16 text-xs text-slate-500">{previewErr || "Loading preview…"}</p>
                    )}
                  </div>
                  <div className="border-t border-slate-200 bg-white px-3 py-1.5 font-mono text-[10px] text-slate-500 truncate">
                    SHA-256: {data.content_sha256 || "n/a"} • Engine: {data.ocr_engine}
                  </div>
                </div>

                {/* RIGHT PANEL — Editable Transcription */}
                <div className="flex min-w-0 flex-col rounded-xl border border-slate-200 bg-white p-3 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-slate-800">Extracted / Corrected Transcription</span>
                    <div className="flex items-center gap-1">
                      <button type="button" disabled={!undoStack.length} onClick={() => { const prev = undoStack[undoStack.length - 1]; setUndoStack((s) => s.slice(0, -1)); setRedoStack((r) => [...r, text]); setText(prev); }} className="rounded border border-slate-300 p-1 disabled:opacity-40" aria-label="Undo edit"><Undo2 className="h-3.5 w-3.5" /></button>
                      <button type="button" disabled={!redoStack.length} onClick={() => { const nxt = redoStack[redoStack.length - 1]; setRedoStack((r) => r.slice(0, -1)); setUndoStack((s) => [...s, text]); setText(nxt); }} className="rounded border border-slate-300 p-1 disabled:opacity-40" aria-label="Redo edit"><Redo2 className="h-3.5 w-3.5" /></button>
                    </div>
                  </div>
                  <div className="flex flex-wrap gap-1.5 text-xs">
                    <input placeholder="Find…" value={findStr} onChange={(e) => setFindStr(e.target.value)} className="min-w-[90px] flex-1 rounded border border-slate-300 px-2 py-1" />
                    <input placeholder="Replace…" value={replaceStr} onChange={(e) => setReplaceStr(e.target.value)} className="min-w-[90px] flex-1 rounded border border-slate-300 px-2 py-1" />
                    <button type="button" onClick={() => findStr && applyEdit(text.replaceAll(findStr, replaceStr))} className="rounded bg-slate-800 px-2.5 py-1 font-semibold text-white">Replace</button>
                  </div>
                  <textarea
                    rows={12}
                    aria-label="OCR transcription editor"
                    disabled={!data.can_edit}
                    value={text}
                    onChange={(e) => applyEdit(e.target.value)}
                    className="min-h-[220px] w-full flex-1 rounded-lg border border-slate-300 p-2.5 font-mono text-xs leading-5"
                  />
                  {data.can_edit && (
                    <>
                      <input
                        placeholder="Correction summary (e.g. Fixed Survey No. 45/4 -> 45/A)"
                        value={summary}
                        onChange={(e) => setSummary(e.target.value)}
                        className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                      />
                      <div className="flex flex-wrap gap-1.5">
                        <button type="button" disabled={saving} onClick={() => runAction("save_correction")} className="inline-flex items-center gap-1 rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"><Save className="h-3.5 w-3.5" />Save &amp; Reindex</button>
                        <button type="button" disabled={saving} onClick={() => runAction("approve")} className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-50"><CheckCircle2 className="h-3.5 w-3.5" />Approve &amp; Reindex</button>
                        <button type="button" disabled={saving} onClick={() => runAction("restore_raw")} className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-semibold text-slate-700"><RotateCcw className="h-3.5 w-3.5" />Restore Raw</button>
                        <button type="button" disabled={saving} onClick={() => runAction("mark_unreadable")} className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-900">Flag Unreadable</button>
                      </div>
                    </>
                  )}
                </div>
              </div>

              {/* BOTTOM COLLAPSIBLE DETAILS */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs space-y-3">
                <div className="flex flex-wrap gap-2">
                  {[
                    ["fields", `Legal Fields & Warnings (${(data.suspicious_values?.length || 0) + (data.suggested_corrections?.length || 0)} flagged)`],
                    ["tables", `Tables (${data.tables?.length || 0})`],
                    ["history", `Revisions (${data.revisions?.length || 0})`],
                  ].map(([id, lbl]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => setBottomTab(id)}
                      className={`inline-flex items-center gap-1 rounded-lg px-3 py-1 font-semibold ${
                        bottomTab === id ? "bg-indigo-700 text-white" : "bg-white border border-slate-300 text-slate-700"
                      }`}
                    >
                      {id === "tables" && <Table2 className="h-3.5 w-3.5" />}
                      {id === "history" && <History className="h-3.5 w-3.5" />}
                      {lbl}
                    </button>
                  ))}
                </div>

                {bottomTab === "fields" && (
                  <div className="space-y-2">
                    {data.preprocessing_applied?.length > 0 && (
                      <p className="text-[11px] text-slate-600">Preprocessing: {data.preprocessing_applied.join(", ")}</p>
                    )}
                    {data.suspicious_values?.length > 0 && (
                      <div className="space-y-1">
                        <div className="font-semibold text-rose-900">Suspicious Legal Values (Verify Against Original):</div>
                        {data.suspicious_values.map((sv, i) => (
                          <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 p-2">
                            <span>
                              <strong>{sv.field_name}</strong>: <code>{sv.value}</code> (p.{sv.page_no}) — {sv.reasons?.join("; ")}
                            </span>
                            {sv.suggested_value && data.can_edit && (
                              <button type="button" onClick={() => applyEdit(text.replace(sv.value, sv.suggested_value))} className="rounded bg-rose-700 px-2 py-0.5 text-[10px] font-semibold text-white">
                                Use Suggestion: {sv.suggested_value}
                              </button>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                    {data.suggested_corrections?.length > 0 && (
                      <div className="space-y-1">
                        <div className="font-semibold text-amber-900">Suggested Telugu Legal Term Corrections (Review Only):</div>
                        {data.suggested_corrections.map((sc, i) => (
                          <div key={i} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 p-2">
                            <span><code>{sc.original}</code> → <strong>{sc.suggested}</strong> ({sc.reason})</span>
                            {data.can_edit && (
                              <button type="button" onClick={() => applyEdit(text.replace(sc.original, sc.suggested))} className="rounded bg-amber-700 px-2 py-0.5 text-[10px] font-semibold text-white">Accept</button>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                    <div className="flex flex-wrap gap-1.5">
                      {(data.extracted_fields || []).slice(0, 18).map((f, i) => (
                        <span key={i} className="rounded border border-slate-200 bg-white px-2 py-0.5 text-[11px]">
                          <strong>{f.field_name}:</strong> {f.value} (p.{f.page_no})
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {bottomTab === "tables" && (
                  <div className="space-y-2">
                    {!(data.tables?.length) ? (
                      <p className="text-slate-500">No structured tables detected in this document.</p>
                    ) : (
                      data.tables.map((tb, ti) => (
                        <div key={ti} className="overflow-x-auto rounded-lg border border-slate-200 bg-white p-2">
                          <div className="mb-1 text-[11px] font-semibold text-slate-700">
                            Table {ti + 1} (p.{tb.page_no}) {tb.needs_manual_review ? "• Needs Manual Review" : "• Uniform Columns"}
                          </div>
                          <table className="w-full border-collapse text-left text-[11px]">
                            <thead><tr className="bg-slate-100">{tb.headers.map((h, hi) => <th key={hi} className="border border-slate-200 px-2 py-1">{h}</th>)}</tr></thead>
                            <tbody>{tb.rows.map((r, ri) => <tr key={ri}>{r.map((c, ci) => <td key={ci} className="border border-slate-200 px-2 py-1">{c}</td>)}</tr>)}</tbody>
                          </table>
                        </div>
                      ))
                    )}
                  </div>
                )}

                {bottomTab === "history" && (
                  <div className="space-y-1.5">
                    {(data.revisions || []).map((rv, ri) => (
                      <div key={ri} className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3 py-1.5">
                        <span><strong>Rev #{rv.revision}</strong> • {rv.change_summary} ({rv.actor_name})</span>
                        <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase">{rv.review_status}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
