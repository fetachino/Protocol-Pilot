"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";

import { getHealth, getApiSource, subscribeApiSource, type ApiSource } from "@/lib/api";
import { REPO_URL } from "@/lib/agents";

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

  useEffect(() => {
    const unsubscribe = subscribeApiSource(setSource);
    const onSource = (event: Event) => {
      const detail = (event as CustomEvent<ApiSource>).detail;
      if (detail) setSource(detail);
    };
    window.addEventListener("pp-api-source", onSource);
    // Ping the API once so the status badge tells the truth.
    getHealth().catch(() => undefined);
    return () => {
      unsubscribe();
      window.removeEventListener("pp-api-source", onSource);
    };
  }, []);

  const statusLabel =
    source === "live" ? "Live API connected" : source === "snapshot" ? "Snapshot mode" : "Checking API";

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

        {source === "snapshot" ? (
          <div className="snapshot-bar" role="status">
            <span className="snapshot-bar-dot" aria-hidden="true" />
            <span>
              <strong>Snapshot mode.</strong> The live API is not reachable, so you are seeing bundled
              synthetic data. Uploads and edits are read-only until the API is back.
            </span>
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
