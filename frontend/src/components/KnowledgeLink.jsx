import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { LibraryBig } from "lucide-react";
import api from "../api/client";
export function KnowledgeLink({ caseId, mode, title }) {
  const [config, set] = useState(null);
  useEffect(() => {
    api
      .get("/knowledge/settings")
      .then((r) => set(r.data))
      .catch(() => {});
  }, []);
  const [preview, setPreview] = useState(null);
  // Only intercept exact actions in the mounted case. Keep private results in
  // memory and never append them to shared payloads or agent run histories.
  useEffect(() => {
    if (!caseId) return;
    let active = true,
      sequence = 0;
    const reset = () => {
      sequence++;
      setPreview(null);
    };
    const routes = {
      ["/agents/cases/" + caseId + "/research"]: "research",
      ["/agents/cases/" + caseId + "/understand"]: "intelligence",
      ["/agents/cases/" + caseId + "/run-pipeline"]: "orchestrator",
      ["/agents/cases/" + caseId + "/gap-analysis"]: "gaps",
      ["/agents/cases/" + caseId + "/evidence-map"]: "evidence",
      ["/orchestrator/cases/" + caseId + "/run"]: "orchestrator",
      ["/drafts/cases/" + caseId + "/generate"]: "drafting",
      ["/rag/cases/" + caseId + "/query"]: "notes",
    };
    const id = api.interceptors.request.use(async (request) => {
      const action = routes[request.url];
      if (!action || request.method !== "post") return request;
      const seq = ++sequence;
      try {
        const flags = config || (await api.get("/knowledge/settings")).data;
        if (!flags.enabled || (action === "drafting" && !flags.drafting))
          return request;
        const d = request.data || {};
        const query = [
          d.query,
          d.focus_instructions,
          d.request_text,
          d.instructions,
          d.document_type,
          d.brief?.challenged_action,
          d.brief?.relief,
          title,
        ]
          .filter(Boolean)
          .join(" ")
          .slice(0, 1200);
        const result = await api.post(
          "/knowledge/search",
          {
            case_id: Number(caseId),
            mode: action,
            query,
            include_cases: false,
          },
          { timeout: 10000 },
        );
        if (active && sequence === seq) setPreview(result.data);
      } catch {
        if (active && sequence === seq) setPreview({ error: true });
      }
      return request;
    });
    window.addEventListener("blur", reset);
    return () => {
      active = false;
      api.interceptors.request.eject(id);
      window.removeEventListener("blur", reset);
    };
  }, [caseId, title, config]);
  if (!config?.enabled || (mode === "drafting" && !config.drafting))
    return null;
  return (
    <>
      <Link
        className="flex items-center gap-4 rounded-xl bg-indigo-950 p-5 text-white shadow-sm hover:bg-indigo-900"
        to={
          caseId ? "/knowledge?case=" + caseId + "&mode=" + mode : "/knowledge"
        }
      >
        <LibraryBig size={26} />
        <span>
          <b>My Legal Knowledge</b>
          <span className="block text-sm text-indigo-100">
            {caseId
              ? "Review private references for this case"
              : "Books, notes, judgments and chamber research"}
          </span>
        </span>
      </Link>
      {preview?.error ? (
        <p>
          Private reference check unavailable. The case workflow remains
          available.
        </p>
      ) : (
        preview && (
          <details className="rounded-xl border border-indigo-200 bg-white p-4">
            <summary className="cursor-pointer font-semibold text-indigo-900">
              Private review · {preview.sources.length} sources · excluded from
              shared output
            </summary>
            <p>{preview.conclusion}</p>
            {preview.warnings.map((s, i) => (
              <p key={i} className="text-amber-800">
                {s}
              </p>
            ))}
            {preview.guide.map((s, i) => (
              <p key={i}>{s}</p>
            ))}
            {preview.sources.map((s) => (
              <div className="mt-3" key={s.label}>
                <b>
                  [{s.label}] {s.title} · {s.category} · {s.origin}{" "}
                  {s.page ? "· p. " + s.page : ""}
                </b>
                <p>{s.passage}</p>
              </div>
            ))}
          </details>
        )
      )}
    </>
  );
}
