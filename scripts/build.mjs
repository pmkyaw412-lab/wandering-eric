// Builds the site into dist/: copies index.html and media/, copies each post, and writes posts/index.json,
// the list the Blog page reads. Burmese text is checked for Zawgyi and converted to Unicode when found.
// Runs in GitHub Actions (see .github/workflows/pages.yml) and locally with: node scripts/build.mjs
import { cp, mkdir, readdir, readFile, rm, stat, writeFile } from "node:fs/promises";
import path from "node:path";
import { createHash } from "node:crypto";
import vm from "node:vm";
import YAML from "yaml";

const root = process.cwd();
const out = path.join(root, "dist");
const postsDir = path.join(root, "posts");

await rm(out, { recursive: true, force: true });
await mkdir(path.join(out, "posts"), { recursive: true });
await splitPage();
await cp(path.join(root, "count.js"), path.join(out, "count.js")); // the visit counter's script (GoatCounter)
// files that must sit beside index.html: icons, the link preview picture, the error page (v23)
for (const f of ["sw.js", "404.html", "robots.txt", "favicon.ico", "favicon.svg", "apple-touch-icon.png", "og-v1.png"]) {
  try { await cp(path.join(root, f), path.join(out, f)); } catch {}
}
for (const dir of ["media"]) {
  try { await stat(path.join(root, dir)); await cp(path.join(root, dir), path.join(out, dir), { recursive: true }); } catch {}
}
// GitHub Pages serves dist/ as is; .nojekyll keeps it from touching files that start with an underscore
await writeFile(path.join(out, ".nojekyll"), "");

let zawgyi = null;
try {
  const mod = await import("myanmar-tools");
  const mt = mod.default && mod.default.ZawgyiDetector ? mod.default : mod;
  zawgyi = { detector: new mt.ZawgyiDetector(), converter: new mt.ZawgyiConverter() };
} catch {
  console.warn("myanmar-tools is not installed, so posts are not checked for Zawgyi.");
}
const MYANMAR = /[က-႟ꩠ-ꩿ]/;
function toUnicode(text, label) {
  if (!zawgyi || !text || !MYANMAR.test(text)) return text;
  const p = zawgyi.detector.getZawgyiProbability(text);
  if (p > 0.9) {
    console.warn(`${label}: looks like Zawgyi (probability ${p.toFixed(2)}), converted to Unicode for the site. Please fix the source so it is Unicode.`);
    return zawgyi.converter.zawgyiToUnicode(text);
  }
  return text;
}

function isoDate(v) {
  if (v instanceof Date) return v.toISOString().slice(0, 10);
  if (v == null) return "";
  const s = String(v).trim();
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(s);
  return m ? `${m[1]}-${m[2]}-${m[3]}` : s;
}
function readingMinutes(body, lang) {
  const text = body.replace(/```[\s\S]*?```/g, " ").replace(/\$\$[\s\S]*?\$\$/g, " ").replace(/[#*_>`\[\]()!-]/g, " ");
  if (lang === "my" || lang === "ja") {
    const chars = text.replace(/\s/g, "").length;
    return Math.max(1, Math.round(chars / 500));
  }
  const words = text.trim().split(/\s+/).filter(Boolean).length;
  return Math.max(1, Math.round(words / 200));
}

const files = (await readdir(postsDir)).filter((f) => f.endsWith(".md")).sort();
const posts = [];
const slugs = new Set();
for (const file of files) {
  let src = (await readFile(path.join(postsDir, file), "utf8")).replace(/^﻿/, "");
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(src);
  if (!m) { console.warn(`${file}: no front matter, skipped.`); continue; }
  let fm;
  try { fm = YAML.parse(m[1]) || {}; } catch (e) { console.warn(`${file}: front matter could not be read (${e.message}), skipped.`); continue; }
  if (fm.draft === true) { console.log(`${file}: draft, left out.`); continue; }

  const title = toUnicode(String(fm.title || "").trim(), `${file} title`);
  const summary = toUnicode(String(fm.summary || "").trim(), `${file} summary`);
  const body = toUnicode(m[2], file);
  if (!title) { console.warn(`${file}: no title, skipped.`); continue; }
  const slug = String(fm.slug || file.replace(/\.md$/, "")).trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "");
  if (!slug) { console.warn(`${file}: no usable slug (add a slug field in Latin letters), skipped.`); continue; }
  if (slugs.has(slug)) { console.warn(`${file}: the slug "${slug}" is already used by another post, skipped.`); continue; }
  slugs.add(slug);
  const lang = ["my", "en", "ja"].includes(fm.lang) ? fm.lang : (MYANMAR.test(title + body) ? "my" : "en");
  const tags = Array.isArray(fm.tags) ? fm.tags.map(String).filter(Boolean) : (fm.tags ? String(fm.tags).split(",").map((t) => t.trim()).filter(Boolean) : []);
  const cover = fm.cover ? String(fm.cover).replace(/^\//, "") : "";
  const when = fm.date instanceof Date ? fm.date.toISOString() : String(fm.date || "");
  posts.push({ slug, file, title, date: isoDate(fm.date), when, lang, summary, cover, tags, mins: readingMinutes(body, lang) });
  // the site strips the front matter itself; keep the file whole so the copy in dist matches the source
  await writeFile(path.join(out, "posts", file), `---\n${m[1]}\n---\n${body}`);
}
posts.sort((a, b) => (b.when || "").localeCompare(a.when || "") || a.slug.localeCompare(b.slug));
// "when" keeps the time, so the site can sort these together with posts written in its writing desk
posts.forEach((p) => { p.when = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(p.when) ? p.when.slice(0, 16) : p.date ? p.date + "T09:00" : ""; });
await writeFile(path.join(out, "posts", "index.json"), JSON.stringify({ generated: new Date().toISOString(), posts }, null, 1));
console.log(`${posts.length} post${posts.length === 1 ? "" : "s"} listed in dist/posts/index.json`);

/* v28: index.html stays the one file to edit. What is published is split in two so phones show Home quickly:
   dist/index.html (the styles and a ready-made Home) and dist/app.js (all the code and data).
   Anything unexpected stops the build, which leaves the site that is already live untouched. */
async function splitPage() {
  const src = await readFile(path.join(root, "index.html"), "utf8");
  const at = src.indexOf('<div id="toast"');
  const blocks = [...src.slice(at).matchAll(/<script>\n([\s\S]*?)<\/script>\n/g)];
  if (at < 0 || blocks.length !== 2) throw new Error(`index.html: expected 2 script blocks after #toast, found ${blocks.length}`);
  const js = blocks.map((b) => b[1]).join("\n");
  const home = homeHTML(js);
  if (!/<h1>/.test(home) || !/class="omap"/.test(home) || !/class="ohome"/.test(home) || home.length < 10000) throw new Error("Home could not be drawn during the build");
  const main = '<main id="main" tabindex="-1">';
  if (src.split(main).length !== 2) throw new Error("index.html: <main> not found");
  const v = createHash("sha256").update(js).digest("hex").slice(0, 10);
  // the name stays app.js, so a page kept from an earlier version still finds its script; ?v= gets past old copies.
  // If it fails to arrive, try once more, then say so.
  const tag = `<script>function appFail(){var d=document;if(window.__again){d.documentElement.className="wait";var p=d.querySelector("#main .loading");if(p)p.textContent="The guide could not finish loading. Check your connection, then reload the page.";return}window.__again=1;setTimeout(function(){var s=d.createElement("script");s.src="app.js?v=${v}&again";s.onerror=appFail;d.body.appendChild(s)},1500)}</script>\n<script defer src="app.js?v=${v}" onerror="appFail()"></script>\n`;
  let page = src.slice(0, at) + src.slice(at).replace(blocks[0][0], () => tag).replace(blocks[1][0], () => "");
  page = page.replace(main, () => main + '<div id="pre">' + home + "</div>");
  await writeFile(path.join(out, "app.js"), js);
  await writeFile(path.join(out, "index.html"), page);
  console.log(`index.html ${Math.round(page.length / 1024)} KB, app.js ${Math.round(js.length / 1024)} KB`);
}
// Runs the site's own code against a pretend browser, only to get the HTML of Home as a new visitor on a phone sees it
function homeHTML(js) {
  const any = new Proxy(function () {}, {
    get: (t, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? [][Symbol.iterator] : k === "length" ? 0 : k === "then" ? undefined : any),
    set: () => true, has: () => true, apply: () => any, construct: () => any,
  });
  let home = "";
  const win = { innerWidth: 390, addEventListener() {}, __PRE: (f) => { home = f(); }, location: { hash: "", hostname: "", href: "" } };
  const ctx = { window: win, document: any, navigator: { userAgent: "" }, location: win.location, history: {}, setTimeout() {}, clearTimeout() {}, fetch: () => new Promise(() => {}), console };
  vm.runInNewContext(js, ctx, { filename: "app.js" });
  // the exam date depends on the day, so it keeps its space but stays hidden until the visitor's browser fills it in
  return home.replace('<p class="hdate">', '<p class="hdate" style="visibility:hidden">');
}
