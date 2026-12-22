import PetitionBrief, { DraftReader, usesBrief } from "./PetitionBrief";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  MessageSquareText,
  Lock,
  Globe,
  FileSignature,
  CheckCircle2,
  AlertTriangle,
  FileSpreadsheet,
  FileDown,
  Send,
  BookOpen,
  ChevronDown,
  ChevronRight,
  Search,
  Columns2,
  FileEdit,
  Eye,
  Save,
  Sparkles,
  ShieldCheck,
  Undo2,
  Redo2,
  Replace,
  FileText,
  BrainCircuit,
} from "lucide-react";
import api from "../api/client";
import { draftReportApi } from "../api/draftReportApi";
import { notesRagApi } from "../api/notesRagApi";
import { useAuth } from "../context/AuthContext";

const DRAFT_TYPES = [
  "Legal Notice",
  "Petition",
  "Counter Affidavit",
  "Affidavit",
  "Bail Application",
  "Regular Bail Petition",
  "Anticipatory Bail Petition",
  "Police Custody Objections",
  "Criminal Petition",
  "Civil Petition",
  "Writ Petition",
  "Appeal Petition",
  "Property Partition Suit",
  "Family Court Petition",
  "Maintenance Petition",
  "Divorce Petition",
  "Child Custody Petition",
  "Interim Application",
  "Consumer Complaint",
  "Injunction Application",
  "Criminal Revision Petition",
  "Discharge Petition",
  "Civil Application",
  "Written Statement",
  "Memorandum of Understanding",
  "Agreement",
  "Case Summary",
  "Legal Opinion",
  "Reply",
  "Custom Document",
];

const DRAFTING_MODES = [
  { id: "detailed_professional", label: "Standard Professional Draft" },
  { id: "concise", label: "Concise Draft" },
  { id: "detailed_advocate", label: "Detailed Advocate Draft" },
  { id: "comprehensive_review", label: "Comprehensive Review (with Internal Notes)" },
  { id: "personalized", label: "Lawyer-Approved Personalized Draft" },
];

const DRAFTING_TOOLS = [
  { id: "strengthen_argument", label: "Strengthen Argument" },
  { id: "expand_paragraph", label: "Expand Paragraph" },
  { id: "find_weaknesses", label: "Find Weaknesses" },
  { id: "improve_legal_language", label: "Improve Legal Language" },
  { id: "check_missing_grounds", label: "Check Missing Grounds" },
  { id: "generate_counterarguments", label: "Generate Counterarguments" },
  { id: "validate_citations", label: "Validate Citations" },
  { id: "explain_draft", label: "Explain Draft (EN / TE / HI)" },
  { id: "regenerate_section", label: "Regenerate Section" },
  { id: "compare_drafts", label: "Compare Drafts" },
];

const TIER_BADGES = {
  required: "bg-rose-100 text-rose-800 border-rose-200",
  recommended: "bg-amber-100 text-amber-900 border-amber-200",
  optional: "bg-slate-100 text-slate-700 border-slate-200",
  legal_verification: "bg-purple-100 text-purple-900 border-purple-200",
};

const IMPROVE_ACTIONS = [
  { id: "improve_clarity", label: "Improve Clarity" },
  { id: "correct_grammar", label: "Correct Grammar" },
  { id: "simplify_language", label: "Simplify Legal Language" },
  { id: "improve_structure", label: "Improve Structure / Missing Sections" },
  { id: "expand_with_verified_sources", label: "Add new case record excerpts" },
  { id: "remove_unsupported_statements", label: "Remove Unsupported Citations" },
];

export function NotesRagTab({
  caseId,
  caseMembers,
  notes,
  onNotesChanged,
  setError,
  setBanner,
}) {
  const { user } = useAuth();
  const [noteForm, setNoteForm] = useState({ title: "", note_text: "", visibility: "private" });
  const [savingNote, setSavingNote] = useState(false);

  const [ragQuery, setRagQuery] = useState("");
  const [ragResult, setRagResult] = useState(null);
  const [querying, setQuerying] = useState(false);

  const [sharingNote, setSharingNote] = useState(null);
  const [noteAclRows, setNoteAclRows] = useState([]);

  const handleCreateNote = async (e) => {
    e.preventDefault();
    setSavingNote(true);
    setError("");
    setBanner("");
    try {
      await notesRagApi.createNote(caseId, noteForm);
      setNoteForm({ title: "", note_text: "", visibility: "private" });
      setBanner("Case note saved.");
      onNotesChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not create note.");
    } finally {
      setSavingNote(false);
    }
  };

  const handleQueryRag = async (e) => {
    e.preventDefault();
    setQuerying(true);
    setError("");
    try {
      const res = await notesRagApi.queryRag(caseId, ragQuery);
      setRagResult(res);
    } catch (err) {
      setError(err.response?.data?.detail || "RAG search failed.");
    } finally {
      setQuerying(false);
    }
  };

  const openNoteAcl = async (note) => {
    setSharingNote(note);
    try {
      const rows = await notesRagApi.getNotePermissions(note.note_id);
      setNoteAclRows(rows);
    } catch {
      setNoteAclRows([]);
    }
  };

  const handleGrantNoteAcl = async (targetUserId, canView) => {
    if (!sharingNote) return;
    try {
      const rows = await notesRagApi.setNotePermission(sharingNote.note_id, {
        user_id: targetUserId,
        can_view: canView,
        can_edit: false,
        can_share: false,
      });
      setNoteAclRows(rows);
      setBanner("Note sharing permissions updated.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update note permission.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
        <h3 className="flex items-center gap-2 font-semibold text-slate-900">
          <MessageSquareText className="h-5 w-5 text-indigo-700" />
          Permission-Aware Legal RAG Search
        </h3>
        <p className="mt-1 text-xs text-slate-600">
          Queries retrieve answers strictly from documents and notes you are authorized to view.
        </p>

        <form onSubmit={handleQueryRag} className="mt-3 flex flex-wrap gap-2">
          <input
            required
            minLength={3}
            placeholder="Ask a natural-language question over authorized case records & notes..."
            value={ragQuery}
            onChange={(e) => setRagQuery(e.target.value)}
            className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={querying}
            className="inline-flex items-center gap-1.5 rounded-xl bg-indigo-700 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            <Send className="h-4 w-4" />
            {querying ? "Searching..." : "Ask RAG"}
          </button>
        </form>

        {ragResult && (
          <div className="mt-4 space-y-3 rounded-xl border border-indigo-200 bg-white p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <span className="font-semibold text-indigo-700">Grounded Answer</span>
              <span className="font-mono">
                Engine: {ragResult.engine_source} • Authorized sources:{" "}
                {ragResult.authorized_sources_count}
              </span>
            </div>
            <p className="text-sm text-slate-800">{ragResult.answer}</p>
            {ragResult.citations.length > 0 && (
              <div className="space-y-2 border-t border-slate-100 pt-3">
                <span className="text-xs font-semibold uppercase text-slate-500">Citations</span>
                {ragResult.citations.map((c, idx) => (
                  <div key={idx} className="rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700">
                    <span className="font-semibold text-indigo-700">
                      [{c.source_type.toUpperCase()}: {c.source_name} • p.{c.page_no}]
                    </span>{" "}
                    {c.excerpt}
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>

      <form
        onSubmit={handleCreateNote}
        className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <h3 className="font-semibold text-slate-900">Create Private or Shared Case Note</h3>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            required
            minLength={2}
            placeholder="Note Title..."
            value={noteForm.title}
            onChange={(e) => setNoteForm({ ...noteForm, title: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm sm:col-span-2"
          />
          <select
            value={noteForm.visibility}
            onChange={(e) => setNoteForm({ ...noteForm, visibility: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="private">Private (Owner Only)</option>
            <option value="shared">Shared (Active Case Team)</option>
          </select>
        </div>
        <textarea
          required
          minLength={3}
          rows={3}
          placeholder="Write strategy notes, hearing observations, or client instructions..."
          value={noteForm.note_text}
          onChange={(e) => setNoteForm({ ...noteForm, note_text: e.target.value })}
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={savingNote}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          {savingNote ? "Saving..." : "Save Note"}
        </button>
      </form>

      <div className="space-y-3">
        {notes.map((n) => (
          <div key={n.note_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h4 className="font-semibold text-slate-900">{n.title}</h4>
                <span
                  className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    n.visibility === "private"
                      ? "bg-amber-50 text-amber-800"
                      : "bg-emerald-50 text-emerald-800"
                  }`}
                >
                  {n.visibility === "private" ? (
                    <Lock className="h-3 w-3" />
                  ) : (
                    <Globe className="h-3 w-3" />
                  )}
                  {n.visibility}
                </span>
              </div>
              {n.my_permissions.can_share && (
                <button
                  onClick={() => openNoteAcl(n)}
                  className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                >
                  Share Permissions
                </button>
              )}
            </div>
            <p className="mt-2 whitespace-pre-wrap text-sm text-slate-700">{n.note_text}</p>
            <p className="mt-2 text-xs text-slate-400">
              Author: {n.owner_name} • {new Date(n.updated_at).toLocaleString()}
            </p>
          </div>
        ))}
      </div>

      {sharingNote && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl">
            <h3 className="text-lg font-bold text-slate-900">Share Note: {sharingNote.title}</h3>
            <div className="mt-4 space-y-2">
              {caseMembers
                .filter((m) => m.user_id !== user.user_id && m.user_id !== sharingNote.owner_id)
                .map((m) => {
                  const row = noteAclRows.find((r) => r.user_id === m.user_id);
                  const allowed = row ? row.can_view : sharingNote.visibility === "shared";
                  return (
                    <div
                      key={m.user_id}
                      className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-sm"
                    >
                      <span>{m.user_name}</span>
                      <button
                        onClick={() => handleGrantNoteAcl(m.user_id, !allowed)}
                        className={`rounded px-3 py-1 text-xs font-semibold ${
                          allowed ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"
                        }`}
                      >
                        {allowed ? "Can View" : "Hidden"}
                      </button>
                    </div>
                  );
                })}
            </div>
            <div className="mt-4 flex justify-end">
              <button
                onClick={() => setSharingNote(null)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

const PLACEHOLDER_RE = /\[(?:[^\[\]\n]*(?:VERIFY|INSERT|DATE|ADDRESS|SIGNATURE|COUNSEL|CUSTOM|DEPONENT|SIGNATORY|CONSIDERATION|WITNESS|SUPPLEMENTED|TODO|TBD|NAME|FILL|PLACEHOLDER|SURVEY|IMPUGNED|INCOME|CHARGESHEET|ORDINARY|CHILD|IA NO|SCHEDULE|LIMITATION|LAST RESIDED|REASON FOR|FIR NO|SUIT|APPREHENSION)[^\[\]\n]*)\]/gi;
const CITATION_RE = /(?:\(\d{4}\)\s*\d+\s*SCC\s*\d+|AIR\s+\d{4}\s+[A-Z]+\s+\d+|\[S\d+\]|\b(?:Section|Sec\.?|Order|Article)\s+[0-9A-Za-z()\-]+(?:\s+(?:BNSS|BNS|BSA|IPC|CrPC|CPC|IEA|TPA|CPA))?)/gi;

function extractDraftTokens(text) {
  const src = String(text || "");
  const placeholders = [...new Set(src.match(PLACEHOLDER_RE) || [])];
  const citations = [...new Set(src.match(CITATION_RE) || [])];
  return { placeholders, citations };
}

function HighlightedDraftPreview({ text, activeTerm, containerRef }) {
  const parts = useMemo(() => {
    const src = String(text || "");
    if (!src) return [];
    const combined = new RegExp(
      `(${PLACEHOLDER_RE.source})|(${CITATION_RE.source})`,
      "gi"
    );
    const out = [];
    let last = 0;
    let m;
    while ((m = combined.exec(src)) !== null) {
      if (m.index > last) out.push({ kind: "text", val: src.slice(last, m.index) });
      if (m[1]) out.push({ kind: "placeholder", val: m[0] });
      else out.push({ kind: "citation", val: m[0] });
      last = combined.lastIndex;
    }
    if (last < src.length) out.push({ kind: "text", val: src.slice(last) });
    return out;
  }, [text]);

  useEffect(() => {
    if (!activeTerm || !containerRef?.current) return;
    const target = Array.from(containerRef.current.querySelectorAll("[data-token]")).find(
      (el) => el.getAttribute("data-token") === activeTerm
    );
    if (target) {
      target.scrollIntoView({ behavior: "smooth", block: "center" });
    }
  }, [activeTerm, containerRef]);

  return (
    <div
      ref={containerRef}
      className="max-h-[420px] overflow-auto rounded-xl border border-slate-200 bg-slate-50 p-4 font-serif text-xs leading-6 whitespace-pre-wrap text-slate-800"
      aria-label="Live highlighted draft preview"
    >
      {parts.map((p, idx) => {
        if (p.kind === "placeholder") {
          const isActive = activeTerm === p.val;
          return (
            <mark
              key={idx}
              data-token={p.val}
              className={`rounded px-1 py-0.5 font-sans font-semibold text-amber-950 ${
                isActive ? "bg-amber-400 ring-2 ring-amber-600" : "bg-amber-200/80"
              }`}
            >
              {p.val}
            </mark>
          );
        }
        if (p.kind === "citation") {
          const isActive = activeTerm === p.val;
          return (
            <mark
              key={idx}
              data-token={p.val}
              className={`rounded px-1 py-0.5 font-sans font-semibold text-indigo-950 ${
                isActive ? "bg-indigo-300 ring-2 ring-indigo-600" : "bg-indigo-100"
              }`}
            >
              {p.val}
            </mark>
          );
        }
        return <span key={idx}>{p.val}</span>;
      })}
    </div>
  );
}

const DRAFT_STATUS_OPTIONS = [
  { value: "", label: "All Statuses" },
  { value: "draft_generated", label: "Draft Generated" },
  { value: "in_review", label: "In Review" },
  { value: "changes_requested", label: "Changes Requested" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
];

export function DraftingStudioTab({
  caseId,
  drafts,
  onDraftsChanged,
  setError,
  setBanner,
}) {
  const { user } = useAuth();
  const [briefs, setBriefs] = useState({});
  const [genForm, setGenForm] = useState({
    document_type: "Bail Application",
    language: "English",
    jurisdiction: "",
    instructions: "",
    drafting_mode: "detailed_professional",
  });
  const [knowledgeOpts, setKnowledgeOpts] = useState({
    use_personal_knowledge: true,
    use_previous_cases: true,
    use_shared_chamber: true,
    use_verified_knowledge: true,
    allow_external_research: false,
    use_approved_templates: true,
    style_id: "",
  });
  const [approvedRefs, setApprovedRefs] = useState([]);
  const [stylesList, setStylesList] = useState([]);

  // Phase 3A: Collapsible cards, search, filters, pagination, split-screen editor, autosave, highlights
  const [searchQuery, setSearchQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [pageSize, setPageSize] = useState(5);
  const [page, setPage] = useState(1);
  const [expandedIds, setExpandedIds] = useState(() => new Set());
  const [editorMode, setEditorMode] = useState("split"); // split | edit | preview
  // Phase 3C: Encrypted backend autosave, legacy local recovery, undo/redo, find/replace, 3-panel intelligence/tools/quality
  const [autosaveStatus, setAutosaveStatus] = useState({}); // { [draftId]: { state, label, seq, conflict } }
  const [legacyRecovery, setLegacyRecovery] = useState({}); // { [draftId]: { content, savedAt } }
  const [serverRecovery, setServerRecovery] = useState({}); // { [draftId]: autosaveRow }
  const [activeHighlight, setActiveHighlight] = useState({}); // { [draftId]: token }
  const [undoStack, setUndoStack] = useState([]);
  const [redoStack, setRedoStack] = useState([]);
  const [findText, setFindText] = useState("");
  const [replaceText, setReplaceText] = useState("");
  const [showFindBar, setShowFindBar] = useState(false);

  const [showIntelPanel, setShowIntelPanel] = useState(false);
  const [intelData, setIntelData] = useState(null);
  const [intelLoading, setIntelLoading] = useState(false);

  const [qualityByDraft, setQualityByDraft] = useState({});
  const [qualityLoadingId, setQualityLoadingId] = useState(null);

  const [toolsOpenId, setToolsOpenId] = useState(null);
  const [toolSelect, setToolSelect] = useState({});
  const [toolSection, setToolSection] = useState({});
  const [toolLang, setToolLang] = useState({});
  const [toolInstructions, setToolInstructions] = useState({});
  const [toolLoadingId, setToolLoadingId] = useState(null);
  const [toolResultByDraft, setToolResultByDraft] = useState({});
  const [toolEditText, setToolEditText] = useState({});
  const [lastToolUndo, setLastToolUndo] = useState({});

  const previewRefs = useRef({});
  const autosaveTimerRef = useRef(null);
  const autosaveSeqRef = useRef({});

  useEffect(() => {
    api
      .get(`/knowledge/cases/${caseId}/approvals`)
      .then((r) => setApprovedRefs(r.data || []))
      .catch(() => setApprovedRefs([]));
    api
      .get("/knowledge/styles")
      .then((r) => setStylesList((r.data || []).filter((s) => s.approved && s.enabled)))
      .catch(() => setStylesList([]));
  }, [caseId]);

  // Keep newest draft expanded automatically so first/just-generated drafts are immediately readable
  useEffect(() => {
    if (!drafts.length) return;
    setExpandedIds((prev) => {
      if (prev.size > 0) return prev;
      return new Set([drafts[0].draft_id]);
    });
  }, [drafts]);

  // Reset to page 1 when filters change
  useEffect(() => {
    setPage(1);
  }, [searchQuery, typeFilter, statusFilter, pageSize]);

  const revokeApproval = async (approvalId) => {
    try {
      await api.delete(`/knowledge/cases/${caseId}/approvals/${approvalId}`);
      setApprovedRefs((old) => old.filter((a) => a.approval_id !== approvalId));
      setBanner("Removed approved PLKI reference from this case.");
    } catch {
      setError("Could not revoke reference approval.");
    }
  };
  const localCourt = usesBrief(genForm.document_type) && briefs[caseId + genForm.document_type]?.layout !== "structured";
  const [generating, setGenerating] = useState(false);
  const [editingId, setEditingId] = useState(null);
  const [editContent, setEditContent] = useState("");
  const [changeSummary, setChangeSummary] = useState("");
  const [reviewNotes, setReviewNotes] = useState({});
  const [improveAction, setImproveAction] = useState({});
  const [improvingId, setImprovingId] = useState(null);
  const [versionsByDraft, setVersionsByDraft] = useState({});
  const [compareByDraft, setCompareByDraft] = useState({});
  const [openSourcesId, setOpenSourcesId] = useState(null);

  const canApprove = ["senior", "advocate", "admin"].includes(user.role);

  const availableTypes = useMemo(
    () => [...new Set(drafts.map((d) => d.document_type).filter(Boolean))].sort(),
    [drafts]
  );

  const filteredDrafts = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return drafts.filter((d) => {
      if (typeFilter && d.document_type !== typeFilter) return false;
      if (statusFilter && d.review_status !== statusFilter) return false;
      if (!q) return true;
      const hay = `${d.title} ${d.document_type} ${d.jurisdiction || ""} ${d.draft_content || ""}`.toLowerCase();
      return hay.includes(q);
    });
  }, [drafts, searchQuery, typeFilter, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(filteredDrafts.length / pageSize));
  const safePage = Math.min(page, totalPages);
  const startIdx = (safePage - 1) * pageSize;
  const pagedDrafts = filteredDrafts.slice(startIdx, startIdx + pageSize);

  const toggleExpanded = (draftId) => {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(draftId)) next.delete(draftId);
      else next.add(draftId);
      return next;
    });
  };

  const expandAllVisible = () => setExpandedIds(new Set(pagedDrafts.map((d) => d.draft_id)));
  const collapseAll = () => setExpandedIds(new Set());

  const autosaveKey = (draftId) => `nyaya_draft_autosave_${caseId}_${draftId}`;

  const purgeLegacyLocal = (draftId) => {
    try {
      localStorage.removeItem(autosaveKey(draftId));
    } catch {
      // ignore storage errors
    }
    setLegacyRecovery((prev) => {
      const next = { ...prev };
      delete next[draftId];
      return next;
    });
  };

  const pushEditorContent = (draftId, nextText, baseVersion, trackUndo = true) => {
    if (trackUndo) {
      setUndoStack((s) => [...s.slice(-24), editContent]);
      setRedoStack([]);
    }
    setEditContent(nextText);
    scheduleAutosave(draftId, nextText, baseVersion);
  };

  const scheduleAutosave = (draftId, content, baseVersion = 1, forceOverwrite = false) => {
    setAutosaveStatus((prev) => ({
      ...prev,
      [draftId]: { ...(prev[draftId] || {}), state: "saving", label: "Saving encrypted copy…", conflict: false },
    }));
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    autosaveTimerRef.current = setTimeout(async () => {
      const expectedSeq = autosaveSeqRef.current[draftId] ?? 0;
      const attemptSave = async () =>
        draftReportApi.saveAutosave(draftId, {
          draft_content: content,
          base_version_number: baseVersion,
          expected_revision_seq: forceOverwrite ? null : expectedSeq,
          change_summary: "Encrypted working autosave",
          force_overwrite: forceOverwrite,
        });
      try {
        let saved;
        try {
          saved = await attemptSave();
        } catch (firstErr) {
          if (firstErr?.response?.status === 409) throw firstErr;
          saved = await attemptSave();
        }
        autosaveSeqRef.current[draftId] = saved.revision_seq;
        const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
        setAutosaveStatus((prev) => ({
          ...prev,
          [draftId]: {
            state: "saved",
            seq: saved.revision_seq,
            conflict: false,
            label: `Saved encrypted (rev #${saved.revision_seq}) at ${ts}`,
          },
        }));
      } catch (err) {
        if (err?.response?.status === 409) {
          setAutosaveStatus((prev) => ({
            ...prev,
            [draftId]: {
              state: "conflict",
              conflict: true,
              label: "Version/autosave conflict (409) — reload or overwrite",
            },
          }));
        } else {
          setAutosaveStatus((prev) => ({
            ...prev,
            [draftId]: {
              state: "error",
              conflict: false,
              label: "Encrypted autosave unavailable — please save version manually",
            },
          }));
        }
      }
    }, 750);
  };

  useEffect(() => () => {
    if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
  }, []);

  const loadCaseIntelligence = async (docTypeOverride = null) => {
    setIntelLoading(true);
    try {
      const data = await draftReportApi.getCaseIntelligence(
        caseId,
        docTypeOverride || genForm.document_type
      );
      setIntelData(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load case intelligence.");
    } finally {
      setIntelLoading(false);
    }
  };

  const toggleQuality = async (draftId) => {
    if (qualityByDraft[draftId]) {
      setQualityByDraft((prev) => {
        const next = { ...prev };
        delete next[draftId];
        return next;
      });
      return;
    }
    setQualityLoadingId(draftId);
    try {
      const data = await draftReportApi.getDraftQuality(draftId);
      setQualityByDraft((prev) => ({ ...prev, [draftId]: data }));
    } catch (err) {
      setError(err.response?.data?.detail || "Could not run 14-point quality review.");
    } finally {
      setQualityLoadingId(null);
    }
  };

  const handleRunTool = async (d) => {
    const tool = toolSelect[d.draft_id] || "strengthen_argument";
    setToolLoadingId(d.draft_id);
    setError("");
    try {
      const selText =
        editingId === d.draft_id
          ? editContent.slice(0, 1800)
          : (d.draft_content || "").slice(0, 1800);
      const res = await draftReportApi.runDraftTool(d.draft_id, {
        tool,
        selected_text: selText,
        target_section: toolSection[d.draft_id] || null,
        instructions: toolInstructions[d.draft_id] || null,
        language: toolLang[d.draft_id] || "English",
        compare_text: tool === "compare_drafts" ? d.draft_content : null,
      });
      setToolResultByDraft((prev) => ({ ...prev, [d.draft_id]: res }));
      setToolEditText((prev) => ({ ...prev, [d.draft_id]: res.suggested_text }));
    } catch (err) {
      setError(err.response?.data?.detail || "Drafting tool failed.");
    } finally {
      setToolLoadingId(null);
    }
  };

  const applyToolResult = (d) => {
    const proposal = toolEditText[d.draft_id] || "";
    if (!proposal.trim()) return;
    if (editingId !== d.draft_id) {
      setEditingId(d.draft_id);
      setEditContent(d.draft_content);
      setLastToolUndo((prev) => ({ ...prev, [d.draft_id]: d.draft_content }));
      const next = `${d.draft_content.trim()}\n\n${proposal.trim()}`;
      setEditContent(next);
      scheduleAutosave(d.draft_id, next, d.current_version || 1);
    } else {
      setLastToolUndo((prev) => ({ ...prev, [d.draft_id]: editContent }));
      const next = `${editContent.trim()}\n\n${proposal.trim()}`;
      pushEditorContent(d.draft_id, next, d.current_version || 1, true);
    }
    setBanner("Applied tool suggestion to working draft. Review carefully before saving a new version.");
  };

  const undoToolApply = (d) => {
    const prevText = lastToolUndo[d.draft_id];
    if (prevText === undefined) return;
    setEditContent(prevText);
    scheduleAutosave(d.draft_id, prevText, d.current_version || 1);
    setLastToolUndo((prev) => {
      const next = { ...prev };
      delete next[d.draft_id];
      return next;
    });
  };

  const handleExportInternalReport = async (draftId) => {
    setError("");
    try {
      const res = await draftReportApi.exportInternalReport(draftId);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `internal_review_report_case_${caseId}_draft_${draftId}.docx`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not export internal review report.");
    }
  };

  const openEditor = async (d) => {
    setExpandedIds((prev) => new Set([...prev, d.draft_id]));
    if (editingId === d.draft_id) {
      setEditingId(null);
      return;
    }
    setEditingId(d.draft_id);
    setEditContent(d.draft_content);
    setUndoStack([]);
    setRedoStack([]);
    setServerRecovery((prev) => {
      const next = { ...prev };
      delete next[d.draft_id];
      return next;
    });

    // One-time check for legacy plaintext localStorage autosave (never write back to localStorage)
    try {
      const raw = localStorage.getItem(autosaveKey(d.draft_id));
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed?.content && parsed.content !== d.draft_content) {
          setLegacyRecovery((prev) => ({ ...prev, [d.draft_id]: parsed }));
        } else {
          localStorage.removeItem(autosaveKey(d.draft_id));
        }
      }
    } catch {
      // ignore storage errors
    }

    // Check encrypted server-side autosave
    try {
      const remote = await draftReportApi.getAutosave(d.draft_id);
      if (remote) {
        autosaveSeqRef.current[d.draft_id] = remote.revision_seq;
        if (remote.draft_content && remote.draft_content !== d.draft_content) {
          setServerRecovery((prev) => ({ ...prev, [d.draft_id]: remote }));
          setAutosaveStatus((prev) => ({
            ...prev,
            [d.draft_id]: {
              state: "saved",
              seq: remote.revision_seq,
              conflict: false,
              label: `Encrypted working copy found (rev #${remote.revision_seq})`,
            },
          }));
        }
      } else {
        autosaveSeqRef.current[d.draft_id] = 0;
      }
    } catch {
      autosaveSeqRef.current[d.draft_id] = 0;
    }
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    setGenerating(true);
    setError("");
    setBanner("");
    try {
      const created = await draftReportApi.generateDraft(caseId, {
        document_type: genForm.document_type,
        brief: !localCourt && ["Written Statement","Counter Affidavit","Affidavit"].includes(genForm.document_type) ? {layout:"structured"} : briefs[caseId + genForm.document_type] || {},
        language: localCourt ? "English" : genForm.language,
        jurisdiction: genForm.jurisdiction || null,
        instructions: genForm.instructions || null,
        drafting_mode: genForm.drafting_mode,
        knowledge_options: {
          ...knowledgeOpts,
          style_id: knowledgeOpts.style_id ? Number(knowledgeOpts.style_id) : null,
        },
      });
      setGenForm({ ...genForm, instructions: "" });
      setBanner("Draft ready for review. Check the grounds, proposed annexures and orders sought.");
      setVersionsByDraft({});
      setCompareByDraft({});
      if (created?.draft_id) {
        setExpandedIds(new Set([created.draft_id]));
      }
      setPage(1);
      onDraftsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not generate draft.");
    } finally {
      setGenerating(false);
    }
  };

  const handleSaveEdit = async (draftId, submitForReview) => {
    setError("");
    setBanner("");
    try {
      await draftReportApi.updateDraft(draftId, {
        draft_content: editContent,
        submit_for_review: submitForReview,
        change_summary: changeSummary.trim() || null,
      });
      purgeLegacyLocal(draftId);
      try {
        await draftReportApi.deleteAutosave(draftId);
        autosaveSeqRef.current[draftId] = 0;
      } catch {
        // ignore cleanup errors
      }
      setAutosaveStatus((prev) => ({
        ...prev,
        [draftId]: { state: "saved", conflict: false, label: "Saved as new version" },
      }));
      setEditingId(null);
      setChangeSummary("");
      setBanner(submitForReview ? "New draft version submitted for lawyer approval." : "New draft version saved.");
      setVersionsByDraft({});
      setCompareByDraft({});
      setQualityByDraft({});
      onDraftsChanged();
    } catch (err) {
      setError(err.response?.status === 401
        ? "Your edits are still here. Sign in with the same account in another tab, then save again."
        : err.response?.data?.detail || "Could not update draft.");
    }
  };

  const handleImprove = async (draftId) => {
    setImprovingId(draftId);
    setError("");
    try {
      const action = improveAction[draftId] || "improve_clarity";
      await draftReportApi.improveDraft(draftId, { action });
      setBanner(`Applied AI improvement (${action.replaceAll("_", " ")}) as a new draft version.`);
      setVersionsByDraft({});
      setCompareByDraft({});
      onDraftsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Improvement failed.");
    } finally {
      setImprovingId(null);
    }
  };

  const handleToggleVersions = async (draftId) => {
    if (versionsByDraft[draftId]) {
      setVersionsByDraft((prev) => {
        const copy = { ...prev };
        delete copy[draftId];
        return copy;
      });
      return;
    }
    try {
      const rows = await draftReportApi.listDraftVersions(draftId);
      setVersionsByDraft((prev) => ({ ...prev, [draftId]: rows }));
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load version history.");
    }
  };

  const handleCompareLatest = async (draftId, versions) => {
    if (!versions || versions.length < 2) return;
    try {
      const diff = await draftReportApi.compareDraftVersions(
        draftId,
        versions[1].version_number,
        versions[0].version_number
      );
      setCompareByDraft((prev) => ({ ...prev, [draftId]: diff }));
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to compare versions.");
    }
  };

  const handleRestore = async (draftId, versionNumber) => {
    setError("");
    try {
      await draftReportApi.restoreDraftVersion(draftId, versionNumber);
      setBanner(`Restored v${versionNumber} as a new draft version for review.`);
      const rows = await draftReportApi.listDraftVersions(draftId);
      setVersionsByDraft((prev) => ({ ...prev, [draftId]: rows }));
      setCompareByDraft({});
      onDraftsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Restore failed.");
    }
  };

  const handleExportDraft = async (draftId, format, version = null) => {
    setError("");
    try {
      const res = await draftReportApi.exportDraft(draftId, format, version);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `nyaya_veda_case_${caseId}_draft_${draftId}${version ? "_v" + version : ""}.${format}`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || "Export requires an approved draft version.");
    }
  };

  const handleReview = async (draftId, decision) => {
    setError("");
    setBanner("");
    try {
      await draftReportApi.reviewDraft(draftId, {
        review_status: decision,
        review_notes: reviewNotes[draftId] || null,
      });
      setBanner(`Draft #${draftId} marked as ${decision.replace("_", " ")}.`);
      setVersionsByDraft({});
      setCompareByDraft({});
      onDraftsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Review failed.");
    }
  };

  return (
    <div className="min-w-0 max-w-full space-y-6 overflow-x-clip">
      <form
        onSubmit={handleGenerate}
        className="min-w-0 space-y-4 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-4 sm:p-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <FileSignature className="h-5 w-5 text-indigo-700" />
            Intelligent Legal Drafting &amp; Document Automation
          </h3>
          <button
            type="button"
            onClick={() => {
              const next = !showIntelPanel;
              setShowIntelPanel(next);
              if (next) loadCaseIntelligence(genForm.document_type);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-indigo-300 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
          >
            <BrainCircuit className="h-3.5 w-3.5" />
            {showIntelPanel ? "Hide Case Intelligence" : "Case Intelligence & Missing Info"}
          </button>
        </div>

        {showIntelPanel && (
          <div className="rounded-xl border border-indigo-200 bg-white p-3.5 text-xs space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-bold text-slate-900">
                Structured Case Dossier — {genForm.document_type}
              </span>
              <div className="flex items-center gap-2">
                {intelData && (
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                    Engine: {intelData.engine_source}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => loadCaseIntelligence(genForm.document_type)}
                  className="text-indigo-700 font-semibold hover:underline"
                >
                  Refresh
                </button>
              </div>
            </div>
            {intelLoading ? (
              <p className="text-slate-500">Analyzing authorized case records…</p>
            ) : intelData ? (
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="space-y-1.5">
                  <div className="font-semibold text-slate-800">
                    Established Facts ({intelData.facts?.established_from_documents?.length || 0}) • Allegations ({intelData.facts?.allegations?.length || 0}) • Disputed ({intelData.facts?.disputed_facts?.length || 0})
                  </div>
                  <p className="text-slate-600">
                    Dates found: {intelData.dates_found?.length ? intelData.dates_found.slice(0, 6).join(", ") : "None detected"}
                  </p>
                  <p className="text-slate-600">
                    Annexures: {intelData.evidence?.length ? intelData.evidence.map((e) => `${e.annexure_id} (${e.document_name})`).join("; ") : "No documents uploaded"}
                  </p>
                  {intelData.fictional_sources_present && (
                    <div className="rounded-lg border border-rose-200 bg-rose-50 p-2 text-rose-900 font-semibold">
                      Fictional training reference(s) detected — replace with verified primary authorities before court filing.
                    </div>
                  )}
                </div>
                <div className="space-y-1.5">
                  <div className="font-semibold text-slate-800">
                    4-Tier Missing Information ({intelData.missing_information?.length || 0})
                  </div>
                  {intelData.missing_information?.length ? (
                    <ul className="space-y-1 max-h-40 overflow-auto pr-1">
                      {intelData.missing_information.map((m, i) => (
                        <li key={i} className="flex items-start gap-1.5">
                          <span className={`shrink-0 rounded border px-1.5 py-0.5 text-[10px] font-bold uppercase ${TIER_BADGES[m.tier] || TIER_BADGES.optional}`}>
                            {m.tier.replace("_", " ")}
                          </span>
                          <span className="text-slate-700">{m.item}</span>
                        </li>
                      ))}
                    </ul>
                  ) : (
                    <p className="text-emerald-700">No missing items flagged by automated checks.</p>
                  )}
                </div>
              </div>
            ) : null}
          </div>
        )}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
          <select
            value={genForm.document_type}
            onChange={(e) => setGenForm({ ...genForm, document_type: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {DRAFT_TYPES.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
          <input
            required
            placeholder="Language (English, Hindi, Telugu)"
            disabled={localCourt} value={localCourt ? "English" : genForm.language}
            onChange={(e) => setGenForm({ ...genForm, language: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <input
            placeholder="Optional Jurisdiction / Court Forum"
            value={genForm.jurisdiction}
            onChange={(e) => setGenForm({ ...genForm, jurisdiction: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          />
          <button
            type="submit"
            disabled={generating}
            className="rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            {generating ? "Drafting..." : "Generate Grounded Draft"}
          </button>
        </div>
        <div className="rounded-xl border border-indigo-100 bg-white p-3.5 text-xs space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="inline-flex items-center gap-1.5 font-semibold text-slate-800">
              <BookOpen className="h-4 w-4 text-indigo-700" />
              PLKI Knowledge &amp; Drafting Controls
            </span>
            <Link
              to={`/knowledge?case=${caseId}&mode=drafting`}
              className="font-semibold text-indigo-700 hover:underline"
            >
              Manage / Approve References →
            </Link>
          </div>
          <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <select
              aria-label="Drafting mode"
              value={genForm.drafting_mode}
              onChange={(e) => setGenForm({ ...genForm, drafting_mode: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              {DRAFTING_MODES.map((m) => (
                <option key={m.id} value={m.id}>{m.label}</option>
              ))}
            </select>
            <select
              aria-label="Drafting style"
              value={knowledgeOpts.style_id}
              onChange={(e) => setKnowledgeOpts({ ...knowledgeOpts, style_id: e.target.value })}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
            >
              <option value="">Standard Professional Style</option>
              {stylesList.map((s) => (
                <option key={s.style_id} value={s.style_id}>
                  {s.name} ({s.scope})
                </option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap gap-3 text-slate-700">
            {[
              ["use_personal_knowledge", "Personal Knowledge"],
              ["use_previous_cases", "Previous Cases"],
              ["use_shared_chamber", "Shared Chamber"],
              ["use_verified_knowledge", "Verified Authorities"],
              ["use_approved_templates", "Approved Templates"],
              ["allow_external_research", "Allow External Research"],
            ].map(([key, label]) => (
              <label key={key} className="inline-flex items-center gap-1.5 cursor-pointer">
                <input
                  type="checkbox"
                  checked={!!knowledgeOpts[key]}
                  onChange={(e) =>
                    setKnowledgeOpts({ ...knowledgeOpts, [key]: e.target.checked })
                  }
                />
                {label}
              </label>
            ))}
          </div>
          {approvedRefs.length > 0 ? (
            <div className="space-y-1 border-t border-slate-100 pt-2">
              <div className="font-semibold text-emerald-800">
                {approvedRefs.length} Approved Reference(s) Selected for Next Draft:
              </div>
              <div className="flex flex-wrap gap-1.5">
                {approvedRefs.map((a) => (
                  <span
                    key={a.approval_id}
                    className="inline-flex items-center gap-1.5 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] text-emerald-900"
                  >
                    {a.title} (v{a.revision})
                    <button
                      type="button"
                      onClick={() => revokeApproval(a.approval_id)}
                      className="text-rose-700 hover:underline font-bold"
                      aria-label={`Remove approved reference ${a.title}`}
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-[11px] text-slate-500 border-t border-slate-100 pt-2">
              No personal PLKI references approved for this case yet. Unapproved references remain excluded from generated drafts.
            </p>
          )}
        </div>
        {usesBrief(genForm.document_type) && <PetitionBrief type={genForm.document_type}
          value={briefs[caseId + genForm.document_type] || {}}
          change={next => setBriefs(old => ({ ...old, [caseId + genForm.document_type]: next }))} />}
        <label className="block text-sm font-medium">{localCourt ? "Counsel notes (excluded from the court copy)" : "Additional drafting instructions"}
          <textarea rows={3} maxLength={6000} placeholder="Describe issues to emphasise. For local petitions, enter arguments and requested orders in the fields above."
            value={genForm.instructions}
            onChange={(e) => setGenForm({ ...genForm, instructions: e.target.value })}
            className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-normal" />
        </label>
        {usesBrief(genForm.document_type) && <button disabled={generating} type="submit"
          className="rounded-lg bg-indigo-700 px-5 py-2 text-sm font-semibold text-white disabled:opacity-50">
          {generating ? "Preparing draft…" : "Prepare draft for review"}</button>}
      </form>

      {/* Phase 3A: Search, Filter, Collapse Controls & Pagination Toolbar */}
      <div className="min-w-0 space-y-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-0 w-full sm:min-w-[200px] sm:flex-1">
            <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              aria-label="Search drafts"
              placeholder="Search drafts by title, type, forum, or text..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-slate-50 py-2 pl-9 pr-3 text-xs"
            />
          </div>
          <select
            aria-label="Filter drafts by type"
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
          >
            <option value="">All Types ({drafts.length})</option>
            {availableTypes.map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
          <select
            aria-label="Filter drafts by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
          >
            {DRAFT_STATUS_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>{o.label}</option>
            ))}
          </select>
          <select
            aria-label="Drafts per page"
            value={pageSize}
            onChange={(e) => setPageSize(Number(e.target.value))}
            className="rounded-lg border border-slate-300 bg-white px-2.5 py-2 text-xs"
          >
            <option value={5}>5 / page</option>
            <option value={10}>10 / page</option>
            <option value={20}>20 / page</option>
          </select>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
          <span>
            {filteredDrafts.length === 0
              ? "No matching drafts found."
              : `Showing ${startIdx + 1}–${Math.min(startIdx + pageSize, filteredDrafts.length)} of ${filteredDrafts.length} draft(s)`}
            {filteredDrafts.length !== drafts.length ? ` (filtered from ${drafts.length})` : ""}
          </span>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={expandAllVisible}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Expand Page
            </button>
            <button
              type="button"
              onClick={collapseAll}
              className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Collapse All
            </button>
          </div>
        </div>
      </div>

      <div className="space-y-3">
        {pagedDrafts.map((d) => {
          const isOpen = expandedIds.has(d.draft_id) || editingId === d.draft_id;
          const isEditing = editingId === d.draft_id;
          const activeText = isEditing ? editContent : d.draft_content;
          const { placeholders, citations } = extractDraftTokens(activeText);
          const autoState = autosaveStatus[d.draft_id];
          if (!previewRefs.current[d.draft_id]) {
            previewRefs.current[d.draft_id] = { current: null };
          }
          return (
            <div key={d.draft_id} className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <button
                  type="button"
                  onClick={() => toggleExpanded(d.draft_id)}
                  aria-expanded={isOpen}
                  className="flex min-w-0 w-full flex-1 items-start gap-2 text-left sm:min-w-[200px]"
                >
                  {isOpen ? (
                    <ChevronDown className="mt-1 h-4 w-4 shrink-0 text-slate-500" />
                  ) : (
                    <ChevronRight className="mt-1 h-4 w-4 shrink-0 text-slate-500" />
                  )}
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <h4 className="text-base font-bold text-slate-900 sm:text-lg">{d.title}</h4>
                      <span className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                        {d.document_type} ({d.language}) • v{d.current_version || 1}
                      </span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[11px] font-semibold uppercase ${
                          d.review_status === "approved"
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-800"
                        }`}
                      >
                        {d.review_status.replaceAll("_", " ")}
                      </span>
                      {placeholders.length > 0 && (
                        <span className="rounded-full bg-amber-50 border border-amber-200 px-2 py-0.5 text-[11px] font-semibold text-amber-900">
                          {placeholders.length} placeholder{placeholders.length === 1 ? "" : "s"}
                        </span>
                      )}
                      {citations.length > 0 && (
                        <span className="rounded-full bg-indigo-50 border border-indigo-200 px-2 py-0.5 text-[11px] font-semibold text-indigo-800">
                          {citations.length} citation{citations.length === 1 ? "" : "s"}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Forum: {d.jurisdiction || "India - General"} • Created by {d.creator_name || "Advocate"}
                      {d.approver_name && ` • Approved by ${d.approver_name}`}
                      {d.validation_status && ` • Validation: ${d.validation_status.replaceAll("_", " ")}`}
                    </p>
                  </div>
                </button>

                <div className="flex flex-wrap gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setExpandedIds((prev) => new Set([...prev, d.draft_id]));
                      setOpenSourcesId(openSourcesId === d.draft_id ? null : d.draft_id);
                    }}
                    className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Sources ({(d.source_references || []).length})
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExpandedIds((prev) => new Set([...prev, d.draft_id]));
                      handleToggleVersions(d.draft_id);
                    }}
                    className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    {versionsByDraft[d.draft_id] ? "Hide Versions" : `Versions (v${d.current_version || 1})`}
                  </button>
                  <button
                    type="button"
                    onClick={() => openEditor(d)}
                    className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    {isEditing ? "Cancel Edit" : "Edit Draft"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExpandedIds((prev) => new Set([...prev, d.draft_id]));
                      toggleQuality(d.draft_id);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 px-2.5 py-1.5 text-xs font-semibold text-emerald-800 hover:bg-emerald-50"
                  >
                    <ShieldCheck className="h-3.5 w-3.5" />
                    {qualityLoadingId === d.draft_id ? "Checking…" : qualityByDraft[d.draft_id] ? `Quality (${qualityByDraft[d.draft_id].structural_readiness_pct}%)` : "Quality Review"}
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setExpandedIds((prev) => new Set([...prev, d.draft_id]));
                      setToolsOpenId(toolsOpenId === d.draft_id ? null : d.draft_id);
                    }}
                    className="inline-flex items-center gap-1 rounded-lg border border-purple-300 px-2.5 py-1.5 text-xs font-semibold text-purple-800 hover:bg-purple-50"
                  >
                    <Sparkles className="h-3.5 w-3.5" />
                    Tools (10)
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExportInternalReport(d.draft_id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                    title="Export separate internal lawyer source & 14-point quality review report"
                  >
                    <FileText className="h-3.5 w-3.5" />
                    Review Report
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExportDraft(d.draft_id, "docx")}
                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-300 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    DOCX
                  </button>
                  <button
                    type="button"
                    onClick={() => handleExportDraft(d.draft_id, "pdf")}
                    className="inline-flex items-center gap-1 rounded-lg border border-indigo-300 px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    PDF
                  </button>
                </div>
              </div>

              {isOpen && (
                <div className="mt-3 border-t border-slate-100 pt-3 space-y-3">
                  {d.clarification_questions && d.clarification_questions.length > 0 && (
                    <div className="rounded-xl border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
                      <div className="font-semibold">Missing Info &amp; Clarification Prompts:</div>
                      <ul className="mt-1 list-disc pl-5">
                        {d.clarification_questions.map((q, idx) => (
                          <li key={idx}>{q}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {!!d.verification_flags?.length && (
                    <ul className="list-disc space-y-1 pl-5 text-xs text-slate-600">
                      {d.verification_flags.map((message, i) => <li key={i}>{message}</li>)}
                    </ul>
                  )}
                  {d.validation_report && d.validation_report.issues?.length > 0 && (
                    <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                      <div className="flex items-center gap-1 font-semibold">
                        <AlertTriangle className="h-3.5 w-3.5" />
                        Draft Validation Findings ({d.validation_report.issues.length}) — {d.validation_report.legal_disclaimer}
                      </div>
                      <ul className="mt-1 list-disc pl-5">
                        {d.validation_report.issues.slice(0, 6).map((iss, i) => (
                          <li key={i}>
                            <span className="font-semibold">[{iss.severity.toUpperCase()} • {iss.code}]</span> {iss.message}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {openSourcesId === d.draft_id && (
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="font-semibold text-slate-800">Grounded Source References</div>
                      {(d.source_references || []).length === 0 ? (
                        <p className="mt-1 text-slate-500">No source references attached.</p>
                      ) : (
                        <div className="mt-2 space-y-1.5">
                          {d.source_references.map((sr, idx) => (
                            <div key={idx} className="rounded bg-white p-2 border border-slate-200">
                              <span className="font-semibold text-indigo-700">
                                [{sr.claim_category} • {sr.source_name} p.{sr.page_no}] ({sr.verification_status})
                              </span>{" "}
                              {sr.claim_text}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={improveAction[d.draft_id] || "improve_clarity"}
                      onChange={(e) => setImproveAction({ ...improveAction, [d.draft_id]: e.target.value })}
                      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                    >
                      {IMPROVE_ACTIONS.filter((a) => a.id !== "expand_with_verified_sources" || !d.draft_content.includes("Between:-")).map((a) => (
                        <option key={a.id} value={a.id}>
                          {a.label}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      onClick={() => handleImprove(d.draft_id)}
                      disabled={improvingId === d.draft_id}
                      className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
                    >
                      {improvingId === d.draft_id ? "Refining..." : "AI Improve (New Version)"}
                    </button>
                  </div>

                  {/* Interactive Citation & Placeholder Quick-Jump Bar */}
                  {(citations.length > 0 || placeholders.length > 0) && (
                    <div className="rounded-xl border border-slate-200 bg-slate-50 p-2.5 text-[11px] space-y-1.5">
                      {citations.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-indigo-900">Citations:</span>
                          {citations.slice(0, 10).map((c) => (
                            <button
                              key={c}
                              type="button"
                              onClick={() => {
                                if (!isEditing) openEditor(d);
                                setActiveHighlight((prev) => ({ ...prev, [d.draft_id]: c }));
                              }}
                              className="rounded-full bg-indigo-100 px-2 py-0.5 font-semibold text-indigo-800 hover:bg-indigo-200"
                            >
                              {c}
                            </button>
                          ))}
                        </div>
                      )}
                      {placeholders.length > 0 && (
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="font-semibold text-amber-900">Unresolved Placeholders:</span>
                          {placeholders.slice(0, 8).map((ph) => (
                            <button
                              key={ph}
                              type="button"
                              onClick={() => {
                                if (!isEditing) openEditor(d);
                                setActiveHighlight((prev) => ({ ...prev, [d.draft_id]: ph }));
                              }}
                              className="rounded-full bg-amber-200/80 px-2 py-0.5 font-semibold text-amber-950 hover:bg-amber-300"
                            >
                              {ph}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  )}

                  {qualityByDraft[d.draft_id] && (
                    <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3 text-xs space-y-2">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-slate-900">
                          14-Point Quality Review — {qualityByDraft[d.draft_id].passed_count}/{qualityByDraft[d.draft_id].total_checks} Passed ({qualityByDraft[d.draft_id].structural_readiness_pct}%)
                        </span>
                        <span className="text-[11px] text-slate-600">Rule-based structural readiness ONLY</span>
                      </div>
                      <p className="text-[11px] text-slate-600">{qualityByDraft[d.draft_id].disclaimer}</p>
                      <div className="grid grid-cols-1 gap-1.5 md:grid-cols-2">
                        {qualityByDraft[d.draft_id].checks.map((c) => (
                          <div key={c.id} className="flex items-start gap-2 rounded-lg border border-slate-200 bg-white p-2">
                            <span className={`shrink-0 rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${c.passed ? "bg-emerald-100 text-emerald-800" : "bg-amber-100 text-amber-900"}`}>
                              {c.passed ? "PASS" : "REVIEW"}
                            </span>
                            <div className="min-w-0">
                              <div className="font-semibold text-slate-800">{c.label}</div>
                              <div className="text-[11px] text-slate-600">{c.message}</div>
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {toolsOpenId === d.draft_id && (
                    <div className="rounded-xl border border-purple-200 bg-purple-50/40 p-3 text-xs space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-bold text-purple-950 inline-flex items-center gap-1.5">
                          <Sparkles className="h-3.5 w-3.5" />
                          Intelligent Drafting Tools (10)
                        </span>
                        <span className="text-[10px] text-slate-600">Local deterministic / retrieval engines — no fabricated citations</span>
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-4">
                        <select
                          aria-label="Select drafting tool"
                          value={toolSelect[d.draft_id] || "strengthen_argument"}
                          onChange={(e) => setToolSelect({ ...toolSelect, [d.draft_id]: e.target.value })}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs sm:col-span-2"
                        >
                          {DRAFTING_TOOLS.map((t) => (
                            <option key={t.id} value={t.id}>{t.label}</option>
                          ))}
                        </select>
                        <select
                          aria-label="Tool language"
                          value={toolLang[d.draft_id] || "English"}
                          onChange={(e) => setToolLang({ ...toolLang, [d.draft_id]: e.target.value })}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        >
                          <option value="English">English</option>
                          <option value="Telugu">Telugu</option>
                          <option value="Hindi">Hindi</option>
                        </select>
                        <button
                          type="button"
                          disabled={toolLoadingId === d.draft_id}
                          onClick={() => handleRunTool(d)}
                          className="rounded-lg bg-purple-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-purple-800 disabled:opacity-50"
                        >
                          {toolLoadingId === d.draft_id ? "Running…" : "Run Tool"}
                        </button>
                      </div>
                      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                        <input
                          placeholder="Target section (for Regenerate Section)"
                          value={toolSection[d.draft_id] || ""}
                          onChange={(e) => setToolSection({ ...toolSection, [d.draft_id]: e.target.value })}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                        <input
                          placeholder="Optional tool instructions"
                          value={toolInstructions[d.draft_id] || ""}
                          onChange={(e) => setToolInstructions({ ...toolInstructions, [d.draft_id]: e.target.value })}
                          className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                        />
                      </div>
                      {toolResultByDraft[d.draft_id] && (
                        <div className="rounded-xl border border-purple-200 bg-white p-3 space-y-2">
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-semibold text-slate-900">
                              {toolResultByDraft[d.draft_id].explanation}
                            </span>
                            <span className="rounded bg-purple-100 px-2 py-0.5 font-mono text-[10px] font-semibold text-purple-900">
                              engine: {toolResultByDraft[d.draft_id].engine_source}
                            </span>
                          </div>
                          {toolResultByDraft[d.draft_id].warnings?.length > 0 && (
                            <p className="text-[11px] text-amber-800">
                              {toolResultByDraft[d.draft_id].warnings.join(" | ")}
                            </p>
                          )}
                          <textarea
                            rows={5}
                            value={toolEditText[d.draft_id] || ""}
                            onChange={(e) => setToolEditText({ ...toolEditText, [d.draft_id]: e.target.value })}
                            className="w-full rounded-lg border border-slate-300 p-2 font-mono text-xs"
                          />
                          <div className="flex flex-wrap gap-2">
                            <button
                              type="button"
                              onClick={() => applyToolResult(d)}
                              className="rounded-lg bg-emerald-700 px-3 py-1 text-xs font-semibold text-white hover:bg-emerald-800"
                            >
                              Accept &amp; Insert
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                setToolResultByDraft((prev) => {
                                  const next = { ...prev };
                                  delete next[d.draft_id];
                                  return next;
                                })
                              }
                              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                            >
                              Reject
                            </button>
                            {lastToolUndo[d.draft_id] !== undefined && (
                              <button
                                type="button"
                                onClick={() => undoToolApply(d)}
                                className="rounded-lg border border-amber-300 px-3 py-1 text-xs font-semibold text-amber-900 hover:bg-amber-50"
                              >
                                Undo Apply
                              </button>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {isEditing ? (
                    <div className="space-y-3">
                      {legacyRecovery[d.draft_id] && (
                        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-300 bg-amber-50 p-2.5 text-xs text-amber-950">
                          <span>Unsaved legacy local copy detected in browser storage. Recover it to encrypted server storage and purge plaintext local copy?</span>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                const content = legacyRecovery[d.draft_id].content;
                                pushEditorContent(d.draft_id, content, d.current_version || 1, true);
                                purgeLegacyLocal(d.draft_id);
                              }}
                              className="rounded bg-amber-700 px-2.5 py-1 font-semibold text-white"
                            >
                              Recover &amp; Purge Local
                            </button>
                            <button
                              type="button"
                              onClick={() => purgeLegacyLocal(d.draft_id)}
                              className="rounded border border-amber-400 px-2.5 py-1 font-semibold"
                            >
                              Purge Local
                            </button>
                          </div>
                        </div>
                      )}
                      {serverRecovery[d.draft_id] && (
                        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50 p-2.5 text-xs text-indigo-950">
                          <span>Encrypted server working copy found (rev #{serverRecovery[d.draft_id].revision_seq}). Restore it?</span>
                          <div className="flex gap-2">
                            <button
                              type="button"
                              onClick={() => {
                                setEditContent(serverRecovery[d.draft_id].draft_content);
                                setServerRecovery((p) => { const n = { ...p }; delete n[d.draft_id]; return n; });
                              }}
                              className="rounded bg-indigo-700 px-2.5 py-1 font-semibold text-white"
                            >
                              Restore Working Copy
                            </button>
                            <button
                              type="button"
                              onClick={async () => {
                                try { await draftReportApi.deleteAutosave(d.draft_id); } catch { /* ignore */ }
                                autosaveSeqRef.current[d.draft_id] = 0;
                                setServerRecovery((p) => { const n = { ...p }; delete n[d.draft_id]; return n; });
                              }}
                              className="rounded border border-indigo-300 px-2.5 py-1 font-semibold"
                            >
                              Discard
                            </button>
                          </div>
                        </div>
                      )}
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <div className="inline-flex rounded-lg border border-slate-300 bg-slate-50 p-0.5 text-xs">
                            {[
                              ["split", "Split View", Columns2],
                              ["edit", "Editor", FileEdit],
                              ["preview", "Preview", Eye],
                            ].map(([modeId, lbl, Icon]) => (
                              <button
                                key={modeId}
                                type="button"
                                onClick={() => setEditorMode(modeId)}
                                className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-semibold ${
                                  editorMode === modeId
                                    ? "bg-white text-indigo-800 shadow-xs"
                                    : "text-slate-600 hover:text-slate-900"
                                }`}
                              >
                                <Icon className="h-3.5 w-3.5" />
                                {lbl}
                              </button>
                            ))}
                          </div>
                          <button
                            type="button"
                            title="Undo"
                            disabled={!undoStack.length}
                            onClick={() => {
                              const prev = undoStack[undoStack.length - 1];
                              setUndoStack((s) => s.slice(0, -1));
                              setRedoStack((r) => [...r, editContent]);
                              setEditContent(prev);
                              scheduleAutosave(d.draft_id, prev, d.current_version || 1);
                            }}
                            className="rounded-lg border border-slate-300 p-1.5 text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                          >
                            <Undo2 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            title="Redo"
                            disabled={!redoStack.length}
                            onClick={() => {
                              const next = redoStack[redoStack.length - 1];
                              setRedoStack((r) => r.slice(0, -1));
                              setUndoStack((s) => [...s, editContent]);
                              setEditContent(next);
                              scheduleAutosave(d.draft_id, next, d.current_version || 1);
                            }}
                            className="rounded-lg border border-slate-300 p-1.5 text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                          >
                            <Redo2 className="h-3.5 w-3.5" />
                          </button>
                          <button
                            type="button"
                            title="Find & Replace"
                            onClick={() => setShowFindBar((v) => !v)}
                            className="rounded-lg border border-slate-300 px-2 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-50 inline-flex items-center gap-1"
                          >
                            <Replace className="h-3 w-3" />
                            Find
                          </button>
                        </div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            role="status"
                            className={`inline-flex items-center gap-1 text-[11px] font-semibold ${
                              autoState?.state === "saving"
                                ? "text-amber-700"
                                : autoState?.state === "error" || autoState?.state === "conflict"
                                  ? "text-rose-700"
                                  : "text-emerald-700"
                            }`}
                          >
                            <Save className="h-3 w-3" />
                            {autoState?.label || "Encrypted autosave ready"}
                          </span>
                          {autoState?.conflict && (
                            <button
                              type="button"
                              onClick={() => scheduleAutosave(d.draft_id, editContent, d.current_version || 1, true)}
                              className="rounded bg-rose-700 px-2 py-0.5 text-[10px] font-semibold text-white"
                            >
                              Overwrite
                            </button>
                          )}
                        </div>
                      </div>
                      {showFindBar && (
                        <div className="flex flex-wrap items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 p-2 text-xs">
                          <input
                            placeholder="Find text…"
                            value={findText}
                            onChange={(e) => setFindText(e.target.value)}
                            className="min-w-[120px] flex-1 rounded border border-slate-300 bg-white px-2 py-1"
                          />
                          <input
                            placeholder="Replace with…"
                            value={replaceText}
                            onChange={(e) => setReplaceText(e.target.value)}
                            className="min-w-[120px] flex-1 rounded border border-slate-300 bg-white px-2 py-1"
                          />
                          <button
                            type="button"
                            onClick={() => {
                              if (!findText) return;
                              pushEditorContent(d.draft_id, editContent.replaceAll(findText, replaceText), d.current_version || 1, true);
                            }}
                            className="rounded bg-slate-800 px-2.5 py-1 font-semibold text-white"
                          >
                            Replace All
                          </button>
                        </div>
                      )}
                      <input
                        placeholder="Change summary (optional)"
                        value={changeSummary}
                        onChange={(e) => setChangeSummary(e.target.value)}
                        className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                      />
                      <div
                        className={`grid gap-3 ${
                          editorMode === "split" ? "grid-cols-1 lg:grid-cols-2" : "grid-cols-1"
                        }`}
                      >
                        {editorMode !== "preview" && (
                          <textarea
                            rows={16}
                            aria-label="Draft editor"
                            value={editContent}
                            onChange={(e) => pushEditorContent(d.draft_id, e.target.value, d.current_version || 1, true)}
                            className="max-h-[420px] min-h-[260px] w-full rounded-xl border border-slate-300 p-3 font-mono text-xs leading-5"
                          />
                        )}
                        {editorMode !== "edit" && (
                          <HighlightedDraftPreview
                            text={editContent}
                            activeTerm={activeHighlight[d.draft_id]}
                            containerRef={previewRefs.current[d.draft_id]}
                          />
                        )}
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(d.draft_id, false)}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50"
                        >
                          Save as New Version
                        </button>
                        <button
                          type="button"
                          onClick={() => handleSaveEdit(d.draft_id, true)}
                          className="rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-800"
                        >
                          Save &amp; Submit for Approval
                        </button>
                        <button
                          type="button"
                          onClick={async () => {
                            purgeLegacyLocal(d.draft_id);
                            try { await draftReportApi.deleteAutosave(d.draft_id); } catch { /* ignore */ }
                            autosaveSeqRef.current[d.draft_id] = 0;
                            setEditingId(null);
                          }}
                          className="rounded-lg px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-100"
                        >
                          Discard Working Edits
                        </button>
                      </div>
                    </div>
                  ) : (
                    <DraftReader text={d.draft_content} />
                  )}

                  {versionsByDraft[d.draft_id] && (
                    <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-3 text-xs">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-slate-800">Version History</span>
                        {versionsByDraft[d.draft_id].length >= 2 && (
                          <button
                            type="button"
                            onClick={() => handleCompareLatest(d.draft_id, versionsByDraft[d.draft_id])}
                            className="rounded bg-indigo-700 px-2.5 py-1 text-xs font-semibold text-white"
                          >
                            Compare Latest Two Versions
                          </button>
                        )}
                      </div>
                      {versionsByDraft[d.draft_id].map((v) => (
                        <div key={v.version_id} className="flex flex-wrap items-center justify-between gap-2 rounded bg-white p-2 border border-slate-200">
                          <span>
                            <strong>v{v.version_number}</strong> • {v.change_summary} ({v.review_status})
                          </span>
                          <div className="flex items-center gap-2">
                            {v.approval_status === "approved" && v.review_status === "approved" && (
                              <div className="flex gap-2">
                                {["pdf", "docx"].map((format) => (
                                  <button key={format} type="button" className="font-semibold text-indigo-700 hover:underline"
                                    aria-label={`Download version ${v.version_number} as ${format}`}
                                    onClick={() => handleExportDraft(d.draft_id, format, v.version_number)}>
                                    {format.toUpperCase()}
                                  </button>
                                ))}
                              </div>
                            )}
                            {v.version_number !== d.current_version && (
                              <button
                                type="button"
                                onClick={() => handleRestore(d.draft_id, v.version_number)}
                                className="rounded border border-slate-300 px-2 py-0.5 text-xs font-semibold hover:bg-slate-100"
                              >
                                Restore
                              </button>
                            )}
                          </div>
                        </div>
                      ))}
                      {compareByDraft[d.draft_id] && (
                        <pre className="mt-2 max-h-48 overflow-auto rounded bg-slate-900 p-2.5 text-[11px] text-emerald-200">
                          {`Diff v${compareByDraft[d.draft_id].from_version} -> v${compareByDraft[d.draft_id].to_version} (+${compareByDraft[d.draft_id].added_lines} / -${compareByDraft[d.draft_id].removed_lines}, similarity=${compareByDraft[d.draft_id].similarity_ratio})\n\n${compareByDraft[d.draft_id].unified_diff}`}
                        </pre>
                      )}
                    </div>
                  )}

                  {canApprove && d.review_status !== "approved" && (
                    <div className="flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3">
                      <input
                        placeholder="Lawyer review notes..."
                        value={reviewNotes[d.draft_id] || ""}
                        onChange={(e) =>
                          setReviewNotes({ ...reviewNotes, [d.draft_id]: e.target.value })
                        }
                        className="min-w-[200px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                      />
                      <button
                        type="button"
                        onClick={() => handleReview(d.draft_id, "approved")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Approve Draft
                      </button>
                      <button
                        type="button"
                        onClick={() => handleReview(d.draft_id, "changes_requested")}
                        className="rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-amber-700"
                      >
                        Request Changes
                      </button>
                    </div>
                  )}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Pagination Footer */}
      {totalPages > 1 && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs">
          <span className="text-slate-600">
            Page <strong>{safePage}</strong> of <strong>{totalPages}</strong>
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-lg border border-slate-300 px-3 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="rounded-lg border border-slate-300 px-3 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

export function CaseReportsTab({
  caseId,
  reports,
  onReportsChanged,
  setError,
  setBanner,
}) {
  const [generating, setGenerating] = useState(false);

  const handleGenerate = async () => {
    setGenerating(true);
    setError("");
    setBanner("");
    try {
      await draftReportApi.generateReport(caseId);
      setBanner("Case Preparation Report compiled.");
      onReportsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not compile report.");
    } finally {
      setGenerating(false);
    }
  };

  const handleApprove = async (reportId) => {
    setError("");
    try {
      await draftReportApi.reviewReport(reportId, {
        report_status: "approved",
        review_notes: "Reviewed and approved by advocate.",
      });
      setBanner(`Report #${reportId} approved.`);
      onReportsChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not approve report.");
    }
  };

  const handleExport = async (reportId, format) => {
    try {
      const res = await draftReportApi.exportReport(reportId, format);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = `nyaya_veda_case_${caseId}_report_${reportId}.${format}`;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch {
      setError(`Failed to export ${format.toUpperCase()} report.`);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
        <div>
          <h3 className="flex items-center gap-2 font-semibold text-slate-900">
            <FileSpreadsheet className="h-5 w-5 text-indigo-700" />
            Case Preparation &amp; Reporting
          </h3>
          <p className="text-xs text-slate-600">
            Compiles Case Understanding, Legal Research, Evidence Matrix, and Gap Insights into
            exportable DOCX/PDF dossiers.
          </p>
        </div>
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          {generating ? "Compiling..." : "Compile Case Report"}
        </button>
      </div>

      {reports.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No reports generated yet. Run the AI analysis pipeline and click{" "}
          <strong>Compile Case Report</strong>.
        </div>
      ) : (
        <div className="space-y-4">
          {reports.map((r) => (
            <div key={r.report_id} className="space-y-3 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2">
                  <h4 className="text-lg font-bold text-slate-900">
                    Case Preparation Report #{r.report_id}
                  </h4>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                      r.report_status === "approved"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-indigo-50 text-indigo-700"
                    }`}
                  >
                    {r.report_status}
                  </span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {r.report_status !== "approved" && (
                    <button
                      onClick={() => handleApprove(r.report_id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Approve Report
                    </button>
                  )}
                  <button
                    onClick={() => handleExport(r.report_id, "pdf")}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Export PDF
                  </button>
                  <button
                    onClick={() => handleExport(r.report_id, "docx")}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <FileDown className="h-3.5 w-3.5" />
                    Export DOCX
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700">
                  <div className="mb-1 font-bold text-slate-900">Case Analysis</div>
                  <pre className="whitespace-pre-wrap font-sans">{r.analysis_summary}</pre>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700">
                  <div className="mb-1 font-bold text-slate-900">Identified Legal Issues</div>
                  <pre className="whitespace-pre-wrap font-sans">{r.issue_summary}</pre>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700">
                  <div className="mb-1 font-bold text-slate-900">Legal & Precedent Research</div>
                  <pre className="whitespace-pre-wrap font-sans">{r.research_summary}</pre>
                </div>
                <div className="rounded-xl bg-slate-50 p-3.5 text-xs text-slate-700">
                  <div className="mb-1 font-bold text-slate-900">Evidence & AI Insights</div>
                  <pre className="whitespace-pre-wrap font-sans">
                    {r.evidence_summary}
                    {"\n\n"}
                    {r.ai_insights}
                  </pre>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
