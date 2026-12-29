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
for (const f of ["sw.js", "404.html", "robots.txt", "favicon.ico", "favicon.svg", "apple-touch-icon.png", "og-v1.png", "og-v2.png", "og-v3.png", "og-v4.png"]) {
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

/* v28: index.html stays the one file to edit. What is published is split so phones show the first screen quickly:
   dist/index.html (the styles and a ready-made Home), one such file for each page in PAGES (so /schools is a real
   address with its own title and description; v36: also for /schools/list and the like), and dist/app.js (all the code and data).
   Anything unexpected stops the build, which leaves the site that is already live untouched. */
async function splitPage() {
  const SITE = "https://wanderingeric.org";
  // text: false leaves the page to app.js (Study is thousands of formulas; the blog is fetched)
  const PAGES = {
    schools: { d: "Search 750+ universities in Japan by place, subject and ranking, and see which ones let you apply from abroad. Links go to each official site." },
    study: { text: false, d: "EJU maths, physics and chemistry formulas with diagrams, flashcards and quizzes, plus past papers, answer sheet practice and exam words. Free." },
    scholarships: { d: "100+ scholarships that students from Myanmar can apply for in Japan, with amounts, rules and official links, and a JASSO checker." },
    class: { d: "EJU maths classes in Burmese with Eric in Osaka: what each class covers and what it costs." },
    faq: { d: "Short, checked answers to what students from Myanmar ask about the EJU and applying to universities in Japan." },
    steps: { d: "The whole route from the EJU to an acceptance letter from a Japanese university, in seven steps." },
    blog: { text: false, d: "About Eric, who made Wandering Eric and teaches EJU maths in Osaka, and how to contact him." },
    privacy: { d: "What Wandering Eric keeps, where it is kept, and how to delete it." },
    write: { text: false, hide: true, d: "Eric's writing desk." }, // not for search engines
  };
  const src = (await readFile(path.join(root, "index.html"), "utf8")).replace(/\r\n/g, "\n");
  const at = src.indexOf('<div id="toast"');
  const blocks = [...src.slice(at).matchAll(/<script>\n([\s\S]*?)<\/script>\n/g)];
  if (at < 0 || blocks.length !== 2) throw new Error(`index.html: expected 2 script blocks after #toast, found ${blocks.length}`);
  // v36: the addresses of the site, from the list in the <head>. The same code goes into app.js as well.
  const route = /\/\*route\*\/\n([\s\S]*?)\/\*end route\*\/\n/.exec(src);
  const list = route && /var PAGES="([^"]+)"\.split/.exec(route[1]);
  if (!list) throw new Error("index.html: the list of addresses in the <head> was not found");
  const all = list[1].split(" ");
  for (const r of Object.keys(PAGES)) if (!all.includes(r)) throw new Error(`/${r} is missing from the list of addresses in the <head>`);
  for (const r of all) if (!PAGES[r.split("/")[0]]) throw new Error(`/${r} has no line in PAGES (scripts/build.mjs)`);
  const js = route[1] + blocks.map((b) => b[1]).join("\n");
  const { draw, titles, subt } = pretendBrowser(js);
  const PHOTO = (/var ABOUT=\{[^}]*real:"([^"]+)"/.exec(js) || [])[1];
  if (!PHOTO) throw new Error("index.html: ABOUT.real (Eric's photo) was not found");
  const once = (s, a, b) => { if (s.split(a).length !== 2) throw new Error("index.html: expected exactly one " + a.slice(0, 80)); return s.replace(a, () => b); };
  const v = createHash("sha256").update(js).digest("hex").slice(0, 10);
  // v36: the script is called site.js, and app.js stays as a copy of it: a page kept from an earlier version still finds its
  // script, and an earlier sw.js cannot answer for the new one with its old copy. The name now stays the same; ?v= gets past old copies.
  // If it fails to arrive, try once more, then say so.
  const tag = `<script>function appFail(){var d=document;if(window.__again){d.documentElement.className="wait";var p=d.querySelector("#main .loading");if(p)p.textContent="The guide could not finish loading. Check your connection, then reload the page.";return}window.__again=1;setTimeout(function(){var s=d.createElement("script");s.src="/site.js?v=${v}&again";s.onerror=appFail;d.body.appendChild(s)},1500)}</script>\n<script defer src="/site.js?v=${v}" onerror="appFail()"></script>\n`;
  const bare = once(once(src, blocks[0][0], "@@APP@@"), blocks[1][0], "");
  const main = '<main id="main" tabindex="-1">';
  const page = (html) => once(once(bare, "@@APP@@", tag), main, main + '<div id="pre">' + html + "</div>");

  const home = draw("home");
  if (!/<h1>/.test(home) || !/class="omap"/.test(home) || !/class="ohome"/.test(home) || home.length < 10000) throw new Error("Home could not be drawn during the build");
  for (const f of ["site.js", "app.js"]) await writeFile(path.join(out, f), js);
  await writeFile(path.join(out, "index.html"), page(home));

  const esc = (s) => s.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");
  for (const r of all) {
    const [top, sub, a] = r.split("/");
    // a page inside a section (/schools/list) has its own title; its text comes with app.js
    const o = sub ? { ...PAGES[top], text: false } : PAGES[top];
    const st = sub && (subt[top] || {})[sub === "apply" && a ? a : sub];
    const title = (st ? st + " | " : "") + titles[top];
    const html = o.text === false ? "" : draw(r);
    if (o.text !== false && !/<h1>/.test(html)) throw new Error(`The page ${r} could not be drawn during the build`);
    let p = once(page(html), '<html lang="en">', `<html lang="en" data-at="${r}">`);
    p = p.replace(/<title>[^<]*<\/title>/, () => `<title>${esc(title)}</title>`);
    p = once(p, `<link rel="canonical" href="${SITE}/">`, `<link rel="canonical" href="${SITE}/${r}">`);
    p = once(p, `<meta property="og:url" content="${SITE}/">`, `<meta property="og:url" content="${SITE}/${r}">`);
    for (const [k, val] of [['name="description"', o.d], ['property="og:title"', title], ['property="og:description"', o.d], ['name="twitter:title"', title], ['name="twitter:description"', o.d]]) {
      const rx = new RegExp(`<meta ${k} content="[^"]*">`);
      if (!rx.test(p)) throw new Error("index.html: no meta " + k);
      p = p.replace(rx, () => `<meta ${k} content="${esc(val)}">`);
    }
    // v39: tells Google whose photo is on About me (the picture's label itself is ABOUT.alt in index.html)
    if (r === "blog/about") p = once(p, "</head>", `<script type="application/ld+json">${JSON.stringify({
      "@context": "https://schema.org", "@type": "ProfilePage", url: `${SITE}/${r}`, primaryImageOfPage: `${SITE}${PHOTO}`,
      mainEntity: { "@type": "Person", name: "Eric", alternateName: "Wandering Eric", jobTitle: "EJU maths teacher", image: `${SITE}${PHOTO}`, url: `${SITE}/${r}`, sameAs: ["https://www.facebook.com/p/Wandering-Eric-61559440529169/"] },
    })}</script>\n</head>`);
    if (o.hide) p = once(p, '<meta name="description"', '<meta name="robots" content="noindex">\n<meta name="description"');
    await mkdir(path.dirname(path.join(out, r)), { recursive: true });
    await writeFile(path.join(out, r + ".html"), p);
    if (r === "schools") await writeFile(path.join(out, "school.html"), p); // /school opens Schools; the address becomes /schools
  }
  await writeFile(path.join(out, "sitemap.xml"), '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n' +
    ["", ...Object.keys(PAGES).filter((r) => !PAGES[r].hide)].map((r) => `<url><loc>${SITE}/${r}</loc></url>\n`).join("") +
    `<url><loc>${SITE}/blog/about</loc><image:image><image:loc>${SITE}${PHOTO}</image:loc></image:image></url>\n` + "</urlset>\n");
  console.log(`Home ${Math.round(home.length / 1024)} KB, app.js ${Math.round(js.length / 1024)} KB, ${all.length} more pages`);
}
// Runs the site's own code against a pretend browser, only to get each page's HTML as a new visitor on a phone sees it
function pretendBrowser(js) {
  const any = new Proxy(function () {}, {
    get: (t, k) => (k === Symbol.toPrimitive ? () => "" : k === Symbol.iterator ? [][Symbol.iterator] : k === "length" ? 0 : k === "then" ? undefined : any),
    set: () => true, has: () => true, apply: () => any, construct: () => any,
  });
  let pages, titles, subt;
  const win = { innerWidth: 390, addEventListener() {}, __PRE: (f, t, s) => { pages = f; titles = t; subt = s; }, location: { pathname: "/", search: "", hash: "", hostname: "", href: "" } };
  const ctx = { window: win, document: any, navigator: { userAgent: "" }, location: win.location, history: {}, setTimeout() {}, clearTimeout() {}, fetch: () => new Promise(() => {}), console };
  Object.defineProperty(ctx, "WR", { get: () => win.WR });
  vm.runInNewContext(js, ctx, { filename: "app.js" });
  if (!pages) throw new Error("app.js did not reach its start");
  // the exam date depends on the day, so it keeps its space but stays hidden until the visitor's browser fills it in
  return { titles, subt, draw: (r) => pages(r).replace('<p class="hdate">', '<p class="hdate" style="visibility:hidden">') };
}
