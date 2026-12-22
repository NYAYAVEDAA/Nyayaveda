import { useState } from "react";
import {
  BookOpen,
  Scale,
  ShieldAlert,
  GitCompare,
  Layers,
  CheckCircle2,
  Plus,
} from "lucide-react";
import { agentApi } from "../api/agentApi";
import { evidenceApi } from "../api/evidenceApi";

export function LegalResearchTab({ caseId, runs, onRunAdded, setError, setBanner }) {
  const [focus, setFocus] = useState("");
  const [running, setRunning] = useState(false);

  const researchRuns = runs.filter((r) => r.agent === "legal_research");
  const latest = researchRuns[0]?.parsed_output;

  const handleRun = async (e) => {
    e.preventDefault();
    setRunning(true);
    setError("");
    setBanner("");
    try {
      const run = await agentApi.runLegalResearch(caseId, focus);
      onRunAdded(run);
      setBanner("LegalResearchAgent completed statutory & precedent research.");
    } catch (err) {
      setError(err.response?.data?.detail || "Legal research run failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <form
        onSubmit={handleRun}
        className="flex flex-wrap items-center gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5"
      >
        <input
          placeholder="Optional statutory focus (e.g. BNSS Sec 482 anticipatory bail & quashing)..."
          value={focus}
          onChange={(e) => setFocus(e.target.value)}
          className="min-w-[260px] flex-1 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
        />
        <button
          type="submit"
          disabled={running}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          <BookOpen className="h-4 w-4" />
          {running ? "Researching..." : "Run Legal & Precedent Research"}
        </button>
      </form>

      {!latest ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Run the Legal Research Agent to identify applicable Acts, sections, and landmark
          precedents.
        </div>
      ) : (
        <div className="space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-lg font-bold text-slate-900">Research Summary</h3>
              <span className="font-mono text-xs text-slate-500">
                Engine: {latest.engine_source} • {latest.authorized_doc_count} authorized doc(s)
              </span>
            </div>
            <p className="mt-2 text-sm text-slate-700">{latest.research_summary}</p>
            <p className="mt-2 rounded-lg bg-amber-50 px-3 py-1.5 text-xs text-amber-800">
              {latest.verification_disclaimer}
            </p>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="flex items-center gap-2 font-semibold text-slate-900">
              <Scale className="h-4 w-4 text-indigo-700" />
              Applicable Statutes & Sections
            </h3>
            <div className="mt-3 space-y-2.5">
              {(latest.applicable_laws || []).map((law, idx) => (
                <div key={idx} className="rounded-xl bg-slate-50 p-3.5 text-sm">
                  <div className="font-semibold text-slate-900">{law.statute}</div>
                  <div className="text-xs font-semibold text-indigo-700">{law.section}</div>
                  <p className="mt-1 text-slate-600">{law.relevance}</p>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
            <h3 className="font-semibold text-slate-900">Relevant Judgments & Precedents</h3>
            <div className="mt-3 space-y-3">
              {(latest.precedents || []).map((p, idx) => (
                <div key={idx} className="rounded-xl border border-slate-200 p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-bold text-slate-900">{p.case_title}</span>
                    <span className="rounded bg-indigo-50 px-2 py-0.5 font-mono text-xs font-semibold text-indigo-800">
                      {p.citation} • {p.court}
                    </span>
                  </div>
                  <p className="mt-1.5 text-slate-700">{p.legal_principle}</p>
                  <p className="mt-1 text-xs text-emerald-800">
                    <span className="font-semibold">Applicability:</span> {p.applicability}
                  </p>
                </div>
              ))}
            </div>
          </div>

          {(latest.recommended_arguments || []).length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
              <h3 className="font-semibold text-slate-900">Recommended Legal Arguments</h3>
              <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
                {latest.recommended_arguments.map((arg, i) => (
                  <li key={i}>{arg}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export function EvidenceMappingTab({
  caseId,
  docs,
  runs,
  evidenceItems,
  onRunAdded,
  onEvidenceChanged,
  setError,
  setBanner,
}) {
  const [running, setRunning] = useState(false);
  const [form, setForm] = useState({
    document_id: "",
    title: "",
    evidence_type: "Documentary",
    description: "",
    linked_fact: "",
    linked_issue: "",
    strength: "strong",
  });

  const mappingRuns = runs.filter((r) => r.agent === "evidence_mapping");
  const latest = mappingRuns[0]?.parsed_output;

  const handleRun = async () => {
    setRunning(true);
    setError("");
    setBanner("");
    try {
      const run = await agentApi.runEvidenceMapping(caseId);
      onRunAdded(run);
      setBanner("EvidenceMapperAgent generated structured Evidence Matrix.");
    } catch (err) {
      setError(err.response?.data?.detail || "Evidence mapping failed.");
    } finally {
      setRunning(false);
    }
  };

  const handleAddEvidence = async (e) => {
    e.preventDefault();
    setError("");
    setBanner("");
    try {
      await evidenceApi.create(caseId, {
        ...form,
        document_id: form.document_id ? Number(form.document_id) : null,
        linked_fact: form.linked_fact || null,
        linked_issue: form.linked_issue || null,
      });
      setForm({
        document_id: "",
        title: "",
        evidence_type: "Documentary",
        description: "",
        linked_fact: "",
        linked_issue: "",
        strength: "strong",
      });
      setBanner("Evidence item added to Evidence Register.");
      onEvidenceChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not add evidence item.");
    }
  };

  const handleVerifyEvidence = async (evId, status) => {
    try {
      await evidenceApi.update(evId, { status });
      setBanner(`Evidence #${evId} marked as ${status}.`);
      onEvidenceChanged();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update evidence.");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
        <div>
          <h3 className="font-semibold text-slate-900">AI Evidence Matrix</h3>
          <p className="text-xs text-slate-600">
            Maps authorized case documents to facts, legal issues, and BSA admissibility checks.
          </p>
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          <Layers className="h-4 w-4" />
          {running ? "Mapping Evidence..." : "Generate Evidence Matrix"}
        </button>
      </div>

      {latest && (
        <div className="overflow-x-auto rounded-2xl border border-slate-200 bg-white shadow-sm">
          <div className="border-b border-slate-100 px-5 py-3 text-sm font-medium text-slate-700">
            {latest.mapping_summary}
          </div>
          <table className="min-w-full divide-y divide-slate-200 text-sm">
            <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-4 py-3">Evidence</th>
                <th className="px-4 py-3">Linked Fact</th>
                <th className="px-4 py-3">Linked Issue</th>
                <th className="px-4 py-3">Strength</th>
                <th className="px-4 py-3">Admissibility</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(latest.evidence_matrix || []).map((row, idx) => (
                <tr key={idx}>
                  <td className="px-4 py-3">
                    <div className="font-semibold text-slate-900">{row.title}</div>
                    <div className="text-xs text-indigo-700">{row.evidence_type}</div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">{row.linked_fact}</td>
                  <td className="px-4 py-3 text-xs text-slate-700">{row.linked_issue}</td>
                  <td className="px-4 py-3">
                    <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold uppercase text-emerald-800">
                      {row.strength}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-600">{row.admissibility_notes}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <form
        onSubmit={handleAddEvidence}
        className="space-y-3 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm"
      >
        <div className="flex items-center gap-2 font-semibold text-slate-900">
          <Plus className="h-4 w-4 text-indigo-700" />
          Add Verified Evidence Item to Register
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            required
            minLength={2}
            placeholder="Evidence Title (e.g. Bank NEFT Receipt)"
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={form.document_id}
            onChange={(e) => setForm({ ...form, document_id: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">Link to Document (Optional)</option>
            {docs.map((d) => (
              <option key={d.document_id} value={d.document_id}>
                {d.file_name} ({d.type})
              </option>
            ))}
          </select>
          <select
            value={form.strength}
            onChange={(e) => setForm({ ...form, strength: e.target.value })}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="strong">Strength: Strong</option>
            <option value="moderate">Strength: Moderate</option>
            <option value="corroborative">Strength: Corroborative</option>
            <option value="weak">Strength: Weak</option>
          </select>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <input
            required
            minLength={5}
            placeholder="Description..."
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Linked Fact..."
            value={form.linked_fact}
            onChange={(e) => setForm({ ...form, linked_fact: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            placeholder="Linked Legal Issue..."
            value={form.linked_issue}
            onChange={(e) => setForm({ ...form, linked_issue: e.target.value })}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Save Evidence Item
        </button>
      </form>

      {evidenceItems.length > 0 && (
        <div className="space-y-2">
          {evidenceItems.map((ev) => (
            <div
              key={ev.evidence_id}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-semibold text-slate-900">{ev.title}</span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700">
                    {ev.strength}
                  </span>
                  <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-semibold text-indigo-700">
                    {ev.status}
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600">{ev.description}</p>
              </div>
              {ev.status !== "verified" && (
                <button
                  onClick={() => handleVerifyEvidence(ev.evidence_id, "verified")}
                  className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  Verify Evidence
                </button>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function GapSimilarityTab({ caseId, runs, onRunAdded, setError, setBanner }) {
  const [running, setRunning] = useState(false);

  const gapRuns = runs.filter((r) => r.agent === "gap_contradiction");
  const latest = gapRuns[0]?.parsed_output;

  const handleRun = async () => {
    setRunning(true);
    setError("");
    setBanner("");
    try {
      const run = await agentApi.runGapAnalysis(caseId);
      onRunAdded(run);
      setBanner("GapContradictionAgent completed similarity, gap & contradiction analysis.");
    } catch (err) {
      setError(err.response?.data?.detail || "Gap & contradiction analysis failed.");
    } finally {
      setRunning(false);
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-indigo-200 bg-indigo-50/50 p-5">
        <div>
          <h3 className="font-semibold text-slate-900">
            Similarity, Gap &amp; Contradiction Analysis
          </h3>
          <p className="text-xs text-slate-600">
            Compares authorized case records against accessible prior cases and detects missing
            proofs or conflicting claims.
          </p>
        </div>
        <button
          onClick={handleRun}
          disabled={running}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
        >
          <GitCompare className="h-4 w-4" />
          {running ? "Analyzing..." : "Run Gap & Similarity Analysis"}
        </button>
      </div>

      {!latest ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Run Gap & Similarity Analysis to spot missing evidence, cross-document contradictions, and
          similar prior cases.
        </div>
      ) : (
        <div className="space-y-5">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <p className="text-sm font-medium text-slate-800">{latest.analysis_summary}</p>
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="flex items-center gap-1.5 font-semibold text-slate-900">
                <ShieldAlert className="h-4 w-4 text-red-600" />
                Detected Contradictions ({(latest.contradictions || []).length})
              </h3>
              {(latest.contradictions || []).length === 0 ? (
                <p className="mt-2 text-sm text-slate-500">
                  No cross-document contradictions flagged across authorized records.
                </p>
              ) : (
                <div className="mt-3 space-y-3">
                  {latest.contradictions.map((c, i) => (
                    <div key={i} className="rounded-xl border border-red-200 bg-red-50/50 p-3.5 text-sm">
                      <div className="flex items-center justify-between">
                        <span className="font-bold text-red-900">{c.topic}</span>
                        <span className="rounded bg-red-100 px-2 py-0.5 text-xs font-semibold uppercase text-red-800">
                          {c.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-700">
                        <strong>{c.source_a}:</strong> {c.statement_a}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-700">
                        <strong>{c.source_b}:</strong> {c.statement_b}
                      </p>
                      <p className="mt-1 text-xs font-medium text-red-800">{c.verification_note}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <h3 className="font-semibold text-slate-900">
                Information Gaps ({(latest.information_gaps || []).length})
              </h3>
              {(latest.information_gaps || []).length === 0 ? (
                <p className="mt-2 text-sm text-emerald-700">
                  All baseline statutory records for this category appear present.
                </p>
              ) : (
                <div className="mt-3 space-y-2.5">
                  {latest.information_gaps.map((g, i) => (
                    <div key={i} className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5 text-sm">
                      <div className="flex items-center justify-between">
                        <span className="font-semibold text-slate-900">{g.missing_item}</span>
                        <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold uppercase text-amber-800">
                          {g.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-600">{g.recommended_action}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <h3 className="font-semibold text-slate-900">Similar Case Comparison</h3>
            <div className="mt-3 space-y-3">
              {(latest.similar_cases || []).map((s, i) => (
                <div key={i} className="rounded-xl border border-slate-200 p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-mono text-xs text-slate-500">{s.case_reference}</span>
                      <h4 className="font-bold text-slate-900">{s.title}</h4>
                    </div>
                    <span className="rounded-full bg-indigo-700 px-3 py-0.5 text-xs font-bold text-white">
                      {s.similarity_score}% Similar
                    </span>
                  </div>
                  <p className="mt-1.5 text-xs text-emerald-800">
                    <strong>Similarities:</strong> {(s.similarities || []).join("; ")}
                  </p>
                  <p className="mt-1 text-xs text-slate-600">
                    <strong>Differences:</strong> {(s.differences || []).join("; ")}
                  </p>
                  <p className="mt-1 text-xs font-medium text-indigo-800">{s.strategic_takeaway}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
