// Writes paper/paper.tex (official ACL template: acl.sty + acl_natbib.bst) from the content in
// paper/build_paper.js, so the Word and LaTeX versions share one text.
//   node paper/make_tex.js        (no npm packages needed)
// Compile: pdflatex paper && bibtex paper && pdflatex paper && pdflatex paper   (or upload paper/ to Overleaf)
const fs = require("fs");
const path = require("path");
const HERE = __dirname;
const src = fs.readFileSync(path.join(HERE, "build_paper.js"), "utf8");
const start = src.indexOf("const title = [");
const end = src.indexOf("//                                      ASSEMBLY");
const content = src.slice(start, src.lastIndexOf("\n// =====", end));

// ---------- text conversion ----------
const UNI = { "±": "$\\pm$", "·": "$\\cdot$", "×": "$\\times$", "α": "$\\alpha$", "–": "--", "…": "\\ldots{}",
  "→": "$\\rightarrow$", "≈": "$\\approx$", "≥": "$\\geq$" };
function esc(t) {
  return t.replace(/[\\{}&%$#_~^]/g, (c) => ({ "\\": "\\textbackslash{}", "~": "\\textasciitilde{}", "^": "\\textasciicircum{}" }[c] || "\\" + c))
    .replace(/[±·×α–…→≈≥]/g, (c) => UNI[c]);
}
function quotes(t) { return t.replace(/"([^"]*)"/g, "``$1''"); }
function tex(text) {
  const out = []; const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g; let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(quotes(esc(text.slice(last, m.index))));
    const t = m[0];
    if (t.startsWith("**")) out.push("\\textbf{" + tex(t.slice(2, -2)) + "}");
    else if (t.startsWith("`")) out.push("\\texttt{" + esc(t.slice(1, -1)).replace(/--/g, "-{}-").replace(/(\/|\\_)/g, "$1\\allowbreak{}") + "}");
    else out.push("\\emph{" + tex(t.slice(1, -1)) + "}");
    last = m.index + t.length;
  }
  if (last < text.length) out.push(quotes(esc(text.slice(last))));
  return out.join("");
}

// ---------- stand-ins for the docx helpers: they record blocks ----------
const runs = (text) => [{ text }];
class TextRun { constructor(o) { this.text = o.text; } }
class Paragraph { constructor(o) { this.t = "raw"; this.text = (o.children || []).map((c) => c.text).join(""); } }
const AlignmentType = {};
const FONT = "", TEXT_W = 9070, COL_W = 4365;
const P = (s) => ({ t: "p", s });
const H1 = (s) => ({ t: "h1", s });
const H2 = (s) => ({ t: "h2", s });
const BUL = (items) => [{ t: "bul", items }];
const CAP = (s) => ({ t: "cap", s });
const CODE = (lines) => [{ t: "code", lines }];
const FIGURE = (file, width, caption) => [{ t: "fig", file, caption }];
const TBL = (head, rows, widths, caption, o = {}) => [{ t: "table", head, rows, widths, caption, o }];
const fn = new Function("runs", "TextRun", "Paragraph", "AlignmentType", "FONT", "TEXT_W", "COL_W", "P", "H1", "H2", "BUL", "CAP", "CODE", "FIGURE", "TBL",
  content + "\nreturn { title, body, refs };");
const { title, body } = fn(runs, TextRun, Paragraph, AlignmentType, FONT, TEXT_W, COL_W, P, H1, H2, BUL, CAP, CODE, FIGURE, TBL);

// ---------- floats ----------
const counters = { Table: 0, Figure: 0 };
function caption(s, kind) {
  const m = s.match(/^\*\*(Table|Figure) (\d+):\*\* ([\s\S]*)$/);
  if (!m || m[1] !== kind) throw new Error("caption format: " + s.slice(0, 40));
  if (+m[2] !== ++counters[kind]) throw new Error(`${kind} ${m[2]} is float number ${counters[kind]} in LaTeX`);
  return `\\caption{${tex(m[3])}}\\label{${kind === "Table" ? "tab" : "fig"}:${m[2]}}`;
}
function figure(b, wide) {
  const env = wide ? "figure*" : "figure";
  return `\\begin{${env}}[t]\n\\centering\n\\includegraphics[width=${wide ? "0.97\\textwidth" : "\\columnwidth"}]{figures/${b.file}}\n${caption(b.caption, "Figure")}\n\\end{${env}}\n`;
}
function table(b, wide) {
  const env = wide ? "table*" : "table";
  const n = b.head.length, total = b.widths.reduce((a, c) => a + c, 0);
  const left = (ci) => ci === 0 || (b.o.leftCols || []).includes(ci);
  const size = (b.o.size || 17) <= 15 ? "\\scriptsize" : "\\footnotesize";
  const spec = b.widths.map((w, ci) => `>{${left(ci) ? "\\raggedright" : "\\centering"}\\arraybackslash}p{${(w / total).toFixed(4)}\\dimexpr\\linewidth-${2 * n - 2}\\tabcolsep\\relax}`).join("");
  const row = (cells) => cells.map((c) => tex(String(c))).join(" & ") + " \\\\";
  const lines = [`\\begin{${env}}[t]`, "\\centering", size, "\\setlength{\\tabcolsep}{3pt}", `\\begin{tabular}{@{}${spec}@{}}`, "\\toprule",
    row(b.head.map((h) => `**${h}**`)), "\\midrule"];
  b.rows.forEach((r, i) => { if ((b.o.midrules || []).includes(i)) lines.push("\\midrule"); lines.push(row(r)); });
  lines.push("\\bottomrule", "\\end{tabular}", caption(b.caption, "Table"), `\\end{${env}}`);
  return lines.join("\n") + "\n";
}

// ---------- code blocks: prompts as wrapped typewriter text, commands one per line ----------
const NEWLINE_BEFORE = /^(Step \d|Answer in|EXPRESSION:|SENTENCE:|Sentence:|Your |```|The multiword expression to replace)/;
function code(lines) {
  if (lines.every((l) => l.trim().split(/\s{2,}/).length === 2)) {        // name + revision table
    return "{\\footnotesize\\ttfamily\\setlength{\\parindent}{0pt}\n" + lines.map((l) => { const [a, b] = l.trim().split(/\s{2,}/); return `${esc(a)}\\par\\hspace*{1em}${esc(b)}\\par`; }).join("\n") + "\n}\\medskip\n\n";
  }
  const paras = []; let cur = "";
  for (const l of lines) {
    if (l === "") { if (cur) paras.push(cur); paras.push(""); cur = ""; continue; }
    if (cur.endsWith(" \\")) { cur = cur.slice(0, -2) + " " + l.trim(); continue; }       // shell line continuation
    const isCmd = /^(python|bash)\b/.test(l);
    if (cur && (NEWLINE_BEFORE.test(l) || isCmd)) { paras.push(cur); cur = l; continue; }
    cur = cur ? cur + " " + l : l;
  }
  if (cur) paras.push(cur);
  const body = paras.map((p) => (p === "" ? "\\smallskip" : "\\hangindent=1em " + esc(p).replace(/`/g, "\\textasciigrave{}").replace(/--/g, "-{}-").replace(/(\/|\\_)/g, "$1\\allowbreak{}") + "\\par")).join("\n");
  return `{\\footnotesize\\ttfamily\\raggedright\\setlength{\\parindent}{0pt}\\setlength{\\hangindent}{1em}\n${body}\n}\\medskip\n\n`;
}

// ---------- assemble ----------
const t = title.map((p) => p.text);
const out = [];
let wide = false, inRefs = false;
const emit = (b) => {
  if (inRefs) return;
  if (b.t === "raw") { if (b.text === "Abstract") out.push("%ABSTRACT%"); return; }
  if (b.t === "p" && out[out.length - 1] === "%ABSTRACT%") { out[out.length - 1] = `\\begin{abstract}\n${tex(b.s)}\n\\end{abstract}\n`; return; }
  if (b.t === "h1") {
    const s = b.s.replace(/^[0-9A-Z]\s+/, "");
    if (s === "References") { inRefs = true; return; }
    if (/^A\s/.test(b.s)) out.push("\\appendix\n");
    out.push(`\\section{${tex(s)}}\\label{sec:${b.s.split(/\s/)[0]}}\n`);
    return;
  }
  if (b.t === "h2") { out.push(`\\subsection{${tex(b.s.replace(/^\d+\.\d+\s+/, ""))}}\\label{sec:${b.s.split(/\s/)[0]}}\n`); return; }
  if (b.t === "p") { out.push(tex(b.s) + "\n"); return; }
  if (b.t === "bul") { out.push("\\begin{itemize}\n" + b.items.map((i) => `\\item ${tex(i)}`).join("\n") + "\n\\end{itemize}\n"); return; }
  if (b.t === "code") { out.push(code(b.lines)); return; }
  if (b.t === "fig") { out.push(figure(b, wide)); return; }
  if (b.t === "table") { out.push(table(b, wide)); return; }
  throw new Error("unknown block " + b.t);
};
for (const b of body) {
  if (b && b.wide) { wide = true; b.wide.forEach(emit); wide = false; } else emit(b);
}
let text = out.join("\n");

// ---------- citations: the text cites in author-year form; turn each into natbib ----------
const CITES = [
  ["(Scholivet et al., 2026)", "\\citep{scholivet2026}"], ["(Zhang et al., 2020)", "\\citep{zhang2020}"],
  ["(Conneau et al., 2020)", "\\citep{conneau2020}"], ["; OpenAI, 2025)", "; \\citealp{openai2025})"],
  ["(OpenAI, 2025)", "\\citep{openai2025}"], ["(Yang et al., 2024)", "\\citep{yang2024}"], ["(Hu et al., 2022)", "\\citep{hu2022}"],
  ["(QLoRA; Dettmers et al., 2023)", "\\citep[QLoRA;][]{dettmers2023}"], ["(Feng et al., 2022)", "\\citep{feng2022}"],
  ["(Carbonell and Goldstein, 1998)", "\\citep{carbonell1998}"],
  ["(RACAI \\texttt{mwe\\_\\allowbreak{}baseline})", "(\\texttt{mwe\\_\\allowbreak{}baseline}; \\citealp{racai})"],
];
for (const [a, b] of CITES) {
  if (!text.includes(a)) throw new Error("citation not found: " + a);
  text = text.split(a).join(b);
}
const left = text.match(/(et al\.,|Goldstein,|OpenAI,) (19|20)\d\d/g);
if (left) throw new Error("unconverted citations: " + left.join(" | "));

const doc = String.raw`\documentclass[11pt]{article}
% Official ACL style files (https://github.com/acl-org/acl-style-files): acl.sty, acl_natbib.bst.
% Generated by paper/make_tex.js from paper/build_paper.js; edit the text there and regenerate.
\usepackage[final]{acl}
\usepackage{times}
\usepackage{latexsym}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{microtype}
\usepackage{inconsolata}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{array}

\title{${tex(t[0])}}

\author{${t[1].split(/\s{2,}/).map(tex).join(" \\quad ")} \\
  ${tex(t[2])} \\
  \url{${t[3].replace(/^Code:\s*/, "")}}}

\begin{document}
\maketitle
` + text + String.raw`
\bibliography{custom}

\end{document}
`;
fs.writeFileSync(path.join(HERE, "paper.tex"), doc);
console.log("wrote paper.tex:", counters.Table, "tables,", counters.Figure, "figures");
