// Builds proof/bonus/design_document.docx (convert to PDF with Word) for the cloud-deployment bonus.
//   node proof/bonus/build_design_doc.js       (needs the npm package "docx")
// Load-test numbers are read from cloud_loadtest/loadtest_steps_*.csv and raw/failure_test.json,
// which make_loadtest_charts.py and failure_test.py write from the raw Locust output.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType, WidthType,
  BorderStyle, LevelFormat, VerticalAlign, Footer, PageNumber,
} = require("docx");

const HERE = __dirname;
const LT = path.join(HERE, "cloud_loadtest");
const FONT = "Times New Roman";
const W = 9070; // text width in DXA (A4, 2.5 cm margins)

// ---------- data ----------
function readCsv(f) {
  const [head, ...lines] = fs.readFileSync(f, "utf8").trim().split(/\r?\n/);
  const keys = head.split(",");
  return lines.map((l) => Object.fromEntries(l.split(",").map((v, i) => [keys[i], isNaN(+v) ? v : +v])));
}
const coarse = readCsv(path.join(LT, "loadtest_steps_space.csv"));
const fine = fs.existsSync(path.join(LT, "loadtest_steps_space_fine.csv")) ? readCsv(path.join(LT, "loadtest_steps_space_fine.csv")) : [];
const fail = JSON.parse(fs.readFileSync(path.join(LT, "raw", "failure_test.json"), "utf8")).summary;
const all = [...coarse, ...fine];
const ok = all.filter((s) => s.error_rate_pct < 1 && s.requests >= 20);
const best = ok.reduce((a, b) => (b.users > a.users || (b.users === a.users && b.throughput_rps > a.throughput_rps) ? b : a));
const firstBad = all.filter((s) => s.error_rate_pct >= 1).sort((a, b) => a.users - b.users)[0];
const R = best.throughput_rps; // successful requests per second at the best sustained step

// live-generation cost from our measured Kaggle T4 runs: 315 sentences in 10 to 18 minutes
const secFast = (10 * 60) / 315, secSlow = (18 * 60) / 315;
const T4 = 0.40, CPU_UP = 0.03, PRO = 9; // USD, Hugging Face price list (Dec 2026)
const per1kLiveFast = (T4 / (3600 / secFast)) * 1000, per1kLiveSlow = (T4 / (3600 / secSlow)) * 1000;
const per1kCached = (CPU_UP / (R * 3600)) * 1000;
const f2 = (x) => x.toFixed(2), f3 = (x) => x.toFixed(3);

// scenarios (assumed volumes, stated as such in the text)
const low = { req: 50000, hours: 365 };            // one T4 small on 12 h a day
low.cost = low.hours * T4 + PRO; low.per1k = (low.cost / low.req) * 1000;
const peak = { req: 2000000 };
peak.gpuHours = (peak.req * secSlow) / 3600 * 1.3; // slow-case seconds per request plus 30% headroom
peak.cost = peak.gpuHours * T4 + 730 * CPU_UP * 2 + PRO; // + two always-on CPU front-end replicas
peak.per1k = (peak.cost / peak.req) * 1000;
const PRICE = 5; // USD per 1,000 requests, pay as you go

// ---------- helpers ----------
function runs(text, base = {}) {
  const out = []; const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g; let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, font: FONT, ...base }));
    else if (t.startsWith("`")) out.push(new TextRun({ text: t.slice(1, -1), font: "Courier New", ...base, size: (base.size || 22) - 3 }));
    else out.push(new TextRun({ text: t.slice(1, -1), italics: true, font: FONT, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return out;
}
const P = (t, o = {}) => new Paragraph({ children: runs(t, { size: 22 }), alignment: AlignmentType.JUSTIFIED, spacing: { after: 110, line: 264 }, ...o });
const H1 = (t) => new Paragraph({ children: [new TextRun({ text: t, bold: true, font: FONT, size: 28 })], spacing: { before: 260, after: 120 }, keepNext: true });
const H2 = (t) => new Paragraph({ children: [new TextRun({ text: t, bold: true, font: FONT, size: 23 })], spacing: { before: 160, after: 80 }, keepNext: true });
const BUL = (items) => items.map((t) => new Paragraph({ children: runs(t, { size: 22 }), numbering: { reference: "bul", level: 0 }, alignment: AlignmentType.JUSTIFIED, spacing: { after: 60, line: 264 } }));
const CAP = (t) => new Paragraph({ children: runs(t, { size: 19 }), alignment: AlignmentType.JUSTIFIED, spacing: { before: 60, after: 200 } });
function IMG(file, width, caption) {
  const b = fs.readFileSync(file); const w = b.readUInt32BE(16), h = b.readUInt32BE(20);
  const pw = Math.round((width / 1440) * 96);
  return [new Paragraph({ children: [new ImageRun({ type: "png", data: b, transformation: { width: pw, height: Math.round(pw * h / w) } })], alignment: AlignmentType.CENTER, keepNext: true }), CAP(caption)];
}
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const RULE = (sz) => ({ style: BorderStyle.SINGLE, size: sz, color: "000000" });
function TABLE(head, rows, widths, caption, left = [0]) {
  const mk = (cells, ri, isHead) => new TableRow({ tableHeader: isHead, cantSplit: true, children: cells.map((c, ci) => new TableCell({
    width: { size: widths[ci], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER, margins: { top: 35, bottom: 35, left: 80, right: 80 },
    borders: { top: isHead ? RULE(8) : NONE, bottom: isHead ? RULE(4) : (ri === rows.length - 1 ? RULE(8) : NONE), left: NONE, right: NONE },
    children: [new Paragraph({ children: runs(String(c), { size: 19, bold: isHead || undefined }), keepNext: true,
      alignment: left.includes(ci) ? AlignmentType.LEFT : AlignmentType.CENTER, spacing: { after: 0 } })] })) });
  return [new Table({ width: { size: widths.reduce((a, b) => a + b, 0), type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
    borders: { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE },
    rows: [mk(head, -1, true), ...rows.map((r, i) => mk(r, i, false))] }), CAP(caption)];
}

// ---------- content ----------
const c = [];
c.push(new Paragraph({ children: [new TextRun({ text: "IdiomClear: Cloud Deployment and Startup Design", bold: true, font: FONT, size: 36 })], alignment: AlignmentType.CENTER, spacing: { after: 120 } }),
  new Paragraph({ children: [new TextRun({ text: "SemEval-2027 Task 4 project bonus. Team TransformersPrime-02-24-03403", font: FONT, size: 22 })], alignment: AlignmentType.CENTER, spacing: { after: 40 } }),
  new Paragraph({ children: [new TextRun({ text: "Maryam Ibrahim, Judy Elnaggar, Mohamed Ghonien, Asmaa Mahmoud", font: FONT, size: 22 })], alignment: AlignmentType.CENTER, spacing: { after: 300 } }));

c.push(H1("1  Summary"),
  P(`IdiomClear is a hypothetical start-up that rewrites sentences so that their idiom is replaced by a literal wording, in 13 languages. Our paraphrasing system is one component of its pipeline. The demo is deployed on a Hugging Face Space (\`12412mohamed/idiomclear_demo\`, Gradio, free ZeroGPU hardware). It serves our system's stored outputs for the development sentences, so it runs no live model. We load-tested the public deployment in steps until it failed: it sustained **${best.users} concurrent users at a p95 latency of ${best.p95_ms} ms with ${best.error_rate_pct}% errors** and ${f2(R)} successful requests per second. Errors first exceeded 1% at ${firstBad.users} users (${firstBad.error_rate_pct}% errors), all of them HTTP 429 responses from the hosting platform. A failure test with the model switched off returned the fallback result with a warning for ${fail.model_off_fallback_source} of ${fail.model_off_requests} requests. Section 6 compares the cloud cost per 1,000 requests with a price of $${PRICE}.`));

c.push(H1("2  System Design"),
  P("Figure 1 shows the full system. Blue boxes run today on the Hugging Face Space; dashed grey boxes are the production design, which is described but not deployed. The model (the idiom finder plus the generator) is one component behind the application service."),
  ...IMG(path.join(HERE, "fig_architecture.png"), W, "**Figure 1:** IdiomClear architecture. The model is one component; the application keeps answering through the cache and the fallback path when the model is down or slow."),
  H2("2.1  Components and design decisions"),
  ...BUL([
    "**Load balancing and autoscaling.** Today the Hugging Face proxy terminates HTTPS and routes to one replica. In production, a load balancer spreads requests over stateless application replicas in two zones, scaled on CPU use and queue length, with at least two replicas always on.",
    "**Model serving suited to size and latency.** The production model is our system: the XLM-RoBERTa base finder, small enough for CPU, and Qwen2.5-7B-Instruct loaded in 4-bit, which fits a single 16 GB T4 GPU (the hardware all our experiments ran on). One sentence takes 1.9 to 3.4 s on a T4 (315 dev sentences in 10 to 18 minutes), so live generation is served by GPU workers behind the application, not inside it.",
    "**Queue for slow requests, and caching.** Gradio's event queue already orders requests today. In production, interactive requests go to the GPU workers directly, while documents and batch jobs go to a job queue that workers consume. A response cache keyed by the sentence (implemented in the demo engine, which counts cache hits) answers repeated sentences without the model.",
    "**Database or storage.** Today the stored predictions and dev data are files shipped with the Space. In production, a managed database keeps request metadata, outputs and user feedback (\"wrong rewrite\"), which become new training data; raw text is kept only with the customer's consent.",
    "**Multi-zone fault tolerance, health checks and retries.** Application replicas and GPU workers run in two zones; the load balancer removes a replica that fails its health check. A failed or timed-out model call is retried once on another worker, with backoff.",
    "**Fallback when the model is down or slow.** Implemented in the demo: when the model is switched off, the service still answers with the cached or stored result and shows a warning banner. In production the same path applies when the model call exceeds its latency budget (5 s).",
    "**Monitoring, alerts and security.** Production tracks p95 latency, error rate, queue length, GPU health and spending, with alerts on each; budget alerts and a spending cap must be set before any paid hardware is used. Security: HTTPS only, per-customer API keys, per-key rate limits (the platform already applies a per-client limit, see Section 4), no logging of text without consent, and admin actions (switching the model off) protected by a token, as in the demo API.",
  ]));

c.push(H1("3  Resilience to Model Failure"),
  P(`The demo exposes a model on/off switch for this test. \`failure_test.py\` sent 5 sentences (FR, PT, UK, JA, KA) three times against the public Space: model on, model off, and model on again. With the model off, **${fail.model_off_http_200} of ${fail.model_off_requests} requests still returned HTTP 200**, all ${fail.model_off_fallback_source} answered from the fallback path (source \`fallback-cache\`) and all ${fail.model_off_with_warning} carried a warning banner. After the model was switched on again, ${fail.model_on_normal_source} of ${fail.model_on_requests} model-on requests used the normal path. Every response is saved in \`raw/failure_test.json\` (run at ${fail.time_utc} UTC).`));

c.push(H1("4  Load Test"),
  P("**Method.** Locust 2.48 (`locustfile_space.py`) simulated users who each send a development sentence to the public Space's API (`/gradio_api/call/run`, then read the result stream) and wait 1 to 3 seconds between requests. A request counts as successful only when the result stream completes. The load rose in 60-second steps (1, 5, 10, 20, 40 users, continuing to 150 unless more than 10% of requests failed), followed by a finer run starting at 20 users and rising by 5 users a minute under the same stop rule; it stopped after the 25-user step. All traffic came from one client machine, and only our own deployment was tested."),
  ...TABLE(["Run", "Users", "Requests", "Errors (%)", "Successful req/s", "p50 (ms)", "p95 (ms)"],
    [...coarse.map((s) => ["stepped", s.users, s.requests, s.error_rate_pct, f2(s.throughput_rps), s.p50_ms, s.p95_ms]),
     ...fine.map((s) => ["fine", s.users, s.requests, s.error_rate_pct, f2(s.throughput_rps), s.p50_ms, s.p95_ms])],
    [1100, 900, 1200, 1200, 1700, 1100, 1100], "**Table 1:** Load-test steps against the public Space (end-to-end time of one paraphrase request; raw Locust files in `cloud_loadtest/raw/`)."),
  ...IMG(path.join(LT, "fig_loadtest_latency_space.png"), 6200, "**Figure 2:** p50 and p95 end-to-end latency per load step (stepped run)."),
  ...IMG(path.join(LT, "fig_loadtest_throughput_space.png"), 7600, "**Figure 3:** Successful requests per second and error rate per load step (stepped run); the dashed line marks the 1% error limit."),
  P(`**Result.** The deployment sustained **${best.users} concurrent users at a p95 latency of ${best.p95_ms} ms with ${best.error_rate_pct}% errors**, completing ${f2(R)} requests per second. Latency stayed flat up to that point. The system failed at ${firstBad.users} users with ${firstBad.error_rate_pct}% errors (the stepped run failed at 40 users with 33.86%): the platform answered HTTP 429 (Too Many Requests) while the successful requests stayed fast (p50 300 to 330 ms at every step). So the limit we hit is the hosting platform's rate limit, not our application's speed. Because every simulated user came from one IP address, this limit most likely applies per client, so users spread over many addresses could probably go higher; we did not test that, and we report the measured value.`));

c.push(H1("5  Cost Estimate"),
  P(`Prices are Hugging Face's published hourly rates (December 2026): CPU Basic free, CPU Upgrade $${CPU_UP} per hour, Nvidia T4 small $${f2(T4)} per hour, and the PRO plan at $${PRO} per month, which is needed to host a ZeroGPU Space. The current demo therefore costs **$${PRO} per month** and incurs no hardware charges.`),
  ...TABLE(["Serving mode", "Basis", "Cost per 1,000 requests"],
    [["Stored or cached results (today's demo)", `CPU Upgrade at the measured ${f2(R)} req/s`, `$${f3(per1kCached)}`],
     ["Live generation on one T4 small", "1.9 to 3.4 s per sentence (our Kaggle T4 runs)", `$${f2(per1kLiveFast)} to $${f2(per1kLiveSlow)}`]],
    [3100, 3800, 2170], "**Table 2:** Cost per 1,000 requests at full use of the hardware. The live estimate assumes the T4 speed of our experiments and one request at a time (no batching).", [0, 1]),
  ...TABLE(["Traffic", "Assumed volume", "Hardware", "Monthly cost", "Per 1,000 requests"],
    [["Low", "50,000 requests / month", "1 T4 small, 12 h a day; PRO plan", `$${f2(low.cost)}`, `$${f2(low.per1k)}`],
     ["Peak", "2,000,000 requests / month", `${Math.round(peak.gpuHours)} T4 GPU-hours (slow case + 30%), 2 CPU front ends, PRO`, `$${f2(peak.cost)}`, `$${f2(peak.per1k)}`]],
    [900, 2000, 3170, 1500, 1500], "**Table 3:** Monthly cost at low and peak traffic for live generation. Volumes are planning assumptions; per-request GPU time comes from our measured runs. Cached requests would lower both figures.", [0, 1, 2]),
);

c.push(H1("6  Business Plan"),
  H2("6.1  Customer and problem"),
  P("Idioms are hard for language learners and are often translated word by word by machine translation. IdiomClear targets three customer groups: localisation agencies and machine-translation post-editors, who want idioms flattened before translation; plain-language and accessibility editors, who rewrite public texts for wide audiences; and language-learning apps, which want to show a literal meaning next to an idiom. All three need the idiom replaced while the rest of the sentence stays as it is."),
  H2("6.2  Product and the model's role"),
  P("A web editor and an API. The user submits a sentence; the idiom finder marks the expression, the generator rewrites it, and the response shows the rewrite, the replaced expression and whether the official gate check passes. The model is the core component, but the product is useful even when it fails: the fallback returns a stored result with a warning, and users can flag a bad rewrite, which becomes training data."),
  P("Our own results set the product's limits honestly: the system removes the idiom in 80% of development sentences (zero rate 0.20), but in a 20-sentence LLM-assisted meaning check (reported in our paper) only 4 rewrites kept the idiom's meaning. IdiomClear is therefore positioned as a suggestion tool with a human in the loop, not as automatic rewriting."),
  H2("6.3  Market and competitors"),
  P("General-purpose rewriting assistants, such as QuillBot, Wordtune, DeepL Write and Grammarly, rewrite whole sentences or paragraphs and are not built to target the idiom in a sentence. IdiomClear's differences are a narrow focus (only the idiom changes, so editors can review one edit), coverage of 13 languages including lower-resourced ones such as Georgian, Latvian and Persian, open models that can run inside a customer's own cloud for private text, and a measurable check that the idiom was removed."),
  H2("6.4  Pricing and unit economics"),
  ...BUL([
    `**Free:** 100 requests a day in the web editor, served mostly from the cache.`,
    `**Pay as you go:** $${PRICE} per 1,000 API requests.`,
    "**Team:** $29 a month including 10,000 requests, for editors and small agencies.",
    "**Private deployment:** a fixed monthly fee to run the open models in the customer's own cloud.",
  ]),
  P(`Against the price of $${PRICE} per 1,000 requests, live generation costs $${f2(per1kLiveFast)} to $${f2(per1kLiveSlow)} per 1,000 at full GPU use (Table 2), $${f2(peak.per1k)} at the assumed peak volume and $${f2(low.per1k)} at the assumed low volume (Table 3), so every scenario leaves a margin, and cached requests cost almost nothing ($${f3(per1kCached)} per 1,000). The main cost risk is idle GPU time at low traffic, which the design reduces by scaling GPU workers down outside working hours and serving repeated sentences from the cache.`),
  H2("6.5  Rules followed"),
  P("The deployment uses free hardware (ZeroGPU) on a PRO account and tests only our own Space. Before any paid hardware is used, a spending cap and budget alerts must be set on the billing account, and the Space should be paused after the graded demo."),
);

c.push(H1("7  Evidence"),
  ...BUL([
    "`cloud_loadtest/locustfile_space.py`, `failure_test.py` and `make_loadtest_charts.py`: the test and chart scripts.",
    "`cloud_loadtest/raw/`: raw Locust output (`space_*` stepped run, `space_fine_*` finer run, including per-second history), console logs and `failure_test.json`.",
    "`cloud_loadtest/loadtest_steps_*.csv` and `fig_loadtest_*.png`: the step tables and graphs above.",
    "`make_architecture.py` and `fig_architecture.png`: Figure 1.",
    "Live demo: https://huggingface.co/spaces/12412mohamed/idiomclear_demo (model on/off switch for the failure test).",
  ]));

const doc = new Document({
  styles: { default: { document: { run: { font: FONT, size: 22 } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 360, hanging: 240 } } } }] }] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1418, bottom: 1418, left: 1418, right: 1418 } } },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 18 })] })] }) },
    children: c,
  }],
});
Packer.toBuffer(doc).then((b) => { fs.writeFileSync(path.join(HERE, "design_document.docx"), b); console.log("wrote design_document.docx", { best, firstBad, per1kCached, per1kLiveFast, per1kLiveSlow, low, peak }); });
