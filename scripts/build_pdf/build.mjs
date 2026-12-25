// Builds docs/Wallet-Ledger-Engine-Documentation.pdf from the Markdown docs,
// and the two short documents docs/report.pdf and docs/run-guide.pdf from
// short/*.html.
//
//   cd scripts/build_pdf
//   npm install
//   node build.mjs
//
// Sources: docs/design.md, docs/undo-scenario.md, docs/test-scenarios.md and the
// "نحوهٔ اجرا" section of README.md.
// Mermaid diagrams are rendered as vector SVG in the page; the sequence diagram
// gets a landscape page. Uses the installed Google Chrome, or Playwright's
// Chromium if Chrome is missing (`npx playwright-core install chromium`).

import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { Marked } from "marked";
import { chromium } from "playwright-core";

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, "../..");
const OUT_PDF = join(ROOT, "docs", "Wallet-Ledger-Engine-Documentation.pdf");
const BUILD_DIR = join(HERE, ".build");
const TITLE = "Digital Wallet Ledger Engine — مستندات";

const read = (rel) => readFileSync(join(ROOT, rel), "utf8");
const esc = (s) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

// ---------------------------------------------------------------- markdown
const marked = new Marked({ gfm: true });
marked.use({
  renderer: {
    code({ text, lang }) {
      if (lang === "mermaid") {
        const kind = text.trim().split(/\s/)[0];
        return `<figure class="diagram" data-kind="${kind}"><pre class="mermaid">${esc(text)}</pre></figure>\n`;
      }
      return `<pre class="code" dir="ltr"><code>${esc(text)}</code></pre>\n`;
    },
  },
});

function prepare(md) {
  return (
    md
      // the document title is replaced by the section header
      .replace(/^# .*\n/, "")
      // notes that only make sense on screen
      .replace(/^> .*mermaid\.live.*\n/m, "")
      // in a right-to-left paragraph a chain of steps reads right to left
      .replace(/ → /g, " ← ")
  );
}

function readmeRunSection() {
  const md = read("README.md");
  const start = md.indexOf("## نحوهٔ اجرا");
  const end = md.indexOf("\n## ", start + 5);
  if (start < 0 || end < 0) throw new Error("README: run section not found");
  return md
    .slice(start, end)
    .replace(/^## .*\n/, "")
    // the API section is not part of the PDF
    .replace(/ ?مسیرهای API در بخش بعد آمده است\./, "")
    .replace(/^### /gm, "## ")
    .replace(/^#### /gm, "### ");
}

const sections = [
  { eyebrow: "بخش ۱", title: "هدف و معماری کل", md: prepare(read("docs/architecture-and-goals.md")) },
  { eyebrow: "بخش ۲", title: "طراحی سیستم", md: prepare(read("docs/design.md")) },
  { eyebrow: "بخش ۳", title: "سناریوی لغو تراکنش", md: prepare(read("docs/undo-scenario.md")) },
  { eyebrow: "بخش ۴", title: "سناریوهای تست", md: prepare(read("docs/test-scenarios.md")) },
  { eyebrow: "پیوست", title: "نحوهٔ اجرا", md: prepare(readmeRunSection()) },
];

const toc = [
  "بخش ۱ — هدف و معماری کل: نگاشت به تعریف پروژه، لایه‌ها و مدل داده",
  "بخش ۲ — طراحی سیستم: معماری، نمودار کلاس و مستند الگوی فرمان",
  "بخش ۳ — سناریوی لغو تراکنش",
  "بخش ۴ — سناریوهای تست",
  "پیوست — نحوهٔ اجرای پروژه",
];

// Optional cover details, kept out of git: scripts/build_pdf/student.json, e.g.
//   { "دانشجو": "…", "شمارهٔ دانشجویی": "…", "زمان کلاس": "…" }
const studentFile = join(HERE, "student.json");
const student = existsSync(studentFile) ? JSON.parse(readFileSync(studentFile, "utf8")) : {};
const studentRows = Object.entries(student)
  .map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(String(v))}</td></tr>`)
  .join("\n    ");

const cover = `
<section class="cover">
  <p class="course">درس اصول طراحی نرم‌افزار · ردیف پروژه ۱۷</p>
  <h1>هستهٔ پردازش کیف پول اعتباری</h1>
  <p class="en" dir="ltr">Digital Wallet Ledger Engine</p>
  <hr>
  <p class="lead">مدل‌سازی تراکنش‌ها با الگوی فرمان (Command)، سازوکار بازگردانی (Undo)، تفکیک لایه‌های دامنه و ثبت تاریخچهٔ حسابرسی</p>
  <table class="meta">
    ${studentRows}
    <tr><th>سرفصل</th><td>الگوهای طراحی، معماری نرم‌افزار</td></tr>
    <tr><th>دامنه</th><td>شارژ اعتبار، انتقال داخلی میان کاربران، گزارش تراکنش</td></tr>
    <tr><th>پیاده‌سازی</th><td><code>Python</code> / <code>Django</code></td></tr>
  </table>
  <div class="toc">
    <h2>محتوای این سند</h2>
    ${toc.map((t) => `<p>${t}</p>`).join("\n    ")}
  </div>
</section>`;

const body = sections
  .map(
    (s) => `
<section class="part">
  <p class="eyebrow">${s.eyebrow}</p>
  <h1 class="part-title">${s.title}</h1>
  ${marked.parse(s.md)}
</section>`
  )
  .join("\n");

const fontCss = pathToFileURL(join(HERE, "node_modules/vazirmatn/Vazirmatn-font-face.css")).href;
const mermaidJs = pathToFileURL(join(HERE, "node_modules/mermaid/dist/mermaid.min.js")).href;

const html = `<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8">
<title>${TITLE}</title>
<link rel="stylesheet" href="${fontCss}">
<style>
  @page { size: A4; margin: 16mm 17mm 18mm; }
  @page landscape { size: A4 landscape; margin: 14mm 15mm 16mm; }
  :root { --navy: #1f3a5f; --line: #d5dbe3; --chip: #eef1f5; }
  html { font-family: Vazirmatn, sans-serif; font-size: 10pt; color: #1d2530; }
  body { margin: 0; line-height: 1.85; }
  p, li { text-align: justify; }
  h1, h2, h3 { color: var(--navy); line-height: 1.4; break-after: avoid; }
  h2 { font-size: 13pt; margin: 1.4em 0 .5em; }
  h3 { font-size: 11pt; margin: 1.2em 0 .4em; }
  code {
    font-family: ui-monospace, Menlo, Consolas, monospace; font-size: .82em;
    background: var(--chip); border-radius: 3px; padding: .05em .35em;
    direction: ltr; unicode-bidi: isolate;
  }
  pre.code {
    background: #f6f8fa; border: 1px solid var(--line); border-radius: 4px;
    padding: 8px 12px; font-size: 8.5pt; line-height: 1.55; text-align: left;
    white-space: pre-wrap; break-inside: avoid;
  }
  pre.code code { background: none; padding: 0; font-size: inherit; }
  table { width: 100%; border-collapse: collapse; margin: .6em 0 1em; font-size: 8.5pt; line-height: 1.6; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  th { background: var(--navy); color: #fff; font-weight: 600; text-align: right; padding: 5px 7px; }
  td { border: 1px solid var(--line); padding: 4px 7px; vertical-align: top; text-align: right; }
  tbody tr:nth-child(even) td { background: #fafbfc; }
  td code { overflow-wrap: break-word; }
  p:has(+ pre.code) { break-after: avoid; }
  .keep { break-inside: avoid; }
  blockquote { margin: .8em 0; padding: .2em 1em; border-right: 3px solid var(--navy); background: #f6f8fa; }

  .part { break-before: page; }
  .eyebrow { color: var(--navy); font-size: 8.5pt; font-weight: 600; margin: 0; }
  .part-title {
    font-size: 20pt; margin: 0 0 .8em; padding-bottom: .35em;
    border-bottom: 3px solid var(--navy);
  }

  figure.diagram { margin: 1em 0; text-align: center; break-inside: avoid; direction: ltr; }
  figure.diagram svg { display: inline-block; }
  .landscape { page: landscape; break-before: page; break-after: page; }

  .cover { padding-top: 30mm; }
  .cover .course { color: var(--navy); font-weight: 600; font-size: 10.5pt; }
  .cover h1 { font-size: 26pt; margin: 18mm 0 4mm; }
  .cover .en { color: var(--navy); font-size: 15pt; font-weight: 600; text-align: right; margin: 0; }
  .cover hr { width: 45%; margin: 12mm 0 12mm auto; border: 0; border-top: 3px solid var(--navy); }
  .cover .lead { font-size: 11pt; color: #3b4654; }
  .cover table.meta { margin-top: 16mm; font-size: 9.5pt; }
  .cover table.meta th { background: none; color: #6b7685; font-weight: 400; width: 22%; }
  .cover table.meta th, .cover table.meta td { border: 0; border-bottom: 1px solid var(--line); padding: 6px 4px; }
  .cover table.meta tr td { background: none; font-weight: 600; }
  .cover .toc { margin-top: 18mm; }
  .cover .toc h2 { font-size: 10.5pt; color: #1d2530; margin-bottom: .3em; }
  .cover .toc p { margin: .15em 0; font-size: 9.5pt; color: #3b4654; }
</style>
</head>
<body>
${cover}
${body}
<script src="${mermaidJs}"></script>
<script>mermaid.initialize({ startOnLoad: false });</script>
</body>
</html>`;

mkdirSync(BUILD_DIR, { recursive: true });
const htmlPath = join(BUILD_DIR, "documentation.html");
writeFileSync(htmlPath, html);

// ------------------------------------------------------------------ render
let browser;
try {
  browser = await chromium.launch({ channel: "chrome" });
} catch {
  browser = await chromium.launch();
}
const page = await browser.newPage();
await page.goto(pathToFileURL(htmlPath).href);
await page.evaluate(() => document.fonts.ready);

const failures = await page.evaluate(async () => {
  // The sequence diagram and its heading get a landscape page of their own.
  for (const fig of document.querySelectorAll('figure.diagram[data-kind="sequenceDiagram"]')) {
    const box = document.createElement("div");
    box.className = "landscape";
    const heading = fig.previousElementSibling;
    fig.before(box);
    if (heading && /^H[23]$/.test(heading.tagName)) box.append(heading);
    box.append(fig);
  }

  // Long identifiers in table cells may wrap after "_", "." or "/" only.
  for (const code of document.querySelectorAll("td code")) {
    const parts = code.textContent.split(/(?<=[_./])/);
    code.replaceChildren();
    parts.forEach((part, i) => {
      if (i) code.append(document.createElement("wbr"));
      code.append(part);
    });
  }

  // Keep each diagram on the same page as the heading and text that introduce it.
  for (const fig of document.querySelectorAll("figure.diagram")) {
    if (fig.closest(".landscape")) continue;
    const intro = [];
    let el = fig.previousElementSibling;
    while (el && el.tagName === "P" && intro.length < 2) { intro.unshift(el); el = el.previousElementSibling; }
    if (el && /^H[23]$/.test(el.tagName)) intro.unshift(el);
    if (!intro.length) continue;
    const keep = document.createElement("div");
    keep.className = "keep";
    intro[0].before(keep);
    keep.append(...intro, fig);
  }

  mermaid.initialize({
    startOnLoad: false,
    theme: "base",
    themeVariables: {
      primaryColor: "#eef2f7",
      primaryBorderColor: "#1f3a5f",
      primaryTextColor: "#1d2530",
      lineColor: "#4a5568",
      secondaryColor: "#f6f8fa",
      tertiaryColor: "#ffffff",
      noteBkgColor: "#fff8e1",
    },
    securityLevel: "loose",
    fontFamily: "Helvetica, Arial, sans-serif",
    flowchart: { htmlLabels: false },
    state: { useMaxWidth: false },
    class: { useMaxWidth: false },
    sequence: { useMaxWidth: false, mirrorActors: false },
  });
  const errors = [];
  await mermaid.run({ querySelector: "pre.mermaid", postRenderCallback: () => {} }).catch((e) => errors.push(String(e)));

  // Fit every diagram into the page: as wide as the text column, never taller
  // than most of a page, and never blown up past 1.4x.
  const MM = 96 / 25.4;
  for (const svg of document.querySelectorAll("figure.diagram svg")) {
    const landscape = !!svg.closest(".landscape");
    const maxW = (landscape ? 297 - 30 : 210 - 34) * MM;
    const maxH = (landscape ? 210 - 30 - 22 : 297 - 34 - 45) * MM;
    const vb = svg.viewBox.baseVal;
    const scale = Math.min(maxW / vb.width, maxH / vb.height, 1.4);
    svg.removeAttribute("style");
    svg.setAttribute("width", Math.floor(vb.width * scale));
    svg.setAttribute("height", Math.floor(vb.height * scale));
  }
  return errors;
});
if (failures.length) {
  await browser.close();
  throw new Error("mermaid: " + failures.join("\n"));
}

await page.pdf({
  path: OUT_PDF,
  preferCSSPageSize: true,
  printBackground: true,
  displayHeaderFooter: true,
  headerTemplate: "<span></span>",
  footerTemplate:
    '<div style="width:100%;text-align:center;font-size:7px;color:#8a94a3;font-family:sans-serif">' +
    '<span class="pageNumber"></span> / <span class="totalPages"></span></div>',
  tagged: true,
  outline: true,
});
console.log("wrote", OUT_PDF);

// ------------------------------------------------------- short documents
const shortMeta = [...Object.entries(student)];
shortMeta.splice(2, 0, ["درس", "اصول طراحی نرم‌افزار"]);
shortMeta.push(["پروژه", "ردیف ۱۷، Python و Django"]);
const shortRows = [];
for (let i = 0; i < shortMeta.length; i += 2) {
  const cells = shortMeta.slice(i, i + 2).map(([k, v]) => `<td><b>${esc(k)}:</b> ${esc(String(v))}</td>`);
  shortRows.push(`<tr>${cells.join("")}</tr>`);
}
const shortHead =
  `<link rel="stylesheet" href="${fontCss}">` +
  `<link rel="stylesheet" href="${pathToFileURL(join(HERE, "short/style.css")).href}">`;

for (const name of ["report", "run-guide"]) {
  const src = readFileSync(join(HERE, "short", `${name}.html`), "utf8")
    .replace("{{HEAD}}", shortHead)
    .replace("{{STUDENT}}", shortRows.join("\n"));
  const htmlFile = join(BUILD_DIR, `${name}.html`);
  writeFileSync(htmlFile, src);
  await page.goto(pathToFileURL(htmlFile).href);
  await page.evaluate(() => document.fonts.ready);
  const out = join(ROOT, "docs", `${name}.pdf`);
  await page.pdf({
    path: out,
    preferCSSPageSize: true,
    printBackground: true,
    displayHeaderFooter: true,
    headerTemplate: "<span></span>",
    footerTemplate:
      '<div style="width:100%;text-align:center;font-size:7px;color:#8a94a3;font-family:sans-serif">' +
      '<span class="pageNumber"></span> / <span class="totalPages"></span></div>',
    tagged: true,
  });
  console.log("wrote", out);
}

await browser.close();
