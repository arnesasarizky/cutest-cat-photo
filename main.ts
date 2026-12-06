import { spawnSync } from "node:child_process";
import { existsSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

// Milo, the cutest cat: a pure-stdlib Python rasteriser draws the portrait.
const dir = dirname(fileURLToPath(import.meta.url));
mkdirSync("/output", { recursive: true });
const r = spawnSync("python3", [join(dir, "draw_cat.py"), "/output/entry.png"], {
  stdio: "inherit",
});
if (r.status !== 0) process.exit(r.status ?? 1);
if (!existsSync("/output/entry.png")) {
  console.error("entry.png missing after draw_cat.py");
  process.exit(1);
}
