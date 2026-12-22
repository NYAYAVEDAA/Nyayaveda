import { useEffect, useState } from "react";
import {
  Calendar,
  Star,
  CheckCircle2,
  XCircle,
  Clock,
  MessageSquare,
  FileUp,
  FileDown,
  Sparkles,
  History,
} from "lucide-react";
import { consultationApi } from "../api/consultationApi";
import { useAuth } from "../context/AuthContext";

const STATUS_STYLE = {
  requested: "bg-amber-50 text-amber-800 border border-amber-200",
  accepted: "bg-blue-50 text-blue-800 border border-blue-200",
  scheduled: "bg-indigo-50 text-indigo-800 border border-indigo-200",
  completed: "bg-emerald-50 text-emerald-800 border border-emerald-200",
  rejected: "bg-red-50 text-red-700 border border-red-200",
  cancelled: "bg-slate-100 text-slate-600 border border-slate-200",
};

export default function ConsultationsPage() {
  const { user, isLawyer } = useAuth();
  const [scope, setScope] = useState(isLawyer ? "incoming" : "outgoing");
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [banner, setBanner] = useState("");
  const [responseForms, setResponseForms] = useState({});
  const [feedbackForms, setFeedbackForms] = useState({});
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [msgText, setMsgText] = useState("");
  const [consultDocs, setConsultDocs] = useState([]);
  const [historyRows, setHistoryRows] = useState([]);
  const [aiSummary, setAiSummary] = useState(null);
  const [showAvail, setShowAvail] = useState(false);
  const [availForm, setAvailForm] = useState({
    day_of_week: 1,
    start_time: "09:30",
    end_time: "17:00",
    slot_duration_minutes: 30,
    timezone: "Asia/Kolkata",
  });
  const [blackoutDate, setBlackoutDate] = useState("");

  const openWorkspace = async (consultationId) => {
    if (activeId === consultationId) {
      setActiveId(null);
      return;
    }
    setActiveId(consultationId);
    try {
      const [msgs, docs, hist] = await Promise.all([
        consultationApi.listMessages(consultationId),
        consultationApi.listDocuments(consultationId),
        consultationApi.getHistory(consultationId),
      ]);
      setMessages(msgs);
      setConsultDocs(docs);
      setHistoryRows(hist);
      consultationApi.markMessagesRead(consultationId).catch(() => {});
      const target = items.find((x) => x.consultation_id === consultationId);
      setAiSummary(target?.ai_summary || null);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load consultation collaboration details.");
    }
  };

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!activeId || !msgText.trim()) return;
    try {
      const sent = await consultationApi.sendMessage(activeId, { body: msgText });
      setMessages((prev) => [...prev, sent]);
      setMsgText("");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not send message.");
    }
  };

  const handleDocUpload = async (file) => {
    if (!activeId || !file) return;
    try {
      const doc = await consultationApi.uploadDocument(activeId, file);
      setConsultDocs((prev) => [doc, ...prev]);
      setBanner(`Uploaded encrypted consultation document '${doc.file_name}'.`);
    } catch (err) {
      setError(err.response?.data?.detail || "Document upload failed.");
    }
  };

  const handleAiSummary = async (consultationId) => {
    try {
      const res = await consultationApi.generateAiSummary(consultationId);
      setAiSummary(res);
      setBanner("AI Consultation Assistant generated preliminary intake brief.");
    } catch (err) {
      setError(err.response?.data?.detail || "AI consultation summary failed.");
    }
  };

  const handleSaveAvailability = async (e) => {
    e.preventDefault();
    try {
      await consultationApi.setAvailability({
        ...availForm,
        day_of_week: Number(availForm.day_of_week),
        slot_duration_minutes: Number(availForm.slot_duration_minutes),
      });
      setBanner("Weekly consultation availability schedule updated.");
    } catch (err) {
      setError(err.response?.data?.detail || "Could not save availability.");
    }
  };

  const loadConsultations = async () => {
    setLoading(true);
    setError("");
    try {
      const data = await consultationApi.getMy({ scope });
      setItems(data);
    } catch (err) {
      setError(err.response?.data?.detail || "Failed to load consultations.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadConsultations();
  }, [scope]);

  const handleRespond = async (id, nextStatus) => {
    setError("");
    setBanner("");
    const form = responseForms[id] || {};
    try {
      await consultationApi.respond(id, {
        status: nextStatus,
        consultation_date: form.date ? new Date(form.date).toISOString() : null,
        lawyer_response_note: form.note || null,
      });
      setBanner(`Consultation #${id} updated to ${nextStatus}.`);
      loadConsultations();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not update consultation.");
    }
  };

  const handleCancel = async (id) => {
    setError("");
    setBanner("");
    try {
      await consultationApi.cancel(id);
      setBanner(`Consultation #${id} cancelled.`);
      loadConsultations();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not cancel consultation.");
    }
  };

  const handleFeedback = async (e, id) => {
    e.preventDefault();
    setError("");
    setBanner("");
    const fb = feedbackForms[id] || { rating: 5, feedback: "" };
    try {
      await consultationApi.submitFeedback(id, {
        rating: Number(fb.rating) || 5,
        feedback: fb.feedback,
      });
      setBanner(`Feedback saved for consultation #${id}.`);
      loadConsultations();
    } catch (err) {
      setError(err.response?.data?.detail || "Could not submit feedback.");
    }
  };

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-8 sm:px-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Consultation Management</h1>
          <p className="mt-1 text-sm text-slate-600">
            Track consultation requests, schedules, lawyer responses, and client feedback.
          </p>
        </div>

        {isLawyer && (
          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={() => setShowAvail(!showAvail)}
              className="rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-sm font-semibold text-indigo-700 hover:bg-indigo-100"
            >
              {showAvail ? "Hide Availability" : "Manage Availability & Blackouts"}
            </button>
            <div className="flex gap-2 rounded-xl border border-slate-200 bg-white p-1">
              <button
                onClick={() => setScope("incoming")}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                  scope === "incoming" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Client Requests
              </button>
              <button
                onClick={() => setScope("outgoing")}
                className={`rounded-lg px-3 py-1.5 text-sm font-medium ${
                  scope === "outgoing" ? "bg-indigo-700 text-white" : "text-slate-600 hover:bg-slate-100"
                }`}
              >
                Sent by Me
              </button>
            </div>
          </div>
        )}
      </div>

      {isLawyer && showAvail && (
        <div className="rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm space-y-3">
          <h2 className="font-semibold text-slate-900">Lawyer Consultation Availability Schedule</h2>
          <form onSubmit={handleSaveAvailability} className="grid grid-cols-1 gap-2 sm:grid-cols-6">
            <select
              value={availForm.day_of_week}
              onChange={(e) => setAvailForm({ ...availForm, day_of_week: e.target.value })}
              className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value={0}>Monday</option>
              <option value={1}>Tuesday</option>
              <option value={2}>Wednesday</option>
              <option value={3}>Thursday</option>
              <option value={4}>Friday</option>
              <option value={5}>Saturday</option>
              <option value={6}>Sunday</option>
            </select>
            <input type="time" value={availForm.start_time} onChange={(e) => setAvailForm({ ...availForm, start_time: e.target.value })} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
            <input type="time" value={availForm.end_time} onChange={(e) => setAvailForm({ ...availForm, end_time: e.target.value })} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
            <input type="number" min={15} max={120} value={availForm.slot_duration_minutes} onChange={(e) => setAvailForm({ ...availForm, slot_duration_minutes: e.target.value })} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
            <input value={availForm.timezone} onChange={(e) => setAvailForm({ ...availForm, timezone: e.target.value })} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
            <button type="submit" className="rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white">Save Window</button>
          </form>
          <div className="flex flex-wrap items-center gap-2 border-t pt-3">
            <input type="date" value={blackoutDate} onChange={(e) => setBlackoutDate(e.target.value)} className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs" />
            <button
              type="button"
              onClick={async () => {
                if (!blackoutDate) return;
                await consultationApi.addBlackout({ unavailable_date: blackoutDate, reason: "Unavailable / Court appearance" });
                setBlackoutDate("");
                setBanner("Unavailable blackout date added.");
              }}
              className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
            >
              Block Date
            </button>
          </div>
        </div>
      )}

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

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          Loading consultations...
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-xl border border-slate-200 bg-white p-10 text-center text-sm text-slate-500">
          No consultations found in this view yet.
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((c) => {
            const isRequester = c.public_user_id === user.user_id;
            const isAssignedLawyer = isLawyer && !isRequester;
            const rForm = responseForms[c.consultation_id] || {};
            const fForm = feedbackForms[c.consultation_id] || { rating: 5, feedback: "" };

            return (
              <div
                key={c.consultation_id}
                className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-mono text-xs text-slate-400">#{c.consultation_id}</span>
                      <h3 className="text-lg font-semibold text-slate-900">
                        {isAssignedLawyer
                          ? `Client: ${c.public_user_name}`
                          : `Advocate: ${c.lawyer_name}`}
                      </h3>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                          STATUS_STYLE[c.status] || "bg-slate-100 text-slate-700"
                        }`}
                      >
                        {c.status}
                      </span>
                      {c.detected_domain && (
                        <span className="rounded bg-indigo-50 px-2 py-0.5 text-xs font-medium text-indigo-700">
                          {c.detected_domain}
                        </span>
                      )}
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      Mode: <span className="font-medium uppercase">{c.mode.replace("_", " ")}</span>{" "}
                      • {c.lawyer_specialization} ({c.lawyer_location})
                      {c.consultation_date && (
                        <>
                          {" "}
                          •{" "}
                          <span className="inline-flex items-center gap-1 font-medium text-indigo-700">
                            <Calendar className="h-3.5 w-3.5" />
                            {new Date(c.consultation_date).toLocaleString()}
                          </span>
                        </>
                      )}
                    </p>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => openWorkspace(c.consultation_id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      {activeId === c.consultation_id ? "Close Room" : "Messages, Docs & AI"}
                    </button>
                    {["requested", "accepted", "scheduled"].includes(c.status) && (
                      <button
                        onClick={() => handleCancel(c.consultation_id)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-red-50 hover:text-red-700"
                      >
                        Cancel
                      </button>
                    )}
                  </div>
                </div>

                <p className="mt-3 rounded-xl bg-slate-50 p-3 text-sm text-slate-700">{c.details}</p>

                {activeId === c.consultation_id && (
                  <div className="mt-4 space-y-4 rounded-xl border border-indigo-200 bg-indigo-50/30 p-4">
                    <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
                      <div className="space-y-2 rounded-xl bg-white p-3 border border-slate-200">
                        <div className="text-xs font-semibold text-slate-800">Encrypted 1:1 Consultation Messages</div>
                        <div className="max-h-48 space-y-1.5 overflow-y-auto text-xs">
                          {messages.map((m) => (
                            <div key={m.message_id} className="rounded bg-slate-50 p-2">
                              <strong>{m.sender_name || "Participant"}:</strong> {m.body}{" "}
                              <span className="text-[10px] text-slate-400">
                                ({m.is_read ? "Read" : "Sent"})
                              </span>
                            </div>
                          ))}
                        </div>
                        <form onSubmit={handleSendMessage} className="flex gap-2">
                          <input
                            placeholder="Write confidential message..."
                            value={msgText}
                            onChange={(e) => setMsgText(e.target.value)}
                            className="flex-1 rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                          />
                          <button type="submit" className="rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white">
                            Send
                          </button>
                        </form>
                      </div>

                      <div className="space-y-2 rounded-xl bg-white p-3 border border-slate-200">
                        <div className="flex items-center justify-between text-xs font-semibold text-slate-800">
                          <span>Shared Consultation Documents ({consultDocs.length})</span>
                          <label className="cursor-pointer rounded bg-slate-900 px-2.5 py-1 text-white">
                            <FileUp className="mr-1 inline h-3 w-3" />Upload
                            <input type="file" className="hidden" onChange={(e) => handleDocUpload(e.target.files?.[0])} />
                          </label>
                        </div>
                        {consultDocs.map((d) => (
                          <div key={d.consult_doc_id} className="flex items-center justify-between rounded bg-slate-50 p-2 text-xs">
                            <span>{d.file_name}</span>
                            <button
                              onClick={async () => {
                                const res = await consultationApi.downloadDocument(d.consult_doc_id);
                                const url = window.URL.createObjectURL(new Blob([res.data]));
                                const a = document.createElement("a");
                                a.href = url;
                                a.download = d.file_name;
                                a.click();
                                window.URL.revokeObjectURL(url);
                              }}
                              className="text-indigo-700 font-semibold"
                            >
                              <FileDown className="inline h-3.5 w-3.5" />
                            </button>
                          </div>
                        ))}
                        <div className="border-t pt-2">
                          <button
                            onClick={() => handleAiSummary(c.consultation_id)}
                            className="inline-flex items-center gap-1 rounded bg-indigo-700 px-2.5 py-1 text-xs font-semibold text-white"
                          >
                            <Sparkles className="h-3.5 w-3.5" />
                            Generate AI Intake Summary
                          </button>
                          {aiSummary && (
                            <div className="mt-2 rounded bg-amber-50 p-2 text-xs text-slate-800">
                              <div className="font-semibold text-amber-900">AI Suggestion (Not Final Legal Advice):</div>
                              <p>{aiSummary.problem_summary}</p>
                            </div>
                          )}
                        </div>
                        {historyRows.length > 0 && (
                          <div className="border-t pt-2 text-[11px] text-slate-500">
                            <History className="mr-1 inline h-3 w-3" />Latest: {historyRows[0].action} ({historyRows[0].from_status} → {historyRows[0].to_status})
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )}

                {c.lawyer_response_note && (
                  <p className="mt-2 text-sm text-indigo-800">
                    <span className="font-semibold">Lawyer Note:</span> {c.lawyer_response_note}
                  </p>
                )}

                {isAssignedLawyer && ["requested", "accepted", "scheduled"].includes(c.status) && (
                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
                    <input
                      type="datetime-local"
                      value={rForm.date || ""}
                      onChange={(e) =>
                        setResponseForms({
                          ...responseForms,
                          [c.consultation_id]: { ...rForm, date: e.target.value },
                        })
                      }
                      className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                    />
                    <input
                      placeholder="Response note for client..."
                      value={rForm.note || ""}
                      onChange={(e) =>
                        setResponseForms({
                          ...responseForms,
                          [c.consultation_id]: { ...rForm, note: e.target.value },
                        })
                      }
                      className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                    />
                    {c.status === "requested" && (
                      <button
                        onClick={() => handleRespond(c.consultation_id, "accepted")}
                        className="inline-flex items-center gap-1 rounded-lg bg-blue-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Accept
                      </button>
                    )}
                    <button
                      onClick={() => handleRespond(c.consultation_id, "scheduled")}
                      className="inline-flex items-center gap-1 rounded-lg bg-indigo-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-800"
                    >
                      <Clock className="h-3.5 w-3.5" />
                      Schedule
                    </button>
                    {["accepted", "scheduled"].includes(c.status) && (
                      <button
                        onClick={() => handleRespond(c.consultation_id, "completed")}
                        className="inline-flex items-center gap-1 rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-800"
                      >
                        Mark Completed
                      </button>
                    )}
                    <button
                      onClick={() => handleRespond(c.consultation_id, "rejected")}
                      className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-red-700"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Reject
                    </button>
                  </div>
                )}

                {c.feedback ? (
                  <div className="mt-3 rounded-lg border border-amber-200 bg-amber-50/70 p-3 text-sm text-amber-900">
                    <span className="inline-flex items-center gap-1 font-semibold">
                      <Star className="h-4 w-4 fill-amber-500 text-amber-500" />
                      {c.rating}/5 Client Feedback:
                    </span>{" "}
                    {c.feedback}
                  </div>
                ) : (
                  isRequester &&
                  ["accepted", "scheduled", "completed"].includes(c.status) && (
                    <form
                      onSubmit={(e) => handleFeedback(e, c.consultation_id)}
                      className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3"
                    >
                      <select
                        value={fForm.rating}
                        onChange={(e) =>
                          setFeedbackForms({
                            ...feedbackForms,
                            [c.consultation_id]: { ...fForm, rating: e.target.value },
                          })
                        }
                        className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs"
                      >
                        {[5, 4, 3, 2, 1].map((n) => (
                          <option key={n} value={n}>
                            {n} ★
                          </option>
                        ))}
                      </select>
                      <input
                        required
                        minLength={3}
                        placeholder="Share consultation feedback..."
                        value={fForm.feedback}
                        onChange={(e) =>
                          setFeedbackForms({
                            ...feedbackForms,
                            [c.consultation_id]: { ...fForm, feedback: e.target.value },
                          })
                        }
                        className="min-w-[220px] flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
                      />
                      <button
                        type="submit"
                        className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                      >
                        Submit Feedback
                      </button>
                    </form>
                  )
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
