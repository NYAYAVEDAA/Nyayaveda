import { useEffect, useState } from "react";
import { LockKeyhole } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../api/client";

export function notifyTabs() {
  if (typeof BroadcastChannel === "undefined") return;
  const ch = new BroadcastChannel("nyaya-session");
  ch.postMessage("session changed");
  ch.close();
}
export function lockDevice() {
  window.dispatchEvent(new Event("nyaya:lock"));
}

export default function DeviceGuard({ children }) {
  const { user } = useAuth();
  const [state, set] = useState("");
  useEffect(() => {
    if (!user) return;
    let live = true;
    let timer,
      warning,
      lastActivity = 0;
    function expire() {
      if (live) location.replace("/login?ended=1");
    }
    async function lock() {
      set("locking");
      try {
        await api.post("/auth/lock", {}, { timeout: 8000 });
        ch?.postMessage("session changed");
        expire();
      } catch (err) {
        if (err.response?.status === 401) expire();
        else if (live) set("offline");
      }
    }
    function check() {
      if (document.hidden || !live) return;
      api
        .get("/auth/me", { timeout: 8000 })
        .then((r) => {
          if (!live) return;
          if (r.data.user_id !== user.user_id) expire();
          else set((s) => (s === "check" ? "" : s));
        })
        .catch((err) => {
          if (live) {
            if ([401, 403].includes(err.response?.status)) expire();
            else set((s) => (s === "check" ? "recheck" : s));
          }
        });
    }
    function visibility() {
      if (document.hidden) {
        set((s) => (s === "warning" ? "check" : s || "check"));
      } else check();
    }
    const ch =
      typeof BroadcastChannel !== "undefined"
        ? new BroadcastChannel("nyaya-session")
        : null;
    if (ch)
      ch.onmessage = (e) =>
        e.data === "active" ? elapsed() : location.reload();
    function restored(e) {
      if (e.persisted) location.reload();
    }
    function elapsed(event) {
      if (event && Date.now() - lastActivity > 2500) {
        lastActivity = Date.now();
        ch?.postMessage("active");
      }
      clearTimeout(timer);
      clearTimeout(warning);
      set((s) => (s === "warning" ? "" : s));
      warning = setTimeout(
        () => {
          if (live) set((s) => s || "warning");
        },
        14 * 60 * 1000,
      );
      timer = setTimeout(
        () => {
          if (live) lock();
        },
        15 * 60 * 1000,
      );
    }
    const events = ["keydown", "pointerdown", "wheel", "input"];
    events.forEach((k) =>
      window.addEventListener(k, elapsed, { passive: true }),
    );
    elapsed();
    window.addEventListener("nyaya:expired", expire);
    window.addEventListener("nyaya:lock", lock);
    window.addEventListener("pageshow", restored);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      live = false;
      clearTimeout(timer);
      clearTimeout(warning);
      ch?.close();
      events.forEach((k) => window.removeEventListener(k, elapsed));
      window.removeEventListener("nyaya:expired", expire);
      window.removeEventListener("nyaya:lock", lock);
      window.removeEventListener("pageshow", restored);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [user?.user_id]);
  const conceal = !!user && !!state && state !== "warning";
  return (
    <>
      {user && state === "warning" && (
        <div className="nv-warning" role="alert">
          Your workspace will lock in one minute. Save your work or interact to
          continue. <button onClick={() => set("")}>Stay signed in</button>
        </div>
      )}
      <div hidden={conceal}>{children}</div>
      {conceal && (
        <div className="nv-curtain" role="status">
          <LockKeyhole />
          <h1>Workspace hidden</h1>
          {state === "offline" ? (
            <>
              <p>
                Device sign-out could not be confirmed. Reconnect and retry
                before leaving this device.
              </p>
              <button onClick={lockDevice}>Retry sign-out</button>
            </>
          ) : state === "recheck" ? (
            <>
              <p>Could not confirm your session. Reconnect to continue.</p>
              <button onClick={() => location.reload()}>
                Reload workspace
              </button>
            </>
          ) : (
            <p>
              {state === "locking"
                ? "Ending this device session…"
                : "Checking your session…"}
            </p>
          )}
        </div>
      )}
    </>
  );
}
