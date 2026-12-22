import { useEffect, useRef, useState } from "react";
import { useSearchParams, Link } from "react-router-dom";
import {
  LibraryBig,
  Search,
  ShieldCheck,
  Plus,
  BookOpen,
  ArrowUpRight,
  FileText,
  Scale,
  Gavel,
  FolderOpen,
  StickyNote,
  Users,
  Star,
  Clock,
  CheckCircle2,
  Trash2,
  Upload,
  FileSignature,
} from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import "./knowledge.css";

const root = "/knowledge";
const types = {
  Book: "Law books",
  Act: "Bare Acts",
  Judgment: "Judgments",
  Note: "Legal notes",
  "Previous case": "Previous cases",
  Research: "Research library",
  Template: "Drafting samples",
};
const blank = {
  title: "",
  category: "Note",
  folder: "",
  tags: "",
  court: "",
  statute: "",
  year: "",
  subject: "",
  standing: "Unchecked",
  effective: null,
  related_case: "",
  related_judgment: "",
  source_reference: "",
  annotations: "",
};
const examples = [
  [
    "Partition practice manual",
    "Book",
    "Partition checklist for the fictional Willow estate. Match the property schedule with the survey map and trace every transfer in the title record.",
  ],
  [
    "Willow • conference note",
    "Note",
    "Partition of Willow estate. The client reports two versions of the survey map. Request both certified copies before stating the boundaries.",
  ],
  [
    "Older practice circular",
    "Act",
    "Fictional training material only. Section 82 partition register is required for Willow estate. This circular was repealed.",
  ],
  [
    "Willow • mock ruling",
    "Judgment",
    "Fictional training material only. Section 82 partition register is not required for Willow estate. Compare the two survey maps.",
  ],
  [
    "Cedar • closed matter",
    "Previous case",
    "In the fictional Cedar partition matter counsel obtained a joint survey and filed a corrected schedule. Check whether this approach fits Willow.",
  ],
  [
    "Schedule objection",
    "Template",
    "Partition drafting sample. Identify each disputed survey entry, refer to the supporting exhibit and specify the correction sought.",
  ],
];

function meta(item) {
  return Object.fromEntries(
    Object.keys(blank).map((k) => [k, item[k] ?? blank[k]]),
  );
}

const SUFFICIENCY_LABELS = {
  sufficient: "Sufficient knowledge",
  partially_sufficient: "Partially sufficient",
  insufficient: "Insufficient knowledge",
  potentially_outdated: "Potentially outdated",
  conflicting_references: "Conflicting references",
  additional_facts_required: "More facts required",
  professional_verification_required: "Verification required",
};

export default function KnowledgePage() {
  const { user } = useAuth();
  const [params] = useSearchParams(),
    cid = Number(params.get("case")) || null,
    mode = params.get("mode") || "research";
  const [firms, setFirms] = useState([]);
  const [cfg, setCfg] = useState(null),
    [stats, setStats] = useState(null),
    [items, setItems] = useState([]),
    [err, error] = useState(""),
    [busy, wait] = useState(false),
    [msg, tell] = useState("");
  const [group, choose] = useState(""),
    [filter, filterBy] = useState(""),
    [form, edit] = useState(null),
    [note, write] = useState(""),
    [files, setFiles] = useState([]),
    [dragActive, setDragActive] = useState(false),
    [uploadPct, setUploadPct] = useState(0),
    [detail, inspect] = useState(null);
  const [q, query] = useState(""),
    [answer, show] = useState(null),
    [topic, permit] = useState(""),
    [cases, scope] = useState(true),
    [includePersonal, setIncludePersonal] = useState(true),
    [includeShared, setIncludeShared] = useState(true),
    [includeVerified, setIncludeVerified] = useState(true);
  const [extPreview, setExtPreview] = useState(null);
  const [approvedIds, setApprovedIds] = useState(new Set());
  const [shareDays, setShareDays] = useState("");

  // Secondary Phase 2 views
  const [bookmarks, setBookmarks] = useState([]);
  const [history, setHistory] = useState([]);
  const [verified, setVerified] = useState([]);
  const [styles, setStyles] = useState([]);
  const [styleForm, setStyleForm] = useState({
    name: "",
    petition_type: "General",
    scope: "personal",
    consent_confirmed: false,
    sample_text: "",
  });

  const searchInputRef = useRef(null);
  const archive = group === "Archived";
  const specialView = ["Verified", "Bookmarks", "History", "Styles"].includes(group);

  const loadStats = () =>
    api
      .get(root + "/stats")
      .then((r) => setStats(r.data))
      .catch(() => {});

  const load = async () => {
    const res = await api.get(root, { params: { archived: archive } });
    setItems(res.data);
    loadStats();
  };

  const loadApprovals = () => {
    if (!cid) return;
    api
      .get(`${root}/cases/${cid}/approvals`)
      .then((r) => setApprovedIds(new Set((r.data || []).map((a) => `${a.ref_id}:${a.revision}`))))
      .catch(() => {});
  };

  const loadSpecial = async (target) => {
    if (target === "Bookmarks") {
      setBookmarks((await api.get(root + "/bookmarks")).data);
    } else if (target === "History") {
      setHistory((await api.get(root + "/history")).data);
    } else if (target === "Verified") {
      setVerified((await api.get(root + "/verified")).data);
    } else if (target === "Styles") {
      setStyles((await api.get(root + "/styles")).data);
    }
  };

  async function run(fn) {
    wait(true);
    error("");
    tell("");
    try {
      await fn();
    } catch (e) {
      const d = e.response?.data?.detail;
      error(
        typeof d === "string"
          ? d
          : "Request failed. Check the fields or connection.",
      );
    } finally {
      wait(false);
    }
  }

  useEffect(() => {
    run(async () => {
      const c = (await api.get(root + "/settings")).data;
      setCfg(c);
      if (c.enabled) {
        await load();
        loadApprovals();
      }
      if (c.enabled && c.sharing)
        api
          .get("/firms/my")
          .then((r) => setFirms(r.data))
          .catch(() => setFirms([]));
    });
  }, [archive]);

  useEffect(() => {
    if (specialView && cfg?.enabled) {
      run(() => loadSpecial(group));
    }
  }, [group]);

  useEffect(() => {
    function clear() {
      show(null);
      inspect(null);
      setItems([]);
      run(load);
    }
    window.addEventListener("focus", clear);
    return () => window.removeEventListener("focus", clear);
  }, [archive]);

  function open(item = { ...blank }, text = "") {
    edit(item);
    write(text);
    setFiles([]);
    setUploadPct(0);
    inspect(null);
    window.scrollTo(0, 0);
  }

  async function submit(item, text, attachments = []) {
    const list = attachments.length ? attachments : [null];
    for (let i = 0; i < list.length; i++) {
      const att = list[i];
      const itemMeta = meta(
        list.length > 1 && att
          ? { ...item, title: `${item.title || att.name.replace(/\.[^.]+$/, "")}` }
          : item,
      );
      const fd = new FormData();
      fd.append("metadata", JSON.stringify(itemMeta));
      if (item.id && list.length === 1) {
        fd.append("rid", item.id);
        fd.append("version", item.revision);
      }
      if (att) fd.append("file", att);
      else if (text) fd.append("note", text);
      await api.post(root, fd, {
        onUploadProgress: (ev) => {
          if (ev.total) {
            const single = ev.loaded / ev.total;
            setUploadPct(Math.round(((i + single) / list.length) * 100));
          }
        },
      });
    }
    setUploadPct(100);
  }

  async function mutate(fn, label) {
    await fn();
    inspect(null);
    show(null);
    edit(null);
    await load();
    tell(label);
  }

  function demo() {
    run(async () => {
      for (const [title, category, text] of examples) {
        if (items.some((i) => i.mine && i.title === title)) continue;
        try {
          await submit(
            {
              ...blank,
              title,
              category,
              folder: "Training",
              standing: category === "Act" ? "Repealed" : "Unchecked",
            },
            text,
          );
        } catch (e) {
          if (e.response?.status !== 409) throw e;
        }
      }
      choose("");
      filterBy("");
      query("Willow partition survey");
      await load();
      tell("Fictional training set ready. Select Search sources.");
    });
  }

  function view(i, v) {
    run(async () => {
      const data = (
        await api.get(root + "/" + i.id, {
          params: { version: v || i.revision },
        })
      ).data;
      inspect({ ...i, ...data, current: i.revision });
      edit(null);
      window.scrollTo(0, 0);
    });
  }

  function toggleFav(item, ev) {
    if (ev) ev.stopPropagation();
    const nextFav = !item.is_favorite;
    run(async () => {
      await api.post(`${root}/${item.id}/bookmark?favorite=${nextFav}`);
      setItems((old) => old.map((x) => (x.id === item.id ? { ...x, is_favorite: nextFav } : x)));
      if (detail?.id === item.id) inspect((old) => ({ ...old, is_favorite: nextFav }));
      if (group === "Bookmarks") await loadSpecial("Bookmarks");
      loadStats();
      tell(nextFav ? "Added to favorites." : "Removed from favorites.");
    });
  }

  function approveForCase(refId, revision) {
    if (!cid) return;
    run(async () => {
      await api.post(`${root}/cases/${cid}/approvals`, {
        ref_id: refId,
        revision,
        purpose: "drafting",
      });
      setApprovedIds((old) => new Set([...old, `${refId}:${revision}`]));
      tell(`Approved reference #${refId} (v${revision}) for Case #${cid} drafting.`);
    });
  }

  function previewExternal() {
    if (!q.trim()) return;
    run(async () => {
      const res = await api.post(`${root}/external/preview`, {
        query: q,
        case_id: cid,
      });
      setExtPreview(res.data);
    });
  }

  function search(e) {
    e.preventDefault();
    show(null);
    setExtPreview(null);
    run(async () => {
      permit("");
      show(
        (
          await api.post(root + "/search", {
            query: q,
            include_personal: includePersonal,
            include_cases: cases,
            include_shared: includeShared,
            include_verified: includeVerified,
            case_id: cid,
            mode,
            category: types[group] ? group : "",
            filter,
            topic,
          })
        ).data,
      );
    });
  }

  const listed = items.filter(
    (i) =>
      (group === "Shared" ? !i.mine : !types[group] || i.category === group) &&
      Object.values(i).join(" ").toLowerCase().includes(filter.toLowerCase()),
  );

  const navItems = {
    "": "All references",
    ...types,
    ...(cfg?.sharing || items.some((i) => !i.mine) ? { Shared: "Shared chamber" } : {}),
    Verified: "Verified knowledge",
    Bookmarks: "Bookmarks & Recent",
    History: "Research history",
    Styles: "Drafting styles",
    Archived: "Archived",
  };

  return (
    <div className="plki">
      <header>
        <div>
          <small>NYAYAVEDA &nbsp; / &nbsp; PRIVATE WORKSPACE</small>
          <h1>My Legal Knowledge</h1>
          <p>
            <ShieldCheck size={16} /> Lawyer #{user.user_id} · Local indexing ·{" "}
            {stats?.retrieval_mode === "neural_local_transformer"
              ? "Neural semantic search"
              : stats?.retrieval_mode === "remote_openai_compatible"
                ? "Remote embeddings"
                : "Hybrid lexical/hash mode"}{" "}
            · Sources require review
          </p>
        </div>
        {cfg?.enabled && (
          <div className="actions">
            {cid && <Link to={"/cases/" + cid}>Return to case #{cid}</Link>}
            <button onClick={() => open()}>
              <Plus size={16} /> Add reference
            </button>
          </div>
        )}
      </header>

      {cfg?.enabled && stats && !form && !detail && (
        <section className="plki-stats-grid" aria-label="Knowledge library statistics">
          {[
            ["Total", stats.total_documents],
            ["Notes", stats.personal_notes],
            ["Law Books", stats.law_books],
            ["Bare Acts", stats.bare_acts],
            ["Judgments", stats.judgments],
            ["Prev. Cases", stats.previous_petitions],
            ["Shared", stats.shared_resources],
            ["Review Req.", stats.references_requiring_review],
            ["Verified", stats.verified_authorities],
            ["Favorites", stats.bookmarks],
          ].map(([label, val]) => (
            <div className="plki-stat-card" key={label}>
              <span>{label}</span>
              <strong>{val ?? 0}</strong>
            </div>
          ))}
        </section>
      )}

      {err && <p role="alert">{err}</p>}
      {busy && (
        <p role="status">Working locally or checking approved sources…</p>
      )}
      {msg && <p role="status">{msg}</p>}
      {cfg && !cfg.enabled && <p>Knowledge library disabled on this server.</p>}
      {cfg?.enabled && (
        <fieldset disabled={busy}>
          {form ? (
            <form
              className="sheet"
              onSubmit={(e) => {
                e.preventDefault();
                run(() =>
                  mutate(
                    () => submit(form, note, files),
                    files.length > 1
                      ? `Indexed ${files.length} files successfully`
                      : "Indexed successfully",
                  ),
                );
              }}
            >
              <h2>{form.id ? "Update reference" : "Add reference"}</h2>
              <div className="fields">
                {Object.keys(blank).map((k) => (
                  <label key={k}>
                    {k === "standing"
                      ? "Lawyer assessment"
                      : k.replaceAll("_", " ")}
                    {["category", "standing"].includes(k) ? (
                      <select
                        value={form[k]}
                        onChange={(e) => edit({ ...form, [k]: e.target.value })}
                      >
                        {(k === "category"
                          ? ["Auto", ...Object.keys(types)]
                          : [
                              "Unchecked",
                              "Historical",
                              "Amended",
                              "Repealed",
                              "Reviewed",
                            ]
                        ).map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    ) : (
                      <input
                        required={k === "title"}
                        maxLength={250}
                        type={k === "effective" ? "date" : "text"}
                        value={form[k] || ""}
                        onChange={(e) =>
                          edit({
                            ...form,
                            [k]:
                              e.target.value || (k === "effective" ? null : ""),
                          })
                        }
                      />
                    )}
                  </label>
                ))}
              </div>
              <div
                className={`plki-dropzone ${dragActive ? "active" : ""}`}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragActive(true);
                }}
                onDragLeave={() => setDragActive(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragActive(false);
                  const dropped = Array.from(e.dataTransfer.files || []);
                  if (dropped.length) setFiles(dropped);
                }}
              >
                <Upload size={18} style={{ margin: "0 auto 6px" }} />
                <label>
                  Upload · PDF, DOCX, TXT, JPG, PNG · 10 MB each (drag &amp; drop supported)
                  <input
                    type="file"
                    multiple={!form.id}
                    accept=".txt,.docx,.pdf,.jpg,.jpeg,.png"
                    onChange={(e) => setFiles(Array.from(e.target.files || []))}
                  />
                </label>
                {files.length > 0 && (
                  <p>{files.map((f) => f.name).join(", ")}</p>
                )}
                {uploadPct > 0 && busy && (
                  <div className="plki-progress" aria-label="Upload progress">
                    <div style={{ width: `${uploadPct}%` }} />
                  </div>
                )}
              </div>
              {files.length === 0 && (
                <label>
                  Note or pasted text
                  <textarea
                    value={note}
                    onChange={(e) => write(e.target.value)}
                    placeholder={
                      form.id
                        ? "Leave empty to retain original"
                        : "Write a private note…"
                    }
                  />
                </label>
              )}
              <p>
                {form.id
                  ? "A new revision clears all shares and case approvals. Entering text replaces the file in this revision."
                  : "Only upload material you may retain."}{" "}
                Reviewed is your own assessment (distinct from platform-verified authorities).
              </p>
              <div className="actions">
                <button className="solid">Save and index</button>
                <button type="button" onClick={() => edit(null)}>
                  Cancel
                </button>
              </div>
            </form>
          ) : detail ? (
            <section className="sheet">
              <div className="actions">
                <button onClick={() => inspect(null)}>← Library</button>
                <h2>{detail.title}</h2>
                <button
                  type="button"
                  className={`plki-icon-btn ${detail.is_favorite ? "fav" : ""}`}
                  onClick={() => toggleFav(detail)}
                  aria-label="Toggle favorite"
                >
                  <Star size={18} fill={detail.is_favorite ? "currentColor" : "none"} />
                </button>
              </div>
              <p>
                {detail.filename} · {detail.languages?.join(", ")} ·{" "}
                {detail.standing} · {detail.citations?.join(", ")}
              </p>
              {detail.annotations && <p><b>Notes:</b> {detail.annotations}</p>}
              {detail.blank_pages?.length > 0 && (
                <p>Unreadable or blank pages {detail.blank_pages.join(", ")}</p>
              )}
              {cid && !archive && (
                <div className="actions">
                  <button
                    className="solid"
                    onClick={() => approveForCase(detail.id, detail.revision)}
                  >
                    <CheckCircle2 size={16} />{" "}
                    {approvedIds.has(`${detail.id}:${detail.revision}`)
                      ? `Approved for Case #${cid}`
                      : `Approve for Case #${cid} Drafting`}
                  </button>
                </div>
              )}
              {detail.mine && (
                <div className="actions">
                  <select
                    aria-label="Edition"
                    value={detail.revision}
                    onChange={(e) =>
                      view(
                        { ...detail, revision: detail.current },
                        Number(e.target.value),
                      )
                    }
                  >
                    {Array.from({ length: detail.current }, (_, i) => (
                      <option key={i} value={i + 1}>
                        Version {i + 1}
                      </option>
                    ))}
                  </select>
                  <a
                    href={
                      "/api/v1/knowledge/" +
                      detail.id +
                      "?download=true&version=" +
                      detail.revision
                    }
                  >
                    Download original
                  </a>
                  {detail.revision === detail.current && !archive && (
                    <>
                      <button
                        onClick={() =>
                          open(
                            detail,
                            detail.filename === "note.txt"
                              ? detail.pages[0]
                              : "",
                          )
                        }
                      >
                        Edit
                      </button>
                      <button
                        onClick={() =>
                          run(() =>
                            mutate(
                              () => submit(detail, ""),
                              "Reindexed. Grants cleared.",
                            ),
                          )
                        }
                      >
                        Reindex &amp; clear shares
                      </button>
                    </>
                  )}
                  <button
                    onClick={() =>
                      run(() =>
                        mutate(
                          () =>
                            api.post(
                              root +
                                "/" +
                                detail.id +
                                "/archive?archived=" +
                                !archive,
                            ),
                          "Access updated",
                        ),
                      )
                    }
                  >
                    {archive ? "Restore" : "Archive"}
                  </button>
                  <button
                    onClick={() =>
                      confirm("Delete every version permanently?") &&
                      run(() =>
                        mutate(
                          () => api.delete(root + "/" + detail.id),
                          "Deleted",
                        ),
                      )
                    }
                  >
                    Delete
                  </button>
                </div>
              )}
              {detail.mine &&
                cfg.sharing &&
                !archive &&
                detail.revision === detail.current && (
                  <form
                    className="actions"
                    onSubmit={(e) => {
                      e.preventDefault();
                      const data = new FormData(e.currentTarget);
                      const recipient =
                        e.currentTarget.elements.grant.selectedOptions[0]
                          .textContent;
                      if (
                        !window.confirm(
                          "Share the extracted text and metadata of “" +
                            detail.title +
                            "” (version " +
                            detail.revision +
                            ") with " +
                            recipient +
                            "? The recipient can read and copy this version.",
                        )
                      )
                        return;
                      const expParam = shareDays ? `&expires_in_days=${shareDays}` : "";
                      run(() =>
                        mutate(
                          () =>
                            api.post(
                              root +
                                "/" +
                                detail.id +
                                "/share/" +
                                data.get("grant").split("/")[1] +
                                "?firm=" +
                                data.get("grant").split("/")[0] +
                                "&version=" +
                                detail.revision +
                                expParam,
                            ),
                          "Read access granted",
                        ),
                      );
                    }}
                  >
                    <p className="w-full">
                      Only the current text and metadata will be shared. Editing
                      clears grants and approvals.
                    </p>
                    <select
                      required
                      name="grant"
                      aria-label="Active chamber lawyer"
                    >
                      <option value="">Choose chamber lawyer</option>
                      {firms
                        .filter((f) => f.status === "active")
                        .flatMap((f) =>
                          f.members
                            .filter(
                              (m) =>
                                m.user_id !== user.user_id &&
                                m.status === "active",
                            )
                            .map((m) => (
                              <option
                                key={m.team_id}
                                value={f.firm_id + "/" + m.user_id}
                              >
                                {f.name} · {m.user_name} (#{m.user_id})
                              </option>
                            )),
                        )}
                    </select>
                    <select
                      aria-label="Share expiration"
                      value={shareDays}
                      onChange={(e) => setShareDays(e.target.value)}
                    >
                      <option value="">No expiry</option>
                      <option value="7">Expires in 7 days</option>
                      <option value="30">Expires in 30 days</option>
                      <option value="90">Expires in 90 days</option>
                    </select>
                    <button>Share current text</button>
                    {detail.readers?.map((id) => (
                      <button
                        type="button"
                        key={id}
                        onClick={() =>
                          run(() =>
                            mutate(
                              () =>
                                api.delete(
                                  root + "/" + detail.id + "/share/" + id,
                                ),
                              "Revoked",
                            ),
                          )
                        }
                      >
                        Revoke #{id}
                      </button>
                    ))}
                  </form>
                )}
              {detail.pages.map((t, i) => (
                <article key={i}>
                  <small>
                    {/\.txt$|\.docx$/i.test(detail.filename)
                      ? "Extracted text"
                      : "Page " + (i + 1)}
                  </small>
                  <pre>{t}</pre>
                </article>
              ))}
            </section>
          ) : (
            <div className="desk">
              <aside className="sheet">
                <h2>
                  <LibraryBig size={19} /> Collections
                </h2>
                {Object.entries(navItems).map(([k, label]) => (
                  <button
                    key={k}
                    aria-pressed={group === k}
                    className={group === k ? "selected" : ""}
                    onClick={() => {
                      choose(k);
                      show(null);
                      filterBy("");
                    }}
                  >
                    <span>{label}</span>
                    {types[k] && (
                      <span aria-hidden="true" className="metric">
                        {items.filter((i) => i.category === k).length}
                      </span>
                    )}
                  </button>
                ))}
                {cfg.demo && !archive && !specialView && (
                  <button className="demo" onClick={demo}>
                    Load fictional demo
                  </button>
                )}
              </aside>
              <div className="space-y-4 min-w-0">
                <section className="sheet plki-actions-panel" aria-label="Knowledge quick actions">
                  <div className="plki-quick-actions">
                    <button type="button" onClick={() => open({ ...blank, category: "Note" })}>
                      <StickyNote size={16} />
                      Add Personal Notes
                    </button>
                    <button type="button" onClick={() => open({ ...blank, category: "Book" })}>
                      <BookOpen size={16} />
                      Upload Law Books
                    </button>
                    <button type="button" onClick={() => open({ ...blank, category: "Act" })}>
                      <Scale size={16} />
                      Upload Bare Acts
                    </button>
                    <button type="button" onClick={() => open({ ...blank, category: "Judgment" })}>
                      <Gavel size={16} />
                      Upload Judgments
                    </button>
                    <button type="button" onClick={() => open({ ...blank, category: "Previous case" })}>
                      <FolderOpen size={16} />
                      Upload Previous Petitions
                    </button>
                    <button type="button" onClick={() => open({ ...blank, category: "Research" })}>
                      <FileText size={16} />
                      Research Notes
                    </button>
                    <button
                      type="button"
                      className={group === "Shared" ? "selected" : ""}
                      onClick={() => {
                        choose("Shared");
                        filterBy("");
                        show(null);
                      }}
                    >
                      <Users size={16} />
                      Shared Chamber Library
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (archive || group === "Shared" || specialView) choose("");
                        filterBy("");
                        setTimeout(() => {
                          searchInputRef.current?.focus();
                          searchInputRef.current?.scrollIntoView({ block: "center", behavior: "smooth" });
                        }, 30);
                      }}
                    >
                      <Search size={16} />
                      Search My Knowledge
                    </button>
                  </div>
                </section>

                {group === "Verified" && (
                  <section className="sheet">
                    <h2><CheckCircle2 size={19} /> Verified Legal Knowledge</h2>
                    <p>Platform-verified statutes and judgments (distinct from your personal Reviewed label).</p>
                    {verified.length === 0 && (
                      <p>No platform-verified database entries added yet. Curated Indian legal baseline remains active during AI search.</p>
                    )}
                    {verified.map((v) => (
                      <article key={v.authority_id}>
                        <small>
                          <span className={`plki-badge ${v.status}`}>{v.status}</span> · {v.domain} · {v.jurisdiction}
                        </small>
                        <h3>{v.title} {v.citation ? `[${v.citation}]` : ""}</h3>
                        <p>{v.statute} {v.section}</p>
                        <pre>{v.passage}</pre>
                      </article>
                    ))}
                  </section>
                )}

                {group === "Bookmarks" && (
                  <section className="sheet">
                    <h2><Star size={19} /> Bookmarks &amp; Recently Viewed</h2>
                    {bookmarks.length === 0 && <p>No bookmarks or recently viewed items yet.</p>}
                    {bookmarks.map((b) => (
                      <div className="plki-entry-row" key={b.id}>
                        <button className="entry" onClick={() => view(b)}>
                          <span>
                            <b>{b.title}</b>
                            <p>{b.category} · {b.is_favorite ? "Favorite" : "Viewed"} · {b.last_viewed_at ? new Date(b.last_viewed_at).toLocaleString() : ""}</p>
                          </span>
                          <ArrowUpRight size={16} />
                        </button>
                        <button className={`plki-icon-btn ${b.is_favorite ? "fav" : ""}`} onClick={(e) => toggleFav(b, e)}>
                          <Star size={16} fill={b.is_favorite ? "currentColor" : "none"} />
                        </button>
                      </div>
                    ))}
                  </section>
                )}

                {group === "History" && (
                  <section className="sheet">
                    <h2><Clock size={19} /> Research History</h2>
                    {history.length === 0 && <p>No research queries recorded yet.</p>}
                    {history.map((h) => (
                      <article key={h.history_id}>
                        <div className="actions">
                          <span className={`plki-badge ${h.sufficiency_status}`}>
                            {SUFFICIENCY_LABELS[h.sufficiency_status] || h.sufficiency_status}
                          </span>
                          <small>{h.mode} · {h.sources_count} sources</small>
                          <button
                            type="button"
                            onClick={() =>
                              run(async () => {
                                await api.patch(`${root}/history/${h.history_id}?saved=${!h.saved}`);
                                await loadSpecial("History");
                              })
                            }
                          >
                            {h.saved ? "Saved" : "Save"}
                          </button>
                          <button
                            type="button"
                            aria-label="Delete history item"
                            onClick={() =>
                              run(async () => {
                                await api.delete(`${root}/history/${h.history_id}`);
                                await loadSpecial("History");
                              })
                            }
                          >
                            <Trash2 size={14} /> Delete
                          </button>
                        </div>
                        <h3>{h.query_text}</h3>
                        <p>{h.summary?.conclusion}</p>
                      </article>
                    ))}
                  </section>
                )}

                {group === "Styles" && (
                  <section className="sheet">
                    <h2><FileSignature size={19} /> Personalized Drafting Styles</h2>
                    <p>Extracts structural conventions only (headings, numbering, prayer layout). Old client identities and facts are never copied.</p>
                    <form
                      className="space-y-3"
                      onSubmit={(e) => {
                        e.preventDefault();
                        run(async () => {
                          await api.post(`${root}/styles`, styleForm);
                          setStyleForm({ name: "", petition_type: "General", scope: "personal", consent_confirmed: false, sample_text: "" });
                          await loadSpecial("Styles");
                          tell("Structural drafting style extracted for your review.");
                        });
                      }}
                    >
                      <div className="fields">
                        <input
                          required
                          placeholder="Style name (e.g. High Court Writ Format)"
                          value={styleForm.name}
                          onChange={(e) => setStyleForm({ ...styleForm, name: e.target.value })}
                        />
                        <input
                          placeholder="Petition type"
                          value={styleForm.petition_type}
                          onChange={(e) => setStyleForm({ ...styleForm, petition_type: e.target.value })}
                        />
                      </div>
                      <textarea
                        required
                        placeholder="Paste an approved sample petition structure..."
                        value={styleForm.sample_text}
                        onChange={(e) => setStyleForm({ ...styleForm, sample_text: e.target.value })}
                      />
                      <label className="plki-check-row">
                        <input
                          type="checkbox"
                          required
                          checked={styleForm.consent_confirmed}
                          onChange={(e) => setStyleForm({ ...styleForm, consent_confirmed: e.target.checked })}
                        />
                        I consent to extracting reusable structural formatting only (no client facts retained).
                      </label>
                      <button className="solid">Extract Style Profile</button>
                    </form>
                    {styles.map((s) => (
                      <article key={s.style_id}>
                        <div className="actions">
                          <h3>{s.name}</h3>
                          <span className={`plki-badge ${s.approved ? "verified" : "partially_sufficient"}`}>
                            {s.approved ? "Approved" : "Preview"}
                          </span>
                          <button
                            type="button"
                            onClick={() =>
                              run(async () => {
                                await api.patch(`${root}/styles/${s.style_id}`, { approved: !s.approved });
                                await loadSpecial("Styles");
                              })
                            }
                          >
                            {s.approved ? "Unapprove" : "Approve style"}
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              run(async () => {
                                await api.delete(`${root}/styles/${s.style_id}`);
                                await loadSpecial("Styles");
                              })
                            }
                          >
                            Delete
                          </button>
                        </div>
                        <p>
                          Headings: {s.profile?.heading_style} · Numbering: {s.profile?.numbering_style} · Grounds: {s.profile?.ground_prefix}
                        </p>
                      </article>
                    ))}
                  </section>
                )}

                {!archive && group !== "Shared" && !specialView && (
                  <form className="sheet" onSubmit={search}>
                    <h2>
                      <Search size={19} /> AI Knowledge Search{" "}
                      {cid ? " · " + mode + " #" + cid : ""}
                    </h2>
                    <div className="actions">
                      <input
                        ref={searchInputRef}
                        required
                        minLength="2"
                        aria-label="Research question"
                        value={q}
                        onChange={(e) => {
                          query(e.target.value);
                          show(null);
                          setExtPreview(null);
                        }}
                        placeholder="Ask about a case or legal issue…"
                      />
                      <button className="solid">Search sources</button>
                      <button type="button" onClick={previewExternal}>
                        Preview external query
                      </button>
                    </div>
                    <div className="plki-check-row">
                      <label>
                        <input
                          type="checkbox"
                          checked={includePersonal}
                          onChange={(e) => setIncludePersonal(e.target.checked)}
                        />{" "}
                        Personal Library
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={cases}
                          disabled={!!(group || filter)}
                          onChange={(e) => {
                            show(null);
                            scope(e.target.checked);
                          }}
                        />{" "}
                        {group || filter
                          ? "Metadata filter limits search to library"
                          : "Include authorized case records" + (cid ? " from this case" : "")}
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={includeShared}
                          onChange={(e) => setIncludeShared(e.target.checked)}
                        />{" "}
                        Shared Chamber
                      </label>
                      <label>
                        <input
                          type="checkbox"
                          checked={includeVerified}
                          onChange={(e) => setIncludeVerified(e.target.checked)}
                        />{" "}
                        Verified Authorities
                      </label>
                    </div>
                    <select
                      aria-label="Web permission"
                      value={topic}
                      onChange={(e) => {
                        show(null);
                        permit(e.target.value);
                      }}
                    >
                      <option value="">Private search only</option>
                      {Object.keys(cfg.topics).map((k) => (
                        <option key={k} value={k}>
                          Allow public fallback · {k}
                        </option>
                      ))}
                    </select>
                    {extPreview && (
                      <div className="warn">
                        <b>Sanitized External Query Preview:</b> <code>{extPreview.sanitized_query}</code>
                        <br />
                        Redacted: {extPreview.redactions?.length ? extPreview.redactions.join(", ") : "None detected"} ·{" "}
                        {extPreview.external_enabled ? "External provider enabled" : "External research disabled on server"}
                      </div>
                    )}
                  </form>
                )}

                {answer && !specialView && (
                  <section className="sheet" aria-live="polite">
                    <div className="actions">
                      <h2>Research brief · {answer.sources.length} sources</h2>
                      {answer.sufficiency?.status && (
                        <span className={`plki-badge ${answer.sufficiency.status}`}>
                          {SUFFICIENCY_LABELS[answer.sufficiency.status] || answer.sufficiency.status}
                        </span>
                      )}
                      {answer.retrieval_mode && (
                        <span className="plki-badge mode">{answer.retrieval_mode}</span>
                      )}
                    </div>
                    <p>
                      {answer.question.domain} · {answer.conclusion}{" "}
                      {answer.web}
                    </p>
                    {answer.sufficiency && (
                      <p>
                        <b>Why:</b> {answer.sufficiency.reason} <b>Next step:</b> {answer.sufficiency.next_step}
                      </p>
                    )}
                    {answer.warnings.map((w, i) => (
                      <div className="warn" key={i}>
                        {w}
                      </div>
                    ))}
                    {answer.guide.map((x, i) => (
                      <p key={i}>{x}</p>
                    ))}
                    {answer.sources.map((s, i) => (
                      <article key={s.label}>
                        <small>
                          [{s.label}] {s.origin} · {s.category}{" "}
                          {s.page ? " · p. " + s.page : ""}{" "}
                          {s.para ? " · para " + s.para : ""}{" "}
                          {s.revision ? " · v" + s.revision : ""}
                        </small>
                        <h3>
                          {s.title} {s.model_pick ? "· Model selection" : ""}
                        </h3>
                        <blockquote>{answer.extracts[i]?.text}</blockquote>
                        <p>
                          {[
                            s.verification,
                            s.standing,
                            s.court,
                            s.statute,
                            s.year,
                            s.effective,
                            ...(s.citations || []),
                            ...(s.dates || []),
                            ...(s.case_numbers || []),
                            ...(s.courts || []),
                          ]
                            .filter(Boolean)
                            .join(" · ")}
                        </p>
                        <details>
                          <summary>Source passage</summary>
                          <pre>{s.passage}</pre>
                        </details>
                        <div className="actions">
                          {s.ref && (
                            <button
                              onClick={() =>
                                view({
                                  id: s.ref,
                                  revision: s.revision,
                                  mine: s.origin !== "Shared chamber",
                                  readers:
                                    items.find((x) => x.id === s.ref)?.readers ||
                                    [],
                                })
                              }
                            >
                              Open reference
                            </button>
                          )}
                          {s.ref && cid && (
                            <button
                              className="solid"
                              onClick={() => approveForCase(s.ref, s.revision)}
                            >
                              {approvedIds.has(`${s.ref}:${s.revision}`)
                                ? `Approved for Case #${cid}`
                                : `Approve for Case #${cid}`}
                            </button>
                          )}
                        </div>
                        {s.url && (
                          <div className="actions">
                            <a href={s.url} target="_blank" rel="noopener noreferrer">
                              {s.host} · {s.accessed} ↗
                            </a>
                            <button
                              onClick={() =>
                                open(
                                  {
                                    ...blank,
                                    title: s.title,
                                    category: "Research",
                                  },
                                  [s.verification, s.url, s.accessed, s.passage].join("\n"),
                                )
                              }
                            >
                              Review and save
                            </button>
                          </div>
                        )}
                      </article>
                    ))}
                  </section>
                )}

                {!specialView && (
                  <section className="sheet">
                    <div className="actions">
                      <h2>
                        <BookOpen size={19} />{" "}
                        {archive ? "Archived" : "References"} · {listed.length}
                      </h2>
                      <input
                        aria-label="Filter library"
                        placeholder="Filter title, folder, court, tags…"
                        value={filter}
                        onChange={(e) => {
                          filterBy(e.target.value);
                          show(null);
                        }}
                      />
                    </div>
                    {listed.length === 0 && (
                      <p>No matching references. Add a document or note to begin.</p>
                    )}
                    {listed.map((i) => (
                      <div className="plki-entry-row" key={i.id}>
                        <button className="entry" onClick={() => view(i)}>
                          <span>
                            <b>{i.title}</b>
                            <p>
                              {[
                                i.category,
                                i.folder,
                                i.tags,
                                i.mine
                                  ? i.readers.length
                                    ? "Shared with " + i.readers.length
                                    : "Private"
                                  : "Shared chamber",
                                i.standing,
                              ]
                                .filter(Boolean)
                                .join(" · ")}
                            </p>
                          </span>
                          <small>
                            {i.status} · v{i.revision}
                          </small>
                          <ArrowUpRight size={16} />
                        </button>
                        <button
                          type="button"
                          className={`plki-icon-btn ${i.is_favorite ? "fav" : ""}`}
                          onClick={(e) => toggleFav(i, e)}
                          aria-label={`Favorite ${i.title}`}
                        >
                          <Star size={16} fill={i.is_favorite ? "currentColor" : "none"} />
                        </button>
                      </div>
                    ))}
                  </section>
                )}
              </div>
            </div>
          )}
        </fieldset>
      )}
    </div>
  );
}
