// Next 16 static export writes prefetch payloads as nested folders such as
// agents/__next.agents/__PAGE__.txt, but the client asks for
// agents/__next.agents.__PAGE__.txt. Copy each payload to the dotted name so
// static hosts (GitHub Pages, local http.server) return 200 for prefetch.
import { copyFileSync, existsSync, readdirSync, statSync } from "node:fs";
import path from "node:path";

const outDir = path.resolve("out");

function copyNested(nextDir, rootDir, prefix) {
  for (const entry of readdirSync(nextDir)) {
    const full = path.join(nextDir, entry);
    const rel = [...prefix, entry];
    if (statSync(full).isDirectory()) {
      copyNested(full, rootDir, rel);
    } else {
      const dest = path.join(rootDir, `${rel.join(".")}`);
      if (!existsSync(dest)) copyFileSync(full, dest);
    }
  }
}

function walk(dir) {
  for (const entry of readdirSync(dir)) {
    const full = path.join(dir, entry);
    if (!statSync(full).isDirectory()) continue;
    if (entry.startsWith("__next.")) {
      copyNested(full, dir, [entry]);
    }
    walk(full);
  }
}

if (existsSync(outDir)) {
  walk(outDir);
  console.log("Prefetch payloads copied to dotted names.");
}
