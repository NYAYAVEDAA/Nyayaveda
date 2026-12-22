import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BriefcaseBusiness,
  ArrowUpRight,
  BookOpen,
  CalendarDays,
  Clock3,
  LockKeyhole,
  Users,
  FileCheck2,
  Plus,
  Eye,
  EyeOff,
  ChevronRight,
  Landmark,
  Languages,
  UserRoundCheck,
  Search,
  ShieldCheck,
  CalendarCheck,
  UserPlus,
  ClipboardList,
} from "lucide-react";
import { workflowApi } from "../api/workflowApi";
import { useAuth } from "../context/AuthContext";
import api from "../api/client";
import { lockDevice } from "../components/DeviceGuard";
const tools = [
  [BookOpen, "My Legal Knowledge", "/knowledge"],
  [CalendarCheck, "Consultations", "/consultations"],
  [Users, "Firm & team", "/firms"],
  [UserPlus, "Onboarding", "/onboarding"],
  [Languages, "Translation", "/multilingual"],
  [UserRoundCheck, "Verification", "/lawyer/verification"],
  [Search, "Advocate directory", "/lawyers/verified"],
  [Landmark, "AI lawyer matching", "/discover"],
  [ShieldCheck, "Account & security", "/account"],
];
export default function Practice() {
  const { user } = useAuth();
  const [data, set] = useState(null),
    [error, fail] = useState(false),
    [attempt, retry] = useState(0),
    [library, enable] = useState(false);
  const [mask, hide] = useState(
    () => sessionStorage.getItem("nv-mask") === "yes",
  );
  const [filter, choose] = useState("All");
  useEffect(() => {
    let live = true;
    fail(false);
    workflowApi
      .getDashboard()
      .then((d) => {
        if (live) set(d);
      })
      .catch(() => live && fail(true));
    api
      .get("/knowledge/settings")
      .then((r) => live && enable(r.data.enabled))
      .catch(() => {});
    return () => {
      live = false;
    };
  }, [user.user_id, attempt]);
  const counts = [
    [BriefcaseBusiness, "Active matters", "active_cases"],
    [CalendarDays, "Upcoming hearings", "upcoming_hearings_count"],
    [FileCheck2, "Pending approvals", "pending_approvals_count"],
    [Clock3, "Overdue tasks", "overdue_tasks_count"],
  ];
  const rows =
    data?.cases
      .filter(
        (c) =>
          filter === "All" ||
          (filter === "Review"
            ? c.status === "review"
            : ["high", "urgent"].includes(c.priority)),
      )
      .slice(0, 5) || [];
  return (
    <div className="practice">
      <section className="practice-cover">
        <div className="eyeline">
          <span />{" "}
          {new Date().toLocaleDateString("en-IN", {
            weekday: "long",
            day: "numeric",
            month: "long",
            year: "numeric",
          })}
        </div>
        <h1>
          {mask ? "Your workspace" : "Welcome, " + user.name.split(" ")[0]}
        </h1>
        <p>
          Manage your matters, prepare for hearings and review your research.
        </p>
        <div className="cover-actions">
          <Link to="/cases?new=1">
            <Plus size={17} />
            New case
          </Link>
          {library && (
            <Link to="/knowledge">
              <BookOpen size={17} />
              My Legal Knowledge
            </Link>
          )}
        </div>
      </section>
      <div className="privacy-bar">
        <span>
          <ShieldCheck size={16} />{" "}
          {mask
            ? "Matter details hidden on this dashboard"
            : "Personal workspace"}
        </span>
        <button
          aria-pressed={mask}
          onClick={() => {
            sessionStorage.setItem("nv-mask", mask ? "no" : "yes");
            hide(!mask);
          }}
        >
          {mask ? <Eye /> : <EyeOff />}
          {mask ? "Show details" : "Hide details"}
        </button>
        <button onClick={lockDevice}>
          <LockKeyhole />
          Lock device
        </button>
      </div>
      {error ? (
        <div className="practice-box" role="alert">
          Could not load your matters.{" "}
          <button onClick={() => retry(attempt + 1)}>Try again</button>
        </div>
      ) : !data ? (
        <div className="practice-box" role="status">
          Loading your practice…
        </div>
      ) : (
        <>
          <section className="stats" aria-label="Practice summary">
            {counts.map(([Icon, label, key]) => (
              <div key={key}>
                <i>
                  <Icon size={20} />
                </i>
                <div>
                  <strong>{data[key]}</strong>
                  <span>{label}</span>
                </div>
              </div>
            ))}
          </section>
          <div className="practice-layout">
            <section className="practice-box">
              <div className="box-heading">
                <h2>Recent matters</h2>
                <Link to="/cases">
                  All cases <ArrowUpRight size={15} />
                </Link>
              </div>
              <div className="choices">
                {["All", "High priority", "Review"].map((f) => (
                  <button
                    key={f}
                    aria-pressed={filter === f}
                    onClick={() => choose(f)}
                  >
                    {f}
                  </button>
                ))}
              </div>
              {rows.length ? (
                rows.map((c) => (
                  <Link
                    key={c.case_id}
                    className="matter"
                    to={"/cases/" + c.case_id}
                  >
                    <i>
                      <BriefcaseBusiness size={18} />
                    </i>
                    <div>
                      <b>{mask ? "Matter #" + c.case_id : c.title}</b>
                      <span>
                        {mask
                          ? "Details hidden"
                          : [c.category, c.court_name, c.case_number]
                              .filter(Boolean)
                              .join(" · ")}
                      </span>
                    </div>
                    <small>{c.status.replaceAll("_", " ")}</small>
                    <ChevronRight size={16} />
                  </Link>
                ))
              ) : (
                <div className="empty">
                  <ClipboardList />
                  <b>
                    {data.total_cases
                      ? "No matches among recent matters"
                      : "Your first matter starts here"}
                  </b>
                  <Link to={data.total_cases ? "/cases" : "/cases?new=1"}>
                    {data.total_cases ? "Browse all cases" : "Create a case"}
                  </Link>
                </div>
              )}
            </section>
            <section className="practice-box">
              <div className="box-heading">
                <h2>Hearing diary</h2>
                <CalendarDays size={20} />
              </div>
              {data.upcoming_hearings.length ? (
                data.upcoming_hearings.slice(0, 4).map((h) => (
                  <Link
                    className="matter hearing"
                    key={h.hearing_id}
                    to={"/cases/" + h.case_id + "?view=hearings"}
                  >
                    <i>
                      {new Date(h.hearing_date).toLocaleDateString("en-IN", {
                        timeZone: "Asia/Kolkata",
                        day: "numeric",
                        month: "short",
                      })}
                    </i>
                    <div>
                      <b>
                        {mask
                          ? "Matter #" + h.case_id
                          : h.case_title ||
                            data.cases.find((c) => c.case_id === h.case_id)
                              ?.title ||
                            h.court_name}
                      </b>
                      <span>
                        {new Date(h.hearing_date).toLocaleTimeString("en-IN", {
                          timeZone: "Asia/Kolkata",
                          hour: "numeric",
                          minute: "2-digit",
                          timeZoneName: "short",
                        })}{" "}
                        · {h.date_confirmation_status.replaceAll("_", " ")}
                      </span>
                    </div>
                    <ChevronRight size={16} />
                  </Link>
                ))
              ) : (
                <div className="empty">
                  <CalendarDays />
                  <b>No upcoming hearings</b>
                  <span>Schedule a hearing from a case.</span>
                  <Link to="/cases">Choose a case</Link>
                </div>
              )}
            </section>
          </div>
        </>
      )}
      <section className="practice-box">
        <h2>Practice tools</h2>
        <div className="quick-tools">
          {tools.map(([Icon, label, to]) => (
            <Link key={to} to={to}>
              <Icon size={17} />
              {label}
              <ChevronRight size={14} />
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
