import { useState } from "react";
import { Languages, ArrowRightLeft } from "lucide-react";
import { multilingualApi } from "../api/multilingualOnboardingApi";

const LANGUAGES = [
  "English",
  "Hindi",
  "Telugu",
  "Tamil",
  "Kannada",
  "Malayalam",
  "Bengali",
  "Marathi",
];

export default function MultilingualPage() {
  const [text, setText] = useState("");
  const [targetLanguage, setTargetLanguage] = useState("Hindi");
  const [detected, setDetected] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleDetect = async () => {
    if (!text.trim()) return;
    setError("");
    try {
      const res = await multilingualApi.detect(text);
      setDetected(res.detected_language);
    } catch {
      setError("Language detection failed.");
    }
  };

  const handleTranslate = async (e) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await multilingualApi.translate({
        text,
        target_language: targetLanguage,
      });
      setResult(res);
      setDetected(res.source_language);
    } catch (err) {
      setError(err.response?.data?.detail || "Translation failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-6 px-4 py-8 sm:px-6">
      <div className="rounded-2xl bg-gradient-to-r from-slate-900 to-indigo-900 p-6 text-white shadow-sm">
        <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-200">
          <Languages className="h-4 w-4" />
          Multilingual Legal AI Assistant
        </div>
        <h1 className="mt-1 text-2xl font-bold">Translate Legal Summaries & Notices</h1>
        <p className="mt-1 text-sm text-indigo-100">
          Detect regional scripts and translate legal text across English, Hindi, Telugu, Tamil,
          Kannada, Malayalam, Bengali, and Marathi while preserving statutory terminology.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      <form
        onSubmit={handleTranslate}
        className="space-y-4 rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
      >
        <div className="flex flex-wrap items-center justify-between gap-2">
          <label className="text-sm font-medium text-slate-700">Legal Text / Case Summary</label>
          <div className="flex items-center gap-2">
            {detected && (
              <span className="rounded bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                Detected: {detected}
              </span>
            )}
            <button
              type="button"
              onClick={handleDetect}
              className="rounded-lg border border-slate-300 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              Detect Language
            </button>
          </div>
        </div>

        <textarea
          required
          minLength={2}
          rows={5}
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Paste legal notice, bail summary, or client problem statement..."
          className="w-full rounded-xl border border-slate-300 p-3.5 text-sm focus:border-indigo-600 focus:outline-none"
        />

        <div className="flex flex-wrap items-center gap-3">
          <label className="text-sm font-medium text-slate-700">Target Language:</label>
          <select
            value={targetLanguage}
            onChange={(e) => setTargetLanguage(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            {LANGUAGES.map((lang) => (
              <option key={lang} value={lang}>
                {lang}
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-700 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-800 disabled:opacity-60"
          >
            <ArrowRightLeft className="h-4 w-4" />
            {loading ? "Translating..." : "Translate"}
          </button>
        </div>
      </form>

      {result && (
        <div className="rounded-2xl border border-emerald-200 bg-emerald-50/50 p-6 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-600">
            <span className="font-semibold text-emerald-800">
              {result.source_language} → {result.target_language}
            </span>
            <span className="font-mono">Engine: {result.engine_source}</span>
          </div>
          <p className="mt-3 whitespace-pre-wrap text-sm text-slate-900">{result.translated_text}</p>
        </div>
      )}
    </div>
  );
}
