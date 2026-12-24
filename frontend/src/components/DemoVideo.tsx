"use client";

import { useEffect, useState } from "react";

import { assetUrl } from "@/lib/api";

/** Lazy video frame. It checks that the file exists before showing a player. */
export default function DemoVideo({ className = "" }: { className?: string }) {
  const [state, setState] = useState<"checking" | "ready" | "missing">("checking");
  const url = assetUrl("demo/protocolpilot-demo.mp4");

  useEffect(() => {
    let cancelled = false;
    fetch(url, { method: "HEAD" })
      .then((response) => {
        if (!cancelled) setState(response.ok ? "ready" : "missing");
      })
      .catch(() => {
        if (!cancelled) setState("missing");
      });
    return () => {
      cancelled = true;
    };
  }, [url]);

  return (
    <div className={`video-frame ${className}`.trim()}>
      {state === "ready" ? (
        <video controls preload="metadata" playsInline>
          <source src={url} type="video/mp4" />
          Your browser cannot play this demo video. You can download it from the demo folder in the repo.
        </video>
      ) : (
        <div className="video-placeholder">
          <strong>{state === "checking" ? "Loading the demo reel…" : "Demo reel lands here"}</strong>
          <span>
            {state === "checking"
              ? "Checking for demo/protocolpilot-demo.mp4"
              : "A narrated walkthrough under two minutes. It shows upload, agent huddle, screening, amendment changes, and the audit trail."}
          </span>
        </div>
      )}
    </div>
  );
}
