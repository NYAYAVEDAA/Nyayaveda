import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import {
  Scale,
  ShieldCheck,
  LogOut,
  UserCheck,
  Users,
  Sparkles,
  CalendarCheck,
  Building2,
  Briefcase,
  Languages,
  Bell,
  Menu,
  X,
  ChevronDown,
  LayoutDashboard,
} from "lucide-react";
import { workflowApi } from "../api/workflowApi";
import { useAuth } from "../context/AuthContext";

const PUBLIC_NAV_LINKS = [
  { label: "Home", href: "/#home" },
  { label: "For Individuals", href: "/#individuals" },
  { label: "For Lawyers", href: "/#lawyers" },
  { label: "AI Capabilities", href: "/#capabilities" },
  { label: "How It Works", href: "/#how-it-works" },
  { label: "About Us", href: "/#about" },
];

export default function Navbar() {
  const { user, logout, isLawyer, isAdmin } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [notifsOpen, setNotifsOpen] = useState(false);
  const [moreOpen, setMoreOpen] = useState(false);
  const [notifs, setNotifs] = useState([]);
  const [mobileOpen, setMobileOpen] = useState(false);
  const moreRef = useRef(null);

  const isHomeRoute = location.pathname === "/";
  const showMarketingLinks = !user || isHomeRoute;

  useEffect(() => {
    if (!user) return;
    workflowApi.listNotifications(true).then(setNotifs).catch(() => {});
  }, [user?.user_id]);

  useEffect(() => {
    setMobileOpen(false);
    setNotifsOpen(false);
    setMoreOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    const handleOutside = (e) => {
      if (moreRef.current && !moreRef.current.contains(e.target)) {
        setMoreOpen(false);
      }
    };
    document.addEventListener("mousedown", handleOutside);
    return () => document.removeEventListener("mousedown", handleOutside);
  }, []);

  useEffect(()=>{
    function close(e){if(e.key==="Escape"){setMobileOpen(false);setMoreOpen(false);setNotifsOpen(false)}}
    window.addEventListener("keydown",close)
    return ()=>window.removeEventListener("keydown",close)
  },[])
  const handleLogout = async () => {
    try {
      await logout();
      navigate("/login");
    } catch {
      window.alert("Sign-out was not confirmed. Check your connection and try again.");
    }
  };

  const handleAnchorNav = (e, href) => {
    const [, hash] = href.split("#");
    setMobileOpen(false);
    if (isHomeRoute && hash) {
      e.preventDefault();
      const el = document.getElementById(hash);
      if (el) el.scrollIntoView({ behavior: "smooth" });
    }
  };

  const navItemClass = (path) => {
    const active = location.pathname === path || (path !== "/" && location.pathname.startsWith(`${path}/`));
    return `inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition ${
      active
        ? "bg-[#101B35]/8 font-semibold text-[#101B35] ring-1 ring-[#101B35]/10"
        : "text-[#687386] hover:bg-slate-100 hover:text-[#101B35]"
    }`;
  };

  const moreMenuActive = ["/lawyers/verified", "/multilingual", "/onboarding", "/lawyer/verification", "/admin"].some(
    (p) => location.pathname.startsWith(p)
  );

  return (
    <header className="nv-top sticky top-0 z-40 border-b border-slate-200/90 bg-white/95 shadow-2xs backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6">
        {/* Left: Crisp Non-Wrapping Brand + Navigation */}
        <div className="flex min-w-0 items-center gap-5 lg:gap-7">
          <Link to="/" className="flex shrink-0 items-center gap-2.5 whitespace-nowrap text-[#101B35]">
            <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-[#101B35] ring-1 ring-[#C6A15B]/75">
              <Scale className="h-4 w-4 text-[#C6A15B]" />
            </span>
            <span className="font-legal-serif text-base font-bold tracking-tight sm:text-[17px]">
              NYAYAVEDA
            </span>
          </Link>

          <nav aria-label="Primary navigation" className="hidden items-center gap-1 xl:flex">
            {showMarketingLinks ? (
              <>
                {PUBLIC_NAV_LINKS.map((item) => (
                  <a
                    key={item.label}
                    href={item.href}
                    onClick={(e) => handleAnchorNav(e, item.href)}
                    className="shrink-0 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium text-[#687386] transition hover:bg-slate-100 hover:text-[#101B35]"
                  >
                    {item.label}
                  </a>
                ))}
                {user && (
                  <Link
                    to={isLawyer || isAdmin ? "/cases" : "/dashboard"}
                    className="ml-1 shrink-0 whitespace-nowrap rounded-lg bg-[#101B35] px-3 py-1.5 text-xs font-semibold text-[#E7CD95] transition hover:bg-[#243F73]"
                  >
                    Open Workspace
                  </Link>
                )}
              </>
            ) : isLawyer || isAdmin ? (
              <>
                <Link to="/dashboard" className={navItemClass("/dashboard")}>
                  <LayoutDashboard className="h-3.5 w-3.5 shrink-0" />
                  <span>Dashboard</span>
                </Link>
                <Link to="/cases" className={navItemClass("/cases")}>
                  <Briefcase className="h-3.5 w-3.5 shrink-0" />
                  <span>Cases</span>
                </Link>
                <Link to="/consultations" className={navItemClass("/consultations")}>
                  <CalendarCheck className="h-3.5 w-3.5 shrink-0" />
                  <span>Consultations</span>
                </Link>
                <Link to="/firms" className={navItemClass("/firms")}>
                  <Building2 className="h-3.5 w-3.5 shrink-0" />
                  <span>Firm &amp; Team</span>
                </Link>
                <Link to="/discover" className={navItemClass("/discover")}>
                  <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#C6A15B]" />
                  <span>AI Match</span>
                </Link>

                {/* Grouped Secondary Practice Tools Dropdown */}
                <div className="relative" ref={moreRef}>
                  <button
                    type="button"
                    aria-expanded={moreOpen}
                    onClick={() => setMoreOpen((v) => !v)}
                    className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-lg px-2.5 py-1.5 text-[13px] font-medium transition ${
                      moreMenuActive || moreOpen
                        ? "bg-[#101B35]/8 font-semibold text-[#101B35] ring-1 ring-[#101B35]/10"
                        : "text-[#687386] hover:bg-slate-100 hover:text-[#101B35]"
                    }`}
                  >
                    <span>Practice Tools</span>
                    <ChevronDown
                      className={`h-3.5 w-3.5 transition-transform ${moreOpen ? "rotate-180" : ""}`}
                    />
                  </button>

                  {moreOpen && (
                    <div className="absolute left-0 top-10 z-50 w-56 rounded-xl border border-slate-200 bg-white p-1.5 shadow-lg">
                      <Link
                        to="/onboarding"
                        className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[#182033] hover:bg-[#F8F9FC]"
                      >
                        <Users className="h-3.5 w-3.5 text-[#243F73]" />
                        <span>Senior–Junior Onboarding</span>
                      </Link>
                      {isLawyer && (
                        <Link
                          to="/lawyer/verification"
                          className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[#182033] hover:bg-[#F8F9FC]"
                        >
                          <UserCheck className="h-3.5 w-3.5 text-[#243F73]" />
                          <span>Bar Verification</span>
                        </Link>
                      )}
                      <Link
                        to="/lawyers/verified"
                        className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[#182033] hover:bg-[#F8F9FC]"
                      >
                        <Scale className="h-3.5 w-3.5 text-[#243F73]" />
                        <span>Verified Lawyers</span>
                      </Link>
                      <Link
                        to="/multilingual"
                        className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-[#182033] hover:bg-[#F8F9FC]"
                      >
                        <Languages className="h-3.5 w-3.5 text-[#243F73]" />
                        <span>Legal Translate</span>
                      </Link>
                      {isAdmin && (
                        <Link
                          to="/admin"
                          className="mt-1 flex items-center gap-2 border-t border-slate-100 px-3 py-2 pt-2.5 text-xs font-semibold text-[#101B35] hover:bg-[#F8F9FC]"
                        >
                          <ShieldCheck className="h-3.5 w-3.5 text-[#C6A15B]" />
                          <span>Admin Console</span>
                        </Link>
                      )}
                    </div>
                  )}
                </div>
              </>
            ) : (
              <>
                <Link to="/discover" className={navItemClass("/discover")}>
                  <Sparkles className="h-3.5 w-3.5 shrink-0 text-[#C6A15B]" />
                  <span>AI Match</span>
                </Link>
                <Link to="/lawyers/verified" className={navItemClass("/lawyers/verified")}>
                  <Scale className="h-3.5 w-3.5 shrink-0" />
                  <span>Verified Lawyers</span>
                </Link>
                <Link to="/dashboard" className={navItemClass("/dashboard")}>
                  <LayoutDashboard className="h-3.5 w-3.5 shrink-0" />
                  <span>Dashboard</span>
                </Link>
                <Link to="/consultations" className={navItemClass("/consultations")}>
                  <CalendarCheck className="h-3.5 w-3.5 shrink-0" />
                  <span>Consultations</span>
                </Link>
                <Link to="/multilingual" className={navItemClass("/multilingual")}>
                  <Languages className="h-3.5 w-3.5 shrink-0" />
                  <span>Translate</span>
                </Link>
              </>
            )}
          </nav>
        </div>

        {/* Right: Clean Non-Colliding Controls */}
        <div className="relative flex shrink-0 items-center gap-1.5 sm:gap-2.5">
          {user ? (
            <>
              <button
                type="button"
                onClick={async () => {
                  const next = !notifsOpen;
                  setNotifsOpen(next);
                  if (next) {
                    workflowApi.listNotifications(false).then(setNotifs).catch(() => {});
                  }
                }}
                className="relative inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-slate-600 transition hover:bg-slate-50 hover:text-[#101B35]"
                title="Notification Center"
                aria-label="Notification Center"
              >
                <Bell className="h-4 w-4" />
                {notifs.filter((n) => !n.is_read).length > 0 && (
                  <span className="absolute -right-1 -top-1 rounded-full bg-red-600 px-1.5 text-[10px] font-bold text-white">
                    {notifs.filter((n) => !n.is_read).length}
                  </span>
                )}
              </button>

              {notifsOpen && (
                <div className="absolute right-0 top-11 z-50 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold text-slate-700">
                    <span>Notifications ({notifs.length})</span>
                    <button type="button" onClick={() => setNotifsOpen(false)} className="text-slate-400">
                      Close
                    </button>
                  </div>
                  <div className="max-h-64 space-y-1.5 overflow-y-auto text-xs">
                    {notifs.length === 0 ? (
                      <p className="py-2 text-center text-slate-400">No workflow notifications.</p>
                    ) : (
                      notifs.slice(0, 10).map((n) => (
                        <div key={n.notification_id} className={`rounded-lg p-2 ${n.is_read ? "bg-slate-50" : "bg-indigo-50"}`}>
                          <div className="font-semibold text-slate-800">{n.title}</div>
                          <div className="text-slate-600">{n.message}</div>
                          {!n.is_read && (
                            <button
                              type="button"
                              onClick={async () => {
                                await workflowApi.markRead(n.notification_id);
                                setNotifs((prev) =>
                                  prev.map((x) => (x.notification_id === n.notification_id ? { ...x, is_read: true } : x))
                                );
                              }}
                              className="mt-1 text-[11px] font-semibold text-indigo-700"
                            >
                              Mark read
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}

              <Link
                to="/account"
                className="hidden h-9 shrink-0 items-center gap-2 whitespace-nowrap rounded-lg border border-slate-200 bg-[#F8F9FC] px-3 text-xs font-medium text-[#182033] transition hover:border-[#C6A15B]/60 hover:bg-white sm:inline-flex"
              >
                <span className="max-w-[110px] truncate font-semibold text-[#101B35]">{user.name}</span>
                <span className="rounded bg-[#101B35] px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-[#E7CD95]">
                  {user.role.replace("_", " ")}
                </span>
              </Link>

              <button
                type="button"
                onClick={handleLogout}
                className="hidden h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-slate-200 px-3 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 hover:text-red-700 sm:inline-flex"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>Logout</span>
              </button>
            </>
          ) : (
            <div className="hidden items-center gap-2 xl:flex">
              <Link
                to="/login"
                className="whitespace-nowrap rounded-lg px-3.5 py-2 text-sm font-medium text-[#182033] transition hover:bg-slate-100"
              >
                Login
              </Link>
              <Link
                to="/register"
                className="whitespace-nowrap rounded-lg bg-[#101B35] px-4 py-2 text-sm font-semibold text-white transition hover:bg-[#243F73]"
              >
                Get Started
              </Link>
            </div>
          )}

          {/* Mobile hamburger toggle */}
          <button
            type="button"
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav-menu"
            aria-label={mobileOpen ? "Close navigation menu" : "Open navigation menu"}
            onClick={() => setMobileOpen((prev) => !prev)}
            className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg border border-slate-200 text-[#101B35] hover:bg-slate-100 xl:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Responsive Mobile Navigation Drawer */}
      {mobileOpen && (
        <div
          id="mobile-nav-menu"
          className="border-t border-slate-200 bg-white px-4 py-4 shadow-md xl:hidden"
        >
          <div className="flex flex-col space-y-1.5 text-sm font-medium text-[#182033]">
            {showMarketingLinks ? (
              <>
                {PUBLIC_NAV_LINKS.map((item) => (
                  <a
                    key={item.label}
                    href={item.href}
                    onClick={(e) => handleAnchorNav(e, item.href)}
                    className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]"
                  >
                    {item.label}
                  </a>
                ))}
                {user && (
                  <Link
                    to={isLawyer || isAdmin ? "/cases" : "/dashboard"}
                    className="rounded-lg bg-[#101B35] px-3 py-2 font-semibold text-[#E7CD95]"
                  >
                    Open Workspace
                  </Link>
                )}
              </>
            ) : (
              <>
                <Link to="/dashboard" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                  Dashboard
                </Link>
                {(isLawyer || isAdmin) && (
                  <Link to="/cases" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                    Cases
                  </Link>
                )}
                <Link to="/consultations" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                  Consultations
                </Link>
                {(isLawyer || isAdmin) && (
                  <>
                    <Link to="/firms" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                      Firm &amp; Team
                    </Link>
                    <Link to="/onboarding" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                      Senior–Junior Onboarding
                    </Link>
                  </>
                )}
                {isLawyer && (
                  <Link to="/lawyer/verification" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                    Bar Verification
                  </Link>
                )}
                <Link to="/discover" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                  AI Match
                </Link>
                <Link to="/lawyers/verified" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                  Verified Lawyers
                </Link>
                <Link to="/multilingual" className="rounded-lg px-3 py-2 hover:bg-[#F8F9FC]">
                  Legal Translate
                </Link>
                {isAdmin && (
                  <Link to="/admin" className="rounded-lg px-3 py-2 font-semibold text-[#101B35] hover:bg-[#F8F9FC]">
                    Admin Console
                  </Link>
                )}
              </>
            )}

            <div className="border-t border-slate-100 pt-3">
              {user ? (
                <div className="flex flex-col gap-2">
                  <Link to="/account" className="rounded-lg border border-slate-200 px-3 py-2 text-center">
                    Account &amp; Security ({user.name})
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    className="rounded-lg bg-slate-900 px-3 py-2 text-white"
                  >
                    Logout
                  </button>
                </div>
              ) : (
                <div className="grid grid-cols-2 gap-2">
                  <Link
                    to="/login"
                    className="rounded-lg border border-slate-300 px-3 py-2 text-center text-[#101B35]"
                  >
                    Login
                  </Link>
                  <Link
                    to="/register"
                    className="rounded-lg bg-[#101B35] px-3 py-2 text-center font-semibold text-white"
                  >
                    Get Started
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </header>
  );
}
