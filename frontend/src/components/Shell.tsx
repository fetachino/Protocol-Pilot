"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import {
  getApiSource,
  getCurrentUser,
  getDemoUsers,
  getHealth,
  getStoredToken,
  loginDemoUser,
  retryDelayMs,
  signOutDemoUser,
  subscribeApiSource,
  type ApiSource,
} from "@/lib/api";
import { REPO_URL } from "@/lib/agents";
import type { DemoUser } from "@/lib/types";
import { useApiReconnect } from "@/lib/useApiReconnect";

import Logo from "./Logo";

const NAV_ITEMS = [
  { href: "/", index: "01", label: "Flight deck", hint: "Overview and upload" },
  { href: "/agents", index: "02", label: "Agent huddle", hint: "Six agents at work" },
  { href: "/about", index: "03", label: "Field guide", hint: "Stack, tools, and evidence" },
];

function isActivePath(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/" || pathname === "";
  return pathname === href || pathname.startsWith(`${href}/`);
}

export default function Shell({ children }: { children: ReactNode }) {
  const pathname = usePathname() || "/";
  const [source, setSource] = useState<ApiSource | null>(() => getApiSource());
  const [waking, setWaking] = useState(false);
  const [demoUsers, setDemoUsers] = useState<DemoUser[]>([]);
  const [demoUser, setDemoUser] = useState<DemoUser | null>(null);
  const [switching, setSwitching] = useState(false);
  const [sessionRetry, setSessionRetry] = useState(0);

  useEffect(() => {
    const unsubscribe = subscribeApiSource(setSource);
    const onSource = (event: Event) => {
      const detail = (event as CustomEvent<ApiSource>).detail;
      if (detail) setSource(detail);
    };
    window.addEventListener("pp-api-source", onSource);
    // Ping the API once so the status badge tells the truth. If it takes more
    // than a few seconds, the free Render instance is probably waking up.
    let cancelled = false;
    const wakeTimer = window.setTimeout(() => {
      if (!cancelled) setWaking(true);
    }, 3000);
    getHealth()
      .catch(() => undefined)
      .finally(() => {
        window.clearTimeout(wakeTimer);
        if (!cancelled) setWaking(false);
      });
    return () => {
      cancelled = true;
      unsubscribe();
      window.removeEventListener("pp-api-source", onSource);
      window.clearTimeout(wakeTimer);
    };
  }, []);

  // While the app is on snapshot data, try the health endpoint again and
  // again. When the free API wakes up, the app switches back to live data.
  useEffect(() => {
    if (source !== "snapshot") return;
    let cancelled = false;
    let attempt = 0;
    let timer: number | undefined;
    const wakeTimer = window.setTimeout(() => {
      if (!cancelled) setWaking(true);
    }, 0);

    async function probe(): Promise<void> {
      if (cancelled) return;
      if (document.visibilityState === "hidden") {
        schedule();
        return;
      }
      try {
        await getHealth();
      } catch {
        // Keep retrying below.
      }
      if (cancelled) return;
      if (getApiSource() === "live") {
        setWaking(false);
        return;
      }
      attempt += 1;
      schedule();
    }

    function schedule(): void {
      if (cancelled) return;
      timer = window.setTimeout(() => void probe(), retryDelayMs(attempt));
    }

    const onOnline = () => {
      if (cancelled) return;
      window.clearTimeout(timer);
      attempt = 0;
      void probe();
    };
    const onVisible = () => {
      if (cancelled || document.visibilityState !== "visible") return;
      window.clearTimeout(timer);
      attempt = 0;
      void probe();
    };

    schedule();
    window.addEventListener("online", onOnline);
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      cancelled = true;
      window.clearTimeout(wakeTimer);
      window.clearTimeout(timer);
      window.removeEventListener("online", onOnline);
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [source]);

  // If the page loaded while the API was asleep, try to start the demo
  // session again once the live API answers.
  useApiReconnect(() => {
    setSessionRetry((tick) => tick + 1);
  });

  async function retryNow(): Promise<void> {
    setWaking(true);
    try {
      await getHealth();
    } catch {
      // The automatic retry loop keeps trying after a manual attempt fails.
    }
    if (getApiSource() === "live") setWaking(false);
  }

  useEffect(() => {
    let cancelled = false;
    async function startDemoSession() {
      try {
        const payload = await getDemoUsers();
        if (cancelled) return;
        setDemoUsers(payload.demo_accounts);
        let active: DemoUser | null = null;
        if (getStoredToken()) {
          try {
            const me = await getCurrentUser();
            active = me.user;
          } catch {
            signOutDemoUser();
          }
        }
        if (!active) {
          const fallback = payload.demo_accounts.find((account) => account.key === "coordinator") ?? payload.demo_accounts[0];
          if (fallback) {
            const session = await loginDemoUser(fallback.key);
            active = session.user;
          }
        }
        if (!cancelled) setDemoUser(active);
      } catch {
        if (!cancelled) {
          setDemoUsers([]);
          setDemoUser(null);
        }
      }
    }
    startDemoSession();
    return () => {
      cancelled = true;
    };
  }, [sessionRetry]);

  async function switchDemoUser(event: React.ChangeEvent<HTMLSelectElement>) {
    const key = event.target.value;
    setSwitching(true);
    try {
      const session = await loginDemoUser(key);
      setDemoUser(session.user);
    } catch {
      // Keep the old session if the API call fails.
    } finally {
      setSwitching(false);
    }
  }

  const statusLabel =
    source === "live"
      ? "Live API connected"
      : waking
        ? "Waking API"
        : source === "snapshot"
          ? "Reconnecting API"
          : "Checking API";

  return (
    <div className="app-frame">
      <a href="#main" className="skip-link">
        Skip to main content
      </a>

      <aside className="sidebar">
        <div className="sidebar-top">
          <Logo size={46} />
          <p className="sidebar-tagline">Clinical protocol operations, cleared for takeoff.</p>
        </div>

        <nav className="side-nav" aria-label="Main navigation">
          <p className="side-label">Console</p>
          {NAV_ITEMS.map((item) => {
            const active = isActivePath(pathname, item.href);
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`side-link ${active ? "side-link-active" : ""}`.trim()}
                aria-current={active ? "page" : undefined}
              >
                <span className="side-link-index">{item.index}</span>
                <span className="side-link-text">
                  <span className="side-link-label">{item.label}</span>
                  <span className="side-link-hint">{item.hint}</span>
                </span>
              </Link>
            );
          })}
        </nav>

        {demoUsers.length > 0 ? (
          <div className="session-card">
            <label className="side-label" htmlFor="demo-user-select">
              Demo session
            </label>
            <select
              id="demo-user-select"
              className="session-select"
              value={demoUser?.key ?? ""}
              onChange={switchDemoUser}
              disabled={switching}
            >
              {!demoUser ? <option value="">Signing in…</option> : null}
              {demoUsers.map((account) => (
                <option key={account.key} value={account.key}>
                  {account.title} · {account.name}
                </option>
              ))}
            </select>
            <span className="session-note">
              {demoUser
                ? demoUser.role === "reviewer"
                  ? "Can resolve clinical reviews."
                  : "Can upload, screen, and edit checklists."
                : "Starting demo session…"}
            </span>
          </div>
        ) : null}

        <div className="sidebar-stamp" aria-hidden="true">
          <span>Synthetic data only</span>
          <small>No PHI · Demo build</small>
        </div>

        <div className="sidebar-bottom">
          <div className={`api-pill api-pill-${source ?? "checking"}`} role="status">
            <span className="api-dot" aria-hidden="true" />
            <span>{statusLabel}</span>
          </div>
          <a className="side-mini-link" href={REPO_URL} target="_blank" rel="noreferrer">
            GitHub repo <span aria-hidden="true">↗</span>
          </a>
          <p className="sidebar-fineprint">
            ProtocolPilot turns long protocols into clear site work. Built as a synthetic demo. Not for
            clinical use.
          </p>
        </div>
      </aside>

      <div className="app-body">
        <header className="mobile-bar">
          <Logo size={36} />
          <nav className="mobile-nav" aria-label="Mobile navigation">
            {NAV_ITEMS.map((item) => {
              const active = isActivePath(pathname, item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`mobile-link ${active ? "mobile-link-active" : ""}`.trim()}
                  aria-current={active ? "page" : undefined}
                >
                  {item.label}
                </Link>
              );
            })}
          </nav>
        </header>

        {source !== "live" && waking ? (
          <div className="snapshot-bar" role="status">
            <span className="snapshot-bar-dot" aria-hidden="true" />
            <span>
              <strong>Waking the live API.</strong> The free Render server sleeps after idle time, so the
              first request can take about 50 seconds.{" "}
              {source === "snapshot" ? "Bundled synthetic data is shown until it answers." : "Hang tight."}
            </span>
          </div>
        ) : source === "snapshot" ? (
          <div className="snapshot-bar" role="status">
            <span className="snapshot-bar-dot" aria-hidden="true" />
            <span>
              <strong>Reconnecting to the live API.</strong> You are seeing bundled synthetic data while
              the app retries automatically. Uploads and edits stay read-only.
            </span>
            <button type="button" className="snapshot-bar-action" onClick={() => void retryNow()}>
              Try now
            </button>
          </div>
        ) : null}

        <main id="main" className="main-content">
          {children}
        </main>

        <footer className="site-footer">
          <span>ProtocolPilot · Synthetic data only · No real patient data</span>
          <span className="footer-mid">Human review stays in the loop for low confidence items.</span>
          <a href={REPO_URL} target="_blank" rel="noreferrer">
            Source on GitHub ↗
          </a>
        </footer>
      </div>
    </div>
  );
}
