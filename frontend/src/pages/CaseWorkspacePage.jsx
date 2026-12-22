import {KnowledgeLink} from "../components/KnowledgeLink";
import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  BrainCircuit,
  FileText,
  FileDown,
  Lock,
  Upload,
  Users,
  UserPlus,
  Clock,
  AlertCircle,
  HelpCircle,
  Sparkles,
  BookOpen,
  Layers,
  GitCompare,
  MessageSquareText,
  FileSignature,
  FileSpreadsheet,
  Calendar,
  ListChecks,
  History,
  UserCheck,
} from "lucide-react";
import { agentApi } from "../api/agentApi";
import { caseApi } from "../api/caseApi";
import { documentApi } from "../api/documentApi";
import { draftReportApi } from "../api/draftReportApi";
import { evidenceApi } from "../api/evidenceApi";
import { notesRagApi } from "../api/notesRagApi";
import {
  CaseReportsTab,
  DraftingStudioTab,
  NotesRagTab,
} from "../components/CaseDraftingNotesTabs";
import { OrchestratorTab } from "../components/OrchestratorTab";
import {
  CaseClientAiTab,
  CaseHearingsTab,
  CaseTasksDeadlinesTab,
  CaseTimelineTab,
} from "../components/CaseWorkflowTabs";
import { OcrReviewWorkspace } from "../components/OcrReviewWorkspace";
import {
  EvidenceMappingTab,
  GapSimilarityTab,
  LegalResearchTab,
} from "../components/CaseIntelligenceTabs";
import { useAuth } from "../context/AuthContext";

const DOC_TYPES = ["FIR", "Petition", "Judgment", "Notice", "Contract", "Statement", "Evidence", "Other"];

export default function CaseWorkspacePage() {
  const { caseId } = useParams();
  const { user } = useAuth();
  const [tab, setTab] = useState(()=>new URLSearchParams(location.search).get("view")==="hearings"?"hearings":"documents");
  const [caseData, setCaseData] = useState(null);
  const [docs, setDocs] = useState([]);
  const [runs, setRuns] = useState([]);
  const [evidenceItems, setEvidenceItems] = useState([]);
  const [notes, setNotes] = useState([]);
  const [drafts, setDrafts] = useState([]);
  const [reports, setReports] = useState([]);
  const [selectedRunIdx, setSelectedRunIdx] = useState(0);
  const [runningPipeline, setRunningPipeline] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");

  // Upload state (Module 7)
  const [uploadFile, setUploadFile] = useState(null);
  const [docType, setDocType] = useState("FIR");
  const [manualText, setManualText] = useState("");
  const [uploading, setUploading] = useState(false);

  // Expanded text & ACL drawer state
  const [expandedDocId, setExpandedDocId] = useState(null);
  const [editingDocId, setEditingDocId] = useState(null);
  const [editedText, setEditedText] = useState("");
  const [reviewDocId, setReviewDocId] = useState(null);
  const [ocrLangMode, setOcrLangMode] = useState("auto");
  const [aclDoc, setAclDoc] = useState(null);
  const [aclRows, setAclRows] = useState([]);

  // AI Case Understanding state (Module 8)
  const [focusInstructions, setFocusInstructions] = useState("");
  const [runningAi, setRunningAi] = useState(false);

  // Team assignment state (Module 6)
  const [newMember, setNewMember] = useState({
    email: "",
    role: "junior_counsel",
    access_status: "active",
  });

  const loadWorkspace = async () => {
    setLoading(true);
    setError("");
    try {
      const [c, d, r, ev, n, dr, rep] = await Promise.all([
        caseApi.get(caseId),
        documentApi.listForCase(caseId),
        agentApi.listRuns(caseId),
        evidenceApi.listForCase(caseId),
        notesRagApi.listNotes(caseId),
        draftReportApi.listDrafts(caseId),
        draftReportApi.listReports(caseId),
      ]);
      setCaseData(c);
      setDocs(d);
      setRuns(r);
      setEvidenceItems(ev);
      setNotes(n);
      setDrafts(dr);
      setReports(rep);
      setSelectedRunIdx(0);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not load case workspace.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadWorkspace();
  }, [caseId]);

  const canManageCase =
    caseData &&
    (user.role === "admin" ||
      caseData.owner_id === user.user_id ||
      caseData.members.some(
        (m) => m.user_id === user.user_id && m.role === "lead_counsel" && m.access_status === "active"
      ));

  const handleStatusChange = async (newStatus) => {
    setError("");
    setBanner("");
    try {
      const updated = await caseApi.update(caseId, { status: newStatus });
      setCaseData(updated);
      setBanner(`Case status updated to ${newStatus.replace("_", " ")}.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update case status.");
    }
  };

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;
    setUploading(true);
    setError("");
    setBanner("");
    try {
      const created = await documentApi.upload(caseId, {
        file: uploadFile,
        docType,
        languageOverride: ocrLangMode !== "auto" ? ocrLangMode : null,
        manualText: manualText.trim() || null,
      });
      setUploadFile(null);
      setManualText("");
      setBanner(`Uploaded "${created.file_name}" (${created.ocr_engine}, ${created.language}).`);
      loadWorkspace();
    } catch (err) {
      setError(err.response?.data?.detail || "Document upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDownload = async (doc) => {
    try {
      const res = await documentApi.download(doc.document_id);
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.file_name;
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.response?.data?.detail || "Download denied or failed.");
    }
  };

  const handleSaveText = async (docId) => {
    setError("");
    try {
      await documentApi.updateText(docId, { extracted_text: editedText });
      setEditingDocId(null);
      setBanner("Extracted OCR text updated.");
      loadWorkspace();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update document text.");
    }
  };

  const openAclModal = async (doc) => {
    setAclDoc(doc);
    try {
      const rows = await documentApi.getPermissions(doc.document_id);
      setAclRows(rows);
    } catch {
      setAclRows([]);
    }
  };

  const handleSetAcl = async (targetUserId, overrides) => {
    if (!aclDoc) return;
    try {
      const updated = await documentApi.setPermission(aclDoc.document_id, {
        user_id: targetUserId,
        ...overrides,
      });
      setAclRows(updated);
      setBanner("Document permissions updated.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update permissions.");
    }
  };

  const handleRunCaseUnderstanding = async (e) => {
    e.preventDefault();
    setRunningAi(true);
    setError("");
    setBanner("");
    try {
      const run = await agentApi.runCaseUnderstanding(caseId, focusInstructions);
      setRuns((prev) => [run, ...prev]);
      setSelectedRunIdx(0);
      setTab("intelligence");
      setBanner("CaseUnderstandingAgent completed analysis.");
    } catch (err) {
      setError(err.response?.data?.detail || "AI analysis failed.");
    } finally {
      setRunningAi(false);
    }
  };

  const handleRunPipeline = async () => {
    setRunningPipeline(true);
    setError("");
    setBanner("");
    try {
      const newRuns = await agentApi.runPipeline(caseId, focusInstructions);
      setRuns((prev) => [...newRuns.slice().reverse(), ...prev]);
      setTab("intelligence");
      setBanner("Full Multi-Agent Pipeline (Modules 8 -> 9 -> 10 -> 11) completed!");
    } catch (err) {
      setError(err.response?.data?.detail || "Pipeline execution failed.");
    } finally {
      setRunningPipeline(false);
    }
  };

  const handleAssignMember = async (e) => {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      const updated = await caseApi.assignMember(caseId, newMember);
      setCaseData(updated);
      setNewMember({ email: "", role: "junior_counsel", access_status: "active" });
      setBanner("Case member assigned.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not assign member.");
    }
  };

  const handleUpdateMemberAccess = async (memberId, nextAccess) => {
    setError("");
    try {
      const updated = await caseApi.updateMember(caseId, memberId, { access_status: nextAccess });
      setCaseData(updated);
      setBanner(`Member access updated to ${nextAccess}.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update member.");
    }
  };

  if (loading) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10 text-sm text-slate-500">
        Loading case workspace...
      </div>
    );
  }

  if (!caseData) {
    return (
      <div className="mx-auto max-w-3xl px-4 py-10">
        <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
          {error || "Case not found."}
        </div>
      </div>
    );
  }

  const understandingRuns = runs.filter((r) => r.agent === "case_understanding");
  const activeRun = understandingRuns[selectedRunIdx]?.parsed_output;

  return (
    <div className="mx-auto max-w-7xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/cases"
            className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to All Cases
          </Link>
          <div className="mt-1 flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-bold text-slate-900">{caseData.title}</h1>
            <span className="rounded bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
              {caseData.category}
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            {caseData.client_name && `Client: ${caseData.client_name} • `}
            {caseData.court_name && `${caseData.court_name} • `}
            {caseData.case_number && `No: ${caseData.case_number} • `}
            Owner: {caseData.owner_name}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleRunPipeline}
            disabled={runningPipeline}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {runningPipeline ? "Running AI Pipeline..." : "Run Full AI Pipeline"}
          </button>
          {canManageCase && (
            <select
              aria-label="Case status" value={caseData.status}
              onChange={(e) => handleStatusChange(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium"
            >
              <option value="open">Open</option>
              <option value="draft">Draft</option>
              <option value="intake">Intake</option>
              <option value="active">Active</option>
              <option value="awaiting_hearing">Awaiting Hearing</option>
              <option value="pending_judgment">Pending Judgment</option>
              <option value="in_progress">In Progress</option>
              <option value="review">Review</option>
              <option value="disposed">Disposed</option>
              <option value="closed">Closed</option>
              <option value="archived">Archived</option>
            </select>
          )}
        </div>
      </div>

      <div className="case-sections flex flex-wrap gap-2 rounded-xl border border-slate-200 bg-white p-1.5" role="group" aria-label="Case sections">
        <button
          onClick={() => setTab("documents")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "documents" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <FileText className="h-4 w-4" />
          Documents & OCR ({docs.length})
        </button>
        <button
          onClick={() => setTab("intelligence")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "intelligence" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <BrainCircuit className="h-4 w-4" />
          Understanding
        </button>
        <button
          onClick={() => setTab("research")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "research" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <BookOpen className="h-4 w-4" />
          Legal Research
        </button>
        <button
          onClick={() => setTab("evidence")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "evidence" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Layers className="h-4 w-4" />
          Evidence Matrix
        </button>
        <button
          onClick={() => setTab("gaps")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "gaps" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <GitCompare className="h-4 w-4" />
          Gaps &amp; Similarity
        </button>
        <button
          onClick={() => setTab("notes")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "notes" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <MessageSquareText className="h-4 w-4" />
          Notes &amp; RAG
        </button>
        <button
          onClick={() => setTab("drafting")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "drafting" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <FileSignature className="h-4 w-4" />
          Drafting
        </button>
        <button
          onClick={() => setTab("reports")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "reports" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <FileSpreadsheet className="h-4 w-4" />
          Reports
        </button>
        <button
          onClick={() => setTab("orchestrator")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "orchestrator" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Sparkles className="h-4 w-4" />
          Orchestrator (P5)
        </button>
        <button
          onClick={() => setTab("team")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "team" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Users className="h-4 w-4" />
          Team & ACL ({caseData.members.length})
        </button>
        <button
          onClick={() => setTab("hearings")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "hearings" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <Calendar className="h-4 w-4" />
          Hearings (P8)
        </button>
        <button
          onClick={() => setTab("tasks")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "tasks" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <ListChecks className="h-4 w-4" />
          Tasks & Deadlines
        </button>
        <button
          onClick={() => setTab("timeline")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "timeline" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <History className="h-4 w-4" />
          Timeline
        </button>
        <button
          onClick={() => setTab("crm_ai")}
          className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-2 text-sm font-medium ${
            tab === "crm_ai" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
          }`}
        >
          <UserCheck className="h-4 w-4" />
          Client & AI Advisor
        </button>
      </div>

      {["senior","advocate","junior"].includes(user?.role) && ["intelligence","evidence","gaps","research","drafting","notes","orchestrator"].includes(tab) && <KnowledgeLink key={caseId+tab} mode={tab} caseId={caseId} title={caseData.title} />}
      {banner && (
        <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-2.5 text-sm text-emerald-800">
          {banner}
        </div>
      )}
      {error && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {error}
        </div>
      )}

      {tab === "documents" && (
        <div className="space-y-6">
          <form
            onSubmit={handleUpload}
            className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
          >
            <h2 className="text-lg font-semibold text-slate-900">
              Upload Legal Document &amp; Extract Text
            </h2>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div className="sm:col-span-2">
                <label className="block text-xs font-medium text-slate-600">
                  File (.pdf, .docx, .txt, .md, .png, .jpg)
                </label>
                <input
                  type="file"
                  required
                  accept=".pdf,.docx,.txt,.md,.png,.jpg,.jpeg"
                  onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                  className="mt-1 w-full text-sm text-slate-700 file:mr-3 file:rounded-lg file:border-0 file:bg-indigo-50 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-indigo-700"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-slate-600">Document Type</label>
                <select
                  value={docType}
                  onChange={(e) => setDocType(e.target.value)}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                >
                  {DOC_TYPES.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>
              <div className="sm:col-span-3 flex flex-wrap items-center gap-2 text-xs">
                <label className="font-medium text-slate-600" htmlFor="ocr-lang-select">OCR Language:</label>
                <select
                  id="ocr-lang-select"
                  value={ocrLangMode}
                  onChange={(e) => setOcrLangMode(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                >
                  <option value="auto">Auto Detect</option>
                  <option value="eng">English</option>
                  <option value="tel">Telugu</option>
                  <option value="hin">Hindi</option>
                  <option value="eng+tel">English + Telugu</option>
                  <option value="eng+hin">English + Hindi</option>
                  <option value="tel+hin">Telugu + Hindi</option>
                  <option value="eng+tel+hin">English + Telugu + Hindi</option>
                </select>
              </div>
            </div>

            <textarea
              rows={2}
              placeholder="Optional: paste manual OCR text if uploading a scanned image without Tesseract..."
              value={manualText}
              onChange={(e) => setManualText(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />

            <button
              type="submit"
              disabled={!uploadFile || uploading}
              className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              <Upload className="h-4 w-4" />
              {uploading ? "Extracting & Storing..." : "Upload & Run OCR"}
            </button>
          </form>

          {docs.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
              No permitted documents available in this case yet.
            </div>
          ) : (
            <div className="space-y-3">
              {docs.map((doc) => {
                const isExpanded = expandedDocId === doc.document_id;
                const isEditing = editingDocId === doc.document_id;

                return (
                  <div
                    key={doc.document_id}
                    className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <h3 className="font-semibold text-slate-900">{doc.file_name}</h3>
                          <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                            {doc.type}
                          </span>
                          <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                            {doc.status}
                          </span>
                          <span className="font-mono text-xs text-slate-500">
                            {doc.ocr_engine} • {doc.language} • {doc.page_count}p
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          Uploaded by {doc.owner_name} on{" "}
                          {new Date(doc.uploaded_at).toLocaleString()}
                        </p>
                      </div>

                      <div className="flex flex-wrap gap-2">
                        <button
                          onClick={() => setExpandedDocId(isExpanded ? null : doc.document_id)}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                        >
                          {isExpanded ? "Hide Text" : "View Extracted Text"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setReviewDocId(doc.document_id)}
                          className="rounded-lg border border-indigo-300 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
                        >
                          OCR Review
                        </button>
                        {doc.my_permissions.can_download && (
                          <button
                            onClick={() => handleDownload(doc)}
                            className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                          >
                            <FileDown className="h-3.5 w-3.5" />
                            Download
                          </button>
                        )}
                        {doc.my_permissions.can_share && (
                          <button
                            onClick={() => openAclModal(doc)}
                            className="inline-flex items-center gap-1 rounded-lg border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                          >
                            <Lock className="h-3.5 w-3.5" />
                            Permissions
                          </button>
                        )}
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="mt-4 border-t border-slate-100 pt-3">
                        {isEditing ? (
                          <div className="space-y-2">
                            <textarea
                              rows={6}
                              value={editedText}
                              onChange={(e) => setEditedText(e.target.value)}
                              className="w-full rounded-lg border border-slate-300 p-3 font-mono text-xs"
                            />
                            <div className="flex gap-2">
                              <button
                                onClick={() => handleSaveText(doc.document_id)}
                                className="rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white"
                              >
                                Save OCR Text
                              </button>
                              <button
                                onClick={() => setEditingDocId(null)}
                                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold"
                              >
                                Cancel
                              </button>
                            </div>
                          </div>
                        ) : (
                          <div>
                            <pre className="max-h-72 overflow-y-auto whitespace-pre-wrap rounded-xl bg-slate-50 p-3 font-mono text-xs text-slate-700">
                              {doc.extracted_text || "(No text extracted)"}
                            </pre>
                            {doc.my_permissions.can_edit && (
                              <button
                                onClick={() => {
                                  setEditingDocId(doc.document_id);
                                  setEditedText(doc.extracted_text || "");
                                }}
                                className="mt-2 text-xs font-semibold text-indigo-700 hover:underline"
                              >
                                Edit Extracted Text
                              </button>
                            )}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {tab === "intelligence" && (
        <div className="space-y-6">
          <form
            onSubmit={handleRunCaseUnderstanding}
            className="flex flex-wrap items-center gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5"
          >
            <input
              placeholder="Optional focus instructions (e.g. Focus on bail grounds & FIR dates)..."
              value={focusInstructions}
              onChange={(e) => setFocusInstructions(e.target.value)}
              className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={runningAi}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
            >
              <BrainCircuit className="h-4 w-4" />
              {runningAi ? "Running Agent..." : "Run Case Understanding Agent"}
            </button>
          </form>

          {understandingRuns.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-slate-600">AI Run History:</span>
              {understandingRuns.map((r, idx) => (
                <button
                  key={r.run_id}
                  onClick={() => setSelectedRunIdx(idx)}
                  className={`rounded-lg px-3 py-1 text-xs font-medium ${
                    idx === selectedRunIdx
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-600"
                  }`}
                >
                  Run #{r.run_id} ({new Date(r.created_at).toLocaleTimeString()})
                </button>
              ))}
            </div>
          )}

          {!activeRun ? (
            <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
              Click <strong>Run Case Understanding Agent</strong> to analyze authorized documents
              and generate parties, chronology, key facts, legal issues, and research questions.
            </div>
          ) : (
            <div className="space-y-5">
              <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="text-lg font-bold text-slate-900">Executive Case Summary</h2>
                  <span className="font-mono text-xs text-slate-500">
                    Engine: {activeRun.engine_source} • Analyzed {activeRun.authorized_doc_count}{" "}
                    authorized doc(s)
                  </span>
                </div>
                <p className="mt-2 text-sm text-slate-700">{activeRun.executive_summary}</p>
              </div>

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h3 className="font-semibold text-slate-900">Identified Parties</h3>
                  {activeRun.parties.length === 0 ? (
                    <p className="mt-2 text-sm text-slate-500">No parties extracted.</p>
                  ) : (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {activeRun.parties.map((p, i) => (
                        <div
                          key={`${p.name}-${i}`}
                          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-sm"
                        >
                          <span className="font-semibold text-slate-900">{p.name}</span>{" "}
                          <span className="text-xs text-indigo-700">({p.role})</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                    <AlertCircle className="h-4 w-4 text-amber-600" />
                    Legal Issues Identified
                  </h3>
                  <div className="mt-3 space-y-2">
                    {activeRun.legal_issues.map((item, i) => (
                      <div key={i} className="rounded-xl bg-slate-50 p-3 text-sm">
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-semibold uppercase text-indigo-700">
                            {item.legal_domain}
                          </span>
                          <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold uppercase text-amber-800">
                            {item.priority}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-800">{item.issue}</p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                  <Clock className="h-4 w-4 text-indigo-700" />
                  Chronological Timeline
                </h3>
                {activeRun.timeline.length === 0 ? (
                  <p className="mt-2 text-sm text-slate-500">No dated events detected.</p>
                ) : (
                  <div className="mt-3 space-y-2">
                    {activeRun.timeline.map((ev, i) => (
                      <div
                        key={i}
                        className="flex flex-wrap items-start gap-3 border-l-2 border-indigo-600 pl-3 text-sm"
                      >
                        <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-800">
                          {ev.date}
                        </span>
                        <span className="flex-1 text-slate-700">{ev.event}</span>
                        <span className="text-xs text-slate-400">{ev.source_document}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h3 className="font-semibold text-slate-900">Key Facts Extracted</h3>
                  <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-slate-700">
                    {activeRun.key_facts.map((fact, i) => (
                      <li key={i}>{fact}</li>
                    ))}
                  </ul>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                  <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                    <HelpCircle className="h-4 w-4 text-indigo-700" />
                    Legal Questions for Research
                  </h3>
                  <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-slate-700">
                    {activeRun.legal_questions.map((q, i) => (
                      <li key={i}>{q}</li>
                    ))}
                  </ul>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "research" && (
        <LegalResearchTab
          caseId={caseId}
          runs={runs}
          onRunAdded={(run) => setRuns((prev) => [run, ...prev])}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "evidence" && (
        <EvidenceMappingTab
          caseId={caseId}
          docs={docs}
          runs={runs}
          evidenceItems={evidenceItems}
          onRunAdded={(run) => setRuns((prev) => [run, ...prev])}
          onEvidenceChanged={loadWorkspace}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "gaps" && (
        <GapSimilarityTab
          caseId={caseId}
          runs={runs}
          onRunAdded={(run) => setRuns((prev) => [run, ...prev])}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "notes" && (
        <NotesRagTab
          caseId={caseId}
          caseMembers={caseData.members}
          notes={notes}
          onNotesChanged={loadWorkspace}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "drafting" && (
        <DraftingStudioTab
          caseId={caseId}
          drafts={drafts}
          onDraftsChanged={() => draftReportApi.listDrafts(caseId).then(setDrafts).catch(() => setError("Saved. Reload this case to refresh the draft list."))}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "reports" && (
        <CaseReportsTab
          caseId={caseId}
          reports={reports}
          onReportsChanged={loadWorkspace}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "orchestrator" && (
        <OrchestratorTab
          caseId={caseId}
          canApprove={
            user.role === "senior" ||
            user.role === "advocate" ||
            user.role === "admin" ||
            canManageCase
          }
          onWorkspaceReload={loadWorkspace}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "hearings" && (
        <CaseHearingsTab
          caseId={caseId}
          caseMembers={caseData.members}
          courtNameDefault={caseData.court_name}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "tasks" && (
        <CaseTasksDeadlinesTab
          caseId={caseId}
          caseMembers={caseData.members}
          canManageCase={canManageCase}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "timeline" && <CaseTimelineTab caseId={caseId} setError={setError} />}

      {tab === "crm_ai" && (
        <CaseClientAiTab
          caseId={caseId}
          canManageCase={canManageCase}
          setError={setError}
          setBanner={setBanner}
        />
      )}

      {tab === "team" && (
        <div className="space-y-6">
          {canManageCase && (
            <form
              onSubmit={handleAssignMember}
              className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
            >
              <UserPlus className="h-5 w-5 text-indigo-700" />
              <input
                type="email"
                required
                placeholder="Registered lawyer email..."
                value={newMember.email}
                onChange={(e) => setNewMember({ ...newMember, email: e.target.value })}
                className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <select
                value={newMember.role}
                onChange={(e) => setNewMember({ ...newMember, role: e.target.value })}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="junior_counsel">Junior Counsel</option>
                <option value="co_counsel">Co-Counsel</option>
                <option value="paralegal">Paralegal</option>
                <option value="lead_counsel">Lead Counsel</option>
              </select>
              <select
                value={newMember.access_status}
                onChange={(e) => setNewMember({ ...newMember, access_status: e.target.value })}
                className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="active">Active Access</option>
                <option value="restricted">Restricted (Needs Doc Grant)</option>
              </select>
              <button
                type="submit"
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Assign to Case
              </button>
            </form>
          )}

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
                <tr>
                  <th className="px-4 py-3">Member</th>
                  <th className="px-4 py-3">Case Role</th>
                  <th className="px-4 py-3">Access Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {caseData.members.map((m) => (
                  <tr key={m.case_member_id}>
                    <td className="px-4 py-3">
                      <div className="font-medium text-slate-900">{m.user_name}</div>
                      <div className="text-xs text-slate-500">
                        {m.user_email} ({m.user_role})
                      </div>
                    </td>
                    <td className="px-4 py-3 font-medium text-indigo-700">
                      {m.role.replace("_", " ")}
                    </td>
                    <td className="px-4 py-3">
                      {canManageCase && m.user_id !== caseData.owner_id ? (
                        <select
                          value={m.access_status}
                          onChange={(e) =>
                            handleUpdateMemberAccess(m.case_member_id, e.target.value)
                          }
                          className="rounded border border-slate-300 bg-white px-2 py-1 text-xs"
                        >
                          <option value="active">active</option>
                          <option value="restricted">restricted</option>
                          <option value="revoked">revoked</option>
                        </select>
                      ) : (
                        <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-700">
                          {m.access_status}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {aclDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4">
          <div className="w-full max-w-lg rounded-2xl bg-white p-6 shadow-xl">
            <h2 className="text-lg font-bold text-slate-900">
              Document ACL: {aclDoc.file_name}
            </h2>
            <p className="mt-1 text-xs text-slate-600">
              Override view/download/edit permissions per case member.
            </p>
            <div className="mt-4 space-y-2">
              {caseData.members
                .filter((m) => m.user_id !== caseData.owner_id && m.user_id !== aclDoc.owner_id)
                .map((m) => {
                  const row = aclRows.find((r) => r.user_id === m.user_id) || {
                    can_view: m.access_status === "active",
                    can_download: m.access_status === "active",
                    can_edit: false,
                    can_share: false,
                  };
                  return (
                    <div
                      key={m.user_id}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3 text-sm"
                    >
                      <div>
                        <div className="font-medium">{m.user_name}</div>
                        <div className="text-xs text-slate-500">{m.user_email}</div>
                      </div>
                      <div className="flex gap-1.5 text-xs">
                        {["can_view", "can_download", "can_edit"].map((perm) => (
                          <button
                            key={perm}
                            onClick={() =>
                              handleSetAcl(m.user_id, { ...row, [perm]: !row[perm] })
                            }
                            className={`rounded px-2 py-1 font-medium ${
                              row[perm]
                                ? "bg-emerald-100 text-emerald-800"
                                : "bg-red-100 text-red-700"
                            }`}
                          >
                            {perm.replace("can_", "")}: {row[perm] ? "Yes" : "No"}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
            </div>
            <div className="mt-5 flex justify-end">
              <button
                onClick={() => setAclDoc(null)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white"
              >
                Done
              </button>
            </div>
          </div>
        </div>
      )}
      {reviewDocId !== null && (
        <OcrReviewWorkspace
          documentId={reviewDocId}
          onClose={() => setReviewDocId(null)}
          onUpdated={() => loadWorkspace()}
        />
      )}
    </div>
  );
}
