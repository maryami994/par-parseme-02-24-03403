// Builds paper/paper.docx (ACL-style two-column layout) from the text below and paper/figures/*.png.
// The submitted paper is the ACL LaTeX version: node paper/make_tex.js turns this same text into paper/paper.tex.
//   node paper/build_paper.js            (needs the npm package "docx")
// Every number in this file is a dev-split row of results/log.csv or a count from results/error_analysis/.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  WidthType, BorderStyle, SectionType, LevelFormat, VerticalAlign, ExternalHyperlink,
} = require("docx");

const HERE = __dirname;
const FIG = (f) => path.join(HERE, "figures", f);
const FONT = "Times New Roman";
const PAGE_W = 11906, PAGE_H = 16838, MARGIN = 1418, GAP = 340; // A4, 2.5 cm margins, 0.6 cm column gap
const TEXT_W = PAGE_W - 2 * MARGIN;          // 9070 DXA = 16 cm
const COL_W = (TEXT_W - GAP) / 2;            // 4365 DXA = 7.7 cm
const PX = (dxa) => Math.round((dxa / 1440) * 96);

// ---------- inline markup: **bold**, *italic*, `code` ----------
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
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
const P = (text, o = {}) => new Paragraph({
  children: runs(text, { size: o.size || 22 }), alignment: o.align || AlignmentType.JUSTIFIED,
  spacing: { after: o.after ?? 100, before: o.before ?? 0, line: 240 }, indent: o.indent, keepNext: o.keepNext,
});
const H1 = (t) => new Paragraph({ children: [new TextRun({ text: t, bold: true, font: FONT, size: 24 })],
  spacing: { before: 200, after: 100 }, keepNext: true });
const H2 = (t) => new Paragraph({ children: [new TextRun({ text: t, bold: true, font: FONT, size: 22 })],
  spacing: { before: 140, after: 80 }, keepNext: true });
const BUL = (items, size = 22) => items.map((t) => new Paragraph({ children: runs(t, { size }), numbering: { reference: "bul", level: 0 },
  alignment: AlignmentType.JUSTIFIED, spacing: { after: 50, line: 240 } }));
const CAP = (t) => new Paragraph({ children: runs(t, { size: 19 }), alignment: AlignmentType.JUSTIFIED, spacing: { before: 60, after: 180 } });
const CODE = (lines, size = 15) => lines.map((l, i) => new Paragraph({
  children: [new TextRun({ text: l === "" ? " " : l, font: "Courier New", size })],
  spacing: { after: i === lines.length - 1 ? 140 : 0, line: 220 }, indent: { left: 120 } }));

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function FIGURE(file, widthDxa, caption) {
  const { w, h } = pngSize(FIG(file));
  const pw = PX(widthDxa), ph = Math.round(pw * h / w);
  return [new Paragraph({ children: [new ImageRun({ type: "png", data: fs.readFileSync(FIG(file)), transformation: { width: pw, height: ph } })],
    alignment: AlignmentType.CENTER, spacing: { before: 80, after: 0 }, keepNext: true }), CAP(caption)];
}

// ---------- booktabs-style table ----------
const NONE = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
const RULE = (sz) => ({ style: BorderStyle.SINGLE, size: sz, color: "000000" });
function TABLE(head, rows, widths, o = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  const size = o.size || 17;
  const mk = (cells, ri, isHead) => new TableRow({
    tableHeader: isHead, cantSplit: true,
    children: cells.map((c, ci) => new TableCell({
      width: { size: widths[ci], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
      margins: { top: 25, bottom: 25, left: 60, right: 60 },
      borders: {
        top: isHead ? RULE(8) : (o.midrules && o.midrules.includes(ri) ? RULE(4) : NONE),
        bottom: isHead ? RULE(4) : (ri === rows.length - 1 ? RULE(8) : NONE), left: NONE, right: NONE,
      },
      children: [new Paragraph({ children: runs(String(c), { size, bold: isHead || undefined }),
        alignment: ci === 0 || (o.leftCols && o.leftCols.includes(ci)) ? AlignmentType.LEFT : AlignmentType.CENTER, spacing: { after: 0 }, keepNext: true })],
    })),
  });
  return new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths, alignment: AlignmentType.CENTER,
    borders: { top: NONE, bottom: NONE, left: NONE, right: NONE, insideHorizontal: NONE, insideVertical: NONE },
    rows: [mk(head, -1, true), ...rows.map((r, i) => mk(r, i, false))] });
}
const TBL = (head, rows, widths, caption, o) => [TABLE(head, rows, widths, o), CAP(caption)];

// ======================================================================================
//                                       CONTENT
// ======================================================================================
const title = [
  new Paragraph({ children: [new TextRun({ text: "TransformersPrime at SemEval-2027 Task 4: Hint-Conditioned Paraphrasing of Multiword Expressions in 13 Languages", bold: true, font: FONT, size: 30 })],
    alignment: AlignmentType.CENTER, spacing: { after: 200 } }),
  new Paragraph({ children: [new TextRun({ text: "Maryam Ibrahim    Judy Elnaggar    Mohamed Ghonien    Asmaa Mahmoud", font: FONT, size: 22 })],
    alignment: AlignmentType.CENTER, spacing: { after: 40 } }),
  new Paragraph({ children: [new TextRun({ text: "NLP course project, Fall 2026. Team TransformersPrime-02-24-03403", font: FONT, size: 20 })],
    alignment: AlignmentType.CENTER, spacing: { after: 40 } }),
  new Paragraph({ children: [new TextRun({ text: "Code: https://github.com/maryami994/par-parseme-02-24-03403", font: "Courier New", size: 17 })],
    alignment: AlignmentType.CENTER, spacing: { after: 300 } }),
];

const body = [];
const W = (...blocks) => body.push({ wide: blocks.flat() });
const C = (...blocks) => body.push(...blocks.flat());

// ---------------- Abstract ----------------
C(new Paragraph({ children: [new TextRun({ text: "Abstract", bold: true, font: FONT, size: 24 })], alignment: AlignmentType.CENTER, spacing: { after: 100 } }),
  P("SemEval-2027 Task 4 (Par-PARSEME) asks for a paraphrase of a sentence that contains one *unmarked* idiom or multiword expression (MWE), such that the expression disappears and the meaning is kept. We study the task in the 13 languages with training data, with an open 7B model (Qwen2.5-7B-Instruct, 4-bit) that runs on a free GPU. Our central finding is that **locating the expression is the bottleneck**: the same zero-shot generator scores 44.63 MWE-gated BERTScore on our development split without help and 90.48 when it is told the gold expression. We therefore train a multilingual XLM-RoBERTa token tagger as an idiom finder (span F1 75.25 ± 0.18 over three seeds, against 35.5 for a prompted LLM and 21.2 for a lexicon) and feed its prediction to the generator as a one-line hint, which raises the score to 73.72, above the organizers' gpt-oss baseline re-scored on the same sentences (70.53). Building on this hint, a one-shot prompt with a retry reaches 76.02, QLoRA fine-tuning reaches 70.60, and verification with a repair round reaches 76.04 ± 0.56, within seed noise of prompting. Running the organizers' own prompt on our model gives 36.57, which indicates that their lead over our unaided model comes mainly from the model rather than the prompt. A judged sample shows that the automatic metric overrates one-word substitutions: only 4 of 20 outputs kept the idiom's meaning. All results are on our development split; the blind test set is released in January 2027.", { size: 20 }),
);

// ---------------- 1 Introduction ----------------
C(H1("1  Introduction"),
  P("Idioms and other multiword expressions (MWEs) are word combinations whose meaning is not the sum of their parts, such as *kick the bucket* or *red tape*. Rewriting a sentence so that its idiom is replaced by a literal wording helps readers who do not know the expression, for example in text simplification."),
  P("SemEval-2027 Task 4, Par-PARSEME, turns this into a multilingual shared task (Scholivet et al., 2026). The input is a plain sentence that contains exactly one MWE, **without** any marking of where the expression is; the output is a rewritten sentence in the same language from which the expression is gone. The task thus hides two problems: finding the expression, and rewriting it without changing the rest of the meaning. The official metric is a *gated* BERTScore: a prediction scores zero unless at least one word of the expression was removed or changed."),
  P("**Same prompt, different model.** Table 1 sets our work against the organizers' baseline on the same 315 development sentences. With the organizers' own prompt, their gpt-oss model scores 70.53, while our Qwen2.5-7B-Instruct scores only 36.57. gpt-oss is a mixture-of-experts model with 2.7 to 15 times more parameters in total than our 7.61B model (20.9B for gpt-oss-20b, 116.8B for gpt-oss-120b), although fewer are active for each token (3.6B or 5.1B; OpenAI, 2025). The organizers' prompt therefore does not carry over to our smaller, 4-bit model on a single free 16 GB GPU. Our pipeline closes this gap with the same model: a trained idiom finder tells the generator which words to replace, which raises the score to 73.72, 3.19 points above the baseline."),
  ...TBL(["System (prompt)", "Model, parameters", "Score", "Zero"],
    [["Organizers' baseline (organizers' prompt)", "gpt-oss-20b or -120b*: 20.9B / 116.8B total, 3.6B / 5.1B active; MoE weights in MXFP4", "70.53", "0.204"],
     ["Organizers' prompt on our model", "Qwen2.5-7B-Instruct, 7.61B, 4-bit NF4", "36.57", "0.590"],
     ["Our prompt v2, no hint", "Qwen2.5-7B-Instruct, 7.61B, 4-bit NF4", "44.63", "0.502"],
     ["**Our system: v2 + predicted idiom + retry**", "Qwen2.5-7B-Instruct, 4-bit, plus XLM-R base finder", "**73.72**", "**0.201**"]],
    [1350, 1950, 560, 505], "**Table 1:** The organizers' prompt on their model and on ours, against our system (dev macro MWE-gated BERTScore, 13 languages). *The task page names gpt-oss-20b, the released result columns gpt-oss-120b; the baseline row re-scores the organizers' released predictions with the official evaluator. Parameter counts are from the model cards.", { leftCols: [1], size: 15, midrules: [2] }),
  P("Our team of four built one system with four owned components: an idiom finder and baselines (M1), a prompted generator (M2), a fine-tuned generator (M3) and a verifier, repair and selection stage (M4). Each member ran controlled ablations of their own component on a shared development split, scored with the official evaluator."),
  P("**Contributions.**", { after: 40 }),
  ...BUL([
    "A shared evaluation harness around the official evaluator, a per-language development split and a re-scoring of the organizers' baseline on it, which replaces their released French scores, left over from a faulty first run (Section 4).",
    "A controlled *hint ablation* that measures how much knowing the expression is worth: 44.63 without a hint, 73.72 with a predicted hint and 90.48 with the gold hint, and a control run that separates the effect of the model from that of the prompt (Section 5.1).",
    "A multilingual token-tagging idiom finder that generalises to unseen expressions (span F1 75.25 ± 0.18), compared with a prompted LLM finder and a lexicon finder (Section 5.2).",
    "Ablations of prompting (examples, hint, instruction language, retry), parameter-efficient fine-tuning and candidate selection, all with the same hint (Sections 5.3 to 5.5), and an error analysis that attributes 62 of 63 remaining failures of the hinted system to the finder (Section 6).",
  ]),
);

// ---------------- 2 Background ----------------
C(H1("2  Background and Related Work"),
  H2("2.1  Task definition and metric"),
  P("Each test item is a pair (`source_sent_id`, `raw_text`); a system returns one prediction per item. During training, the data also provide the sentence with the expression tagged as `[[...]]`, the expression type (verbal VID, nominal NID or adjectival AdjID) and two reference paraphrases, a *minimal* one that changes as little as possible and a *creative* one. A system may read only `raw_text`; the tagged text and the gold expression are training and scoring information."),
  P("The official evaluator (`tools/evaluate.py`) first applies the **MWE gate**: it splits the input and the prediction on spaces, aligns them and passes the sentence only if a deleted or replaced input token, with punctuation stripped, equals a token of the gold expression. Passing sentences receive the higher BERTScore (Zhang et al., 2020) with `bert-base-multilingual-cased` against the two references; failing sentences score zero. Because tokens are whole space-separated strings, replacing *Académie* in *l'Académie militaire* does **not** pass the gate (the token is *l'Académie*), whereas changing *militaire* does. The evaluator also reports the diversity of the changed words (entropy, variety and balance). The final shared-task ranking will use a manual score by native speakers (idiom sense counted twice, plus sense of the rest of the sentence and grammaticality), which is not available during development."),
  H2("2.2  Data"),
  P("We use the organizers' `par-parseme` release (data commit pinned in `results/data_commit.txt`). It contains 1,601 training sentences in 13 languages (Greek EL, Persian FA, French FR, Hebrew HE, Japanese JA, Georgian KA, Latvian LV, Polish PL, Portuguese PT, Romanian RO, Slovene SL, Swedish SV and Ukrainian UK), 66 to 150 per language, with 744 NID, 707 VID and 150 AdjID expressions. English and Italian appear only in the test set. The test set (about 100 sentences per language) is released in January 2027, and at most half of its expressions per language occur in the training data, so a system must handle unseen expressions. Table 2 gives the statistics of our split."),
  ...TBL(["Lang", "Train", "Dev", "VID", "NID", "AdjID", "Seen"],
    [["FR", 76, 19, 22, 65, 8, 1], ["KA", 120, 30, 119, 30, 1, 11], ["EL", 118, 29, 83, 57, 7, 4], ["HE", 113, 28, 15, 120, 6, 4],
     ["JA", 103, 25, 55, 63, 10, 1], ["LV", 114, 28, 96, 40, 6, 2], ["FA", 84, 20, 41, 45, 18, 3], ["PL", 64, 15, 38, 32, 9, 0],
     ["PT", 119, 29, 40, 94, 14, 8], ["RO", 110, 27, 26, 71, 40, 4], ["SL", 103, 25, 71, 45, 12, 0], ["SV", 53, 13, 32, 25, 9, 3],
     ["UK", 109, 27, 69, 57, 10, 2], ["**All**", "**1286**", "**315**", "**707**", "**744**", "**150**", "**43**"]],
    [700, 610, 560, 610, 610, 660, 615],
    "**Table 2:** Our split of the training data (seed 4417). VID/NID/AdjID count all 1,601 sentences; *Seen* is the number of dev sentences whose expression also occurs in our train split (43 of 315, 13.7%).", { midrules: [13] }),
  H2("2.3  Prior approaches"),
  P("**MWE identification and paraphrasing.** The PARSEME shared tasks evaluate the identification of multiword expressions across many languages; edition 2.0 covers all MWE types and adds paraphrasing as a second subtask, which is the task we address (Scholivet et al., 2026). We cast identification as token tagging with the multilingual encoder XLM-RoBERTa (Conneau et al., 2020)."),
  P("**Organizers' baseline.** The organizers' baseline prompts a general LLM, without fine-tuning, to *remove multiword expressions* while keeping as many words as possible (RACAI `mwe_baseline`), run with a gpt-oss model (OpenAI, 2025). Our generator is the open instruction-tuned model Qwen2.5-7B-Instruct (Yang et al., 2024)."),
  P("**Adaptation and selection.** M3 uses low-rank adapters (Hu et al., 2022) on a 4-bit quantised model (QLoRA; Dettmers et al., 2023), which makes a 7B model trainable on a single free GPU. M4 selects candidates with LaBSE sentence embeddings (Feng et al., 2022) and a maximal-marginal-relevance diversity penalty (Carbonell and Goldstein, 1998). The official metric builds on BERTScore (Zhang et al., 2020)."),
);

// ---------------- 3 System ----------------
W(...FIGURE("fig_pipeline.png", TEXT_W - 400, "**Figure 1:** System overview. The idiom finder predicts the expression from the plain sentence; the generator receives it as a hint and writes one or more candidates; the selection stage verifies the candidates against the same predicted expression, repairs failures and picks one output."));
C(H1("3  System Description"),
  P("Figure 1 shows the pipeline. All components read only the plain sentence at test time; the gold expression is used to train the finder and the M3 adapters, and as a development-only upper bound."),
  H2("3.1  Idiom finder (M1)"),
  P("**Labels.** The tagged training text is tokenised differently from the plain sentence (e.g. *de les* vs. *des*), so we map each `[[...]]` span onto `raw_text` by a character alignment and label the subwords inside it. The alignment reproduces 1,579 of the 1,601 gold spans exactly (98.6%)."),
  P("**Model.** A single `xlm-roberta-base` token classifier (two labels, pinned revision) is trained on the pooled train split of all 13 languages (1,286 sentences), because each language has only 53 to 120 training sentences and an encoder covering about 100 languages lets them share what an expression looks like; it also covers the test-only English and Italian. Table 3 lists the hyperparameters. They are standard values for fine-tuning a base-size encoder and were fixed before training; we did not tune them or stop early on the development split."),
  P("**Decoding.** Subwords with probability ≥ 0.5 are marked; a partly marked word is widened to its run of letters, stopping at apostrophes so that the predicted token matches what the gate compares (*Académie* in *l'Académie*). Because every sentence contains exactly one expression, the finder falls back to the single most probable word when nothing passes the threshold, so it never returns an empty span. Decoding perfect labels this way recovers 98.1% of the gold spans; the misses are Japanese tokenisation cases."),
  ...TBL(["Setting", "Value"],
    [["Encoder", "xlm-roberta-base"], ["Optimizer", "AdamW, weight decay 0.01"], ["Learning rate", "3e-5, linear schedule, 10% warm-up"],
     ["Batch size / epochs", "16 / 10"], ["Max length", "192 subwords"], ["Gradient clipping", "1.0"],
     ["Class weight (expression)", "3 (expression subwords are ≈10%)"], ["Threshold", "0.5, one-word fallback"], ["Seeds", "11, 22, 33"]],
    [1700, 2600], "**Table 3:** Idiom finder hyperparameters (`scripts/find_spans.py`). Training loss falls from 45.6 to 0.95; training takes about 3 minutes on a Kaggle T4.", { leftCols: [1] }),
  H2("3.2  Generator and prompts (M1)"),
  P("The generator is `Qwen/Qwen2.5-7B-Instruct` (pinned revision), loaded in 4-bit NF4 with fp16 compute so that it fits a 16 GB T4, and decoded greedily with at most 192 new tokens, so every run is deterministic up to 4-bit kernel differences across sessions. We developed three zero-shot prompts on French (full text in Appendix B). **v1** asks to replace *the idiom* by a literal wording. **v2** states that the expression may be verbal, nominal or adjectival and may *look literal*, and forbids reusing its words. **v3** asks the model to first copy the expression and then rewrite only it. A **hint** adds one line, `The multiword expression to replace is: \"…\"`, and leaves the rest of the prompt unchanged, so that hint rows differ only in what the model is told. An optional **retry** asks again in the same chat when the answer would certainly score zero: when it equals the input or, with a hint, when it keeps every hinted word. The check reimplements the official gate function and agrees with it in 580 of 580 cases; it reads no gold information."),
  H2("3.3  Prompted generator (M2)"),
  P("M2 keeps the generator and prompt v2 and changes one factor at a time: the number of solved examples from the same language's train split (0, 1, 3 or 5, chosen with seed 4417 and cycled through the MWE types), the predicted hint, the instruction language (English vs. an LLM translation into the sentence's language, not checked by native speakers) and the retry. The robustness of the example choice is measured with example seeds 11, 22 and 33."),
  H2("3.4  Fine-tuned generator (M3)"),
  P("M3 fine-tunes the same model with QLoRA: 4-bit NF4 base, LoRA rank 16, α = 32, dropout 0.05 on the query, key, value and output projections, learning rate 2e-4 with a cosine schedule and 3% warm-up, batch size 1 with 8 accumulation steps, maximum length 256 and three epochs, with the loss on the paraphrase tokens only. The adapters are trained on the pooled train split. In the final variant the training prompt contains the *gold* train expression as a hint, while evaluation uses the finder's prediction and the retry."),
  H2("3.5  Verification, repair and selection (M4)"),
  P("M4 keeps M2's best configuration fixed and changes only how the final output is chosen. For each sentence it caches one greedy and seven sampled candidates (temperature 0.8, top-p 0.95). **Filter** (row 6) removes copies, gate failures with respect to the *predicted* expression, wrong-script outputs, implausible lengths, loops and format artefacts, and picks the candidate that removes most of the expression (character-3-gram survival). **Repair** (row 7) adds one round of one greedy and three sampled candidates with the retry message when no candidate passes. **Rerank** (row 8) scores valid candidates by 0.6 · LaBSE similarity + 0.2 · elimination + 0.2 · fluency (mean token probability under the generator) with an MMR penalty of 0.15 against tokens already changed in the same language."),
);

// ---------------- 4 Experimental setup ----------------
C(H1("4  Experimental Setup"),
  P("**Split.** No official development set exists and the test labels are never available, so we hold out 20% of each language's training data, at least 10 sentences, with seed 4417 (`scripts/make_dev_split.py`): 1,286 train and 315 dev sentences, 13 to 30 per language (Table 2). The split is per language so that every language is reported, and fixed so that all members evaluate on the same sentences. Few-shot examples and training data come from the train split only."),
  P("**Metric.** Every score is the official MWE-gated BERTScore (×100) computed by the organizers' `evaluate.py`, reported per language and as the macro average over the 13 languages, because one sentence moves a language's score by 3 to 8 points. We also report the **zero rate**, the fraction of sentences that fail the gate, as zeros / (gate passes + zeros); the evaluator's own count of evaluated elements covers only gate passes. Our formula matches the official mask in all 39 language × row checks. The finder is evaluated by word-level span F1 and exact match against the gold expression."),
  P("**Harness.** `scripts/score_dev.py` (owned by M1, used by all members) validates every prediction file against the official JSON schema, cuts the gold file to the predicted sentences (the evaluator crashes on partial files), runs the evaluator, and appends each score to `results/log.csv`, the single source of every number in this paper. It handles two evaluator crashes: when it fails in its diversity part after printing the scores, the printed scores are kept; when no sentence of a language passes the gate, BERTScore receives an empty list, and the official gate and BERTScore functions are rerun, which gives 0 by the official formula."),
  P("**Baselines.** (i) *Organizers' baseline* (row 0): RACAI's zero-shot prompted LLM. The task page names gpt-oss-20b run locally through Ollama, while the column names of the released baseline results name gpt-oss-120b, so we cannot say which of the two produced the predictions. We did not run this model ourselves. We re-score the organizers' released predictions for our dev sentences with the official `evaluate.py`: 70.53. Averaging their released per-sentence CSV scores over the same sentences reproduces our value exactly in 12 languages, but not in French (72.51 against 62.32; 4 of the 19 French dev sentences disagree). The baseline README explains why: in the first French run the idioms were highlighted in the model's input, and the French predictions were later replaced while the CSV scores were not updated. The CSV mean over all training sentences (71.23) is therefore not comparable with our numbers. The public baseline code sets no decoding parameter except a command-line temperature (0.01 in its README example), so the exact settings of the released run are unknown. (ii) *Lexicon baseline* (row c): the train-split expressions matched in the sentence (exact, elided-article and stem matches, at most three intervening words, at least one content word of four or more letters), replaced by the edit the minimal reference made in training or else deleted. (iii) *Zero-shot LLM* (row 1): prompt v2 without a hint."),
  P("**Compute.** M1 and M2 ran on Kaggle (NVIDIA T4, 16 GB). One generator variant over all languages takes 10 to 18 minutes, the finder trains in about 3 minutes, and the complete M1 pipeline takes about one hour; M2's first six prompting runs took 82 minutes. M3 needed about 15 minutes of training and 20 minutes of evaluation per seed on a T4. The 4-bit generator fits in 8 GB of GPU memory. Package versions and model revisions are pinned (Appendix C); a fresh Kaggle rerun reproduced all 179 previously logged M1 values exactly."),
);

// ---------------- 5 Results ----------------
C(H1("5  Results"),
  P("All results in this section are on our development split (315 sentences) unless stated otherwise. Test results are discussed in Section 5.6."),
  H2("5.1  Baselines and the hint ablation (M1)"),
  ...TBL(["ID", "System", "Score", "Zero"],
    [["0", "Organizers' baseline (gpt-oss), released predictions re-scored", "70.53", "0.204"],
     ["c", "Lexicon baseline (no neural model)", "14.14", "0.853"],
     ["1", "Qwen-7B zero-shot, prompt v2, no hint", "44.63", "0.502"],
     ["1-org", "Qwen-7B, organizers' prompt", "36.57", "0.590"],
     ["3", "Row 1 + predicted expression + retry", "**73.72**", "**0.201**"],
     ["4", "Row 1 + gold expression + retry (upper bound)", "90.48", "0.024"]],
    [560, 2650, 650, 505], "**Table 4:** M1 baselines and hint ablation (dev, macro over 13 languages). Row 4 reads the gold expression and is not a system.", { leftCols: [1], midrules: [2, 4] }),
  P("Table 4 and Figure 2 show the central result. Without a hint, the zero-shot generator fails the gate on half of the sentences (zero rate 0.502) and scores 44.63, far below the organizers' baseline. Given the gold expression it scores 90.48 and fails on only 2.4% of the sentences, above the baseline in every language (Figure 3). Knowing the expression is therefore worth about 46 points, and the predicted expression recovers 29 of them: row 3 reaches 73.72 and beats the organizers' baseline by 3.2 points with a model that runs on a free GPU. The largest gains occur where the unaided model fails most; Georgian rises from 5.61 to 68.02."),
  P("**Model or prompt?** Rows 0 and 1 differ in two ways, the model and the prompt. Running the organizers' exact system and user prompt on our model (row 1-org, Table 1) changes only the model: it scores 36.57, below our prompt v2, with a zero rate of 0.590. With the same prompt, gpt-oss scores 70.53 and Qwen-7B 36.57, so the gap comes mainly from the model, not the prompt (the exact language string and decoding settings of their run are not published). When both systems pass the gate their outputs score similarly (the score divided by the pass rate is about 88 for row 0 and 89 for row 1); the small model simply fails to locate the expression far more often. The general instruction to remove *all* multiword expressions makes Qwen reorder or trim other words and keep the idiom; it only helps where v2 failed worst (KA 5.61 → 20.64, SV 34.65 → 48.91)."),
  P("**Lexicon.** The lexicon finds a known expression in only 15% of dev sentences, because only 13.7% of dev expressions occur in the train split, and scores 14.14. Memorising expressions does not transfer to unseen ones, and the test set has up to 50% unseen expressions."),
  ...FIGURE("fig_m1_systems.png", COL_W, "**Figure 2:** M1 systems on one axis (dev macro). Blue: our real system; green: the dev-only upper bound."),
);
W(...FIGURE("fig_hint_ablation_lang.png", TEXT_W - 300, "**Figure 3:** Per-language dev scores of the organizers' baseline and the hint ablation. The gold hint is above the baseline in every language; the predicted hint is above it in 9 of 13 (all except LV, PT, SL, SV)."));
C(H2("5.2  Idiom finder"),
  P("Table 5 compares four ways of finding the expression, all scored with the same span metrics. Prompting the generator to name the expression (prompt v3) almost always returns *some* span (94.5% located) but rarely the right one: span F1 31.7 zero-shot and 35.5 with three solved examples. On French it named the gold expression exactly in only 2 of 19 sentences. The trained tagger reaches span F1 75.25 ± 0.18 over three seeds (75.29, 75.05, 75.40) with 53.5% exact matches, so the result does not depend on a lucky initialisation (Figure 4)."),
  ...TBL(["Finder", "Span F1", "Exact", "Notes"],
    [["Lexicon of train expressions", "21.19", "14.31", "coverage 14.95%"], ["Prompted Qwen-7B, 0-shot (v3)", "31.70", "18.81", "located 94.5%"],
     ["Prompted Qwen-7B, 3-shot (v3)", "35.53", "19.43", "located 94.6%"], ["**XLM-R tagger, seeds 11/22/33**", "**75.25 ± 0.18**", "**53.54**", "3 seeds"]],
    [1650, 1000, 650, 1065], "**Table 5:** Idiom finders on dev (macro over 13 languages).", { leftCols: [3] }),
  ...FIGURE("fig_finders.png", COL_W, "**Figure 4:** Span F1 of the four finders (dev macro); the error bar is the standard deviation over three seeds."),
  P("Per language (Table 6), the tagger is strongest on Slovene, Polish and Ukrainian (85 to 87) and weakest on Japanese (61.3 F1, 24% exact), where the text has no spaces and subwords run into verb endings; Portuguese, Hebrew and Persian follow at 68 to 69. The lexicon only works where many dev expressions recur in training (Georgian: 11 of 30 seen, F1 65.2)."),
  ...TBL(["Lang", "Tagger F1", "Exact", "Lexicon", "LLM 0-sh", "LLM 3-sh"],
    [["FR", "70.27", "57.89", "4.88", "20.45", "22.47"], ["KA", "77.37", "56.67", "65.22", "17.74", "18.18"], ["EL", "77.92", "55.17", "17.98", "27.88", "32.91"],
     ["HE", "69.03", "57.14", "25.00", "25.93", "29.41"], ["JA", "61.29", "24.00", "6.61", "26.27", "40.71"], ["LV", "78.12", "57.14", "11.76", "16.44", "26.39"],
     ["FA", "69.33", "45.00", "31.82", "32.94", "43.68"], ["PL", "86.96", "60.00", "0.00", "50.00", "56.25"], ["PT", "68.25", "55.17", "34.21", "38.76", "44.44"],
     ["RO", "73.04", "55.56", "26.47", "35.38", "31.43"], ["SL", "87.25", "60.00", "0.00", "46.27", "52.24"], ["SV", "75.00", "46.15", "31.25", "36.00", "16.95"],
     ["UK", "84.89", "59.26", "20.25", "38.02", "46.88"]],
    [600, 800, 650, 750, 780, 785], "**Table 6:** Per-language span F1 on dev (tagger: seed 11, with its exact-match rate).", {}),
  H2("5.3  Prompt development and prompting (M1, M2)"),
  ...FIGURE("fig_prompt_dev_fr.png", COL_W, "**Figure 5:** M1 prompt development on French dev (19 sentences); the dashed line is the organizers' baseline on the same sentences."),
  P("Figure 5 shows how the M1 prompt was chosen. Prompt v1 copied 18 of 19 French sentences (4.93): most French expressions are nominal and look literal (*familles nobles*, *régimes politiques*), so the model found nothing idiomatic. Prompt v2 raised French to 53.39 and gave 44.63 on all languages. The retry never fired with v2, which never returned a copy. Prompt v3 lowered the score (34.63 on French, 38.19 on all languages) because the model named the wrong words and then rewrote them; a retry keyed on the model's own wrong expression lowered it further (29.45), and three examples brought it back only to v2's level (44.13 on all languages). These prompts were compared on 19 French sentences, so the choice of v2 carries a small selection effect."),
  ...TBL(["Row", "Prompt (Qwen-7B)", "Score", "Zero"],
    [["1", "0-shot, no hint (M1)", "44.63", "0.502"], ["2", "1-shot, no hint", "40.45", "0.554"], ["2a", "3-shot, no hint", "36.69", "0.596"],
     ["2b", "5-shot, no hint", "31.71", "0.649"], ["3a", "0-shot + hint", "70.29", "0.238"], ["3", "1-shot + hint", "73.41", "0.205"],
     ["3b", "3-shot + hint", "72.76", "0.213"], ["3c", "1-shot + hint, target-language instruction", "66.50", "0.273"],
     ["3d", "1-shot + hint + retry", "**76.02**", "**0.177**"]],
    [500, 2600, 700, 565], "**Table 7:** M2 prompting ablation (dev macro; examples chosen with seed 4417). Over example seeds 11/22/33, 1-shot + hint scores 71.84 ± 0.13 and 3-shot + hint 71.47 ± 1.09.", { leftCols: [1], midrules: [4] }),
  P("Table 7 gives M2's ablation. Without a hint, every additional group of examples lowers the score (44.63 → 40.45 → 36.69 → 31.71): the examples show minimal edits of *other* expressions and do not help the model locate the one in the input. With the hint the picture reverses: one example adds 3.1 points over the 0-shot hinted prompt (73.41 vs. 70.29), three examples add slightly less, and the retry raises the one-shot hinted prompt to the best single run, 76.02. The seed-4417 results are above the means over three other example seeds (71.84 ± 0.13 for one example, 71.47 ± 1.09 for three), so part of the gain is example selection on dev. Instructions in the target language were worse overall (66.50); they helped French and Latvian but cost much on Georgian, Persian, Hebrew and Greek, and we cannot separate the effect of the instruction language from the quality of the unverified translations. M1's row 3 (0-shot + hint + retry, 73.72) and M2's row 3a (0-shot + hint, 70.29) differ in the retry step, which is consistent with the retry gain M2 measured at one shot (+2.61)."),
);
W(...TBL(["Lang", "0", "1", "1-org", "3 (M1)", "4", "M2 2", "M2 3a", "M2 3", "M2 3c", "M2 3d", "M3", "M4 6", "M4 7", "M4 8"],
  [["FR", "62.32", "53.39", "24.32", "69.78", "90.43", "19.38", "69.78", "65.18", "69.83", "70.20", "65.92", "70.29", "70.29", "70.37"],
   ["KA", "65.93", "5.61", "20.64", "68.02", "92.11", "18.75", "52.83", "70.40", "44.29", "79.74", "60.81", "77.65", "80.77", "81.25"],
   ["EL", "73.88", "47.70", "35.38", "75.90", "86.16", "47.26", "75.90", "76.09", "60.56", "76.09", "75.32", "76.07", "77.07", "75.38"],
   ["HE", "57.03", "35.08", "20.57", "64.76", "87.32", "25.30", "54.90", "64.91", "47.46", "71.81", "60.11", "66.51", "67.97", "68.09"],
   ["JA", "49.53", "57.06", "42.94", "62.24", "81.50", "51.44", "58.34", "62.89", "62.20", "66.43", "67.09", "66.37", "66.37", "66.77"],
   ["LV", "77.17", "41.73", "40.51", "76.30", "93.27", "38.99", "66.57", "76.18", "76.62", "79.71", "75.40", "80.01", "80.01", "76.91"],
   ["FA", "69.92", "42.74", "35.20", "69.94", "87.92", "35.01", "70.00", "70.29", "48.41", "65.41", "59.39", "68.41", "68.41", "61.13"],
   ["PL", "69.18", "46.73", "35.38", "85.95", "85.96", "47.19", "79.68", "79.69", "79.37", "85.89", "85.25", "83.27", "85.34", "85.93"],
   ["PT", "77.69", "44.49", "41.72", "75.44", "95.48", "44.69", "75.44", "84.86", "75.37", "78.33", "69.48", "80.60", "78.30", "75.20"],
   ["RO", "66.24", "41.17", "30.75", "70.36", "95.54", "34.83", "66.90", "60.40", "59.96", "71.25", "69.65", "71.30", "71.30", "72.59"],
   ["SL", "89.14", "73.84", "46.59", "81.96", "93.47", "59.28", "85.66", "81.70", "81.14", "81.70", "71.45", "81.39", "81.39", "82.24"],
   ["SV", "76.84", "34.65", "48.91", "66.46", "95.00", "57.22", "66.46", "73.25", "70.73", "73.25", "66.59", "73.37", "73.37", "73.42"],
   ["UK", "82.06", "56.02", "52.55", "91.22", "92.13", "46.47", "91.26", "88.44", "88.60", "88.44", "91.34", "87.89", "87.89", "91.83"],
   ["**Macro**", "**70.53**", "**44.63**", "**36.57**", "**73.72**", "**90.48**", "**40.45**", "**70.29**", "**73.41**", "**66.50**", "**76.02**", "**70.60**", "**75.63**", "**76.04**", "**75.47**"]],
  [640, 600, 600, 600, 610, 600, 600, 610, 600, 600, 610, 600, 600, 600, 600],
  "**Table 8:** Per-language dev scores of all main rows. Columns 0–4 are M1 (Table 4); M2 rows as in Table 7; M3 is the hint-trained adapter with hint and retry (mean of seeds 12 and 22); M4 rows 6–8 are means over seeds 11/22/33.", { size: 15, midrules: [13] }));
C(H2("5.4  Fine-tuning (M3)"),
  ...TBL(["System", "Mean", "Runs (seeds)", "Zero"],
    [["No hint, original adapters", "41.19", "42.92 / 39.90 / 40.76 (11/22/33)", "0.547"],
     ["No hint, fixed adapters", "42.45", "44.59 / 40.26 / 42.49 (11/22/33)", "0.534"],
     ["No-hint adapters + hint + retry", "67.01 ± 1.42", "67.80 / 65.37 / 67.87 (11/22/33)", "0.152"],
     ["**Hint-trained + hint + retry**", "**70.60 ± 0.18**", "70.73 / 70.47 (12/22)", "0.242"],
     ["Hint-trained + hint + retry + 1-shot", "70.08", "69.54 / 70.61 (12/22)", "0.248"]],
    [1500, 850, 1450, 565], "**Table 9:** M3 QLoRA fine-tuning (dev macro). Zero rates are means over the listed seeds.", { leftCols: [2] }),
  P("Without a hint the adapters stay at 41 to 42 points, at the level of zero-shot prompting (Table 9). Adding the predicted hint and the retry at inference lifts the no-hint adapters to 67.01, and training with the gold hint in the prompt lifts the system to 70.60 ± 0.18, the best M3 result. It remains below M1's predicted-hint run (73.72) and M2's best (76.02), so with 1,286 training sentences fine-tuning did not beat prompting. Three defects limit this comparison and are reported as such: the prompt template kept a literal `{lang}` placeholder, so the model never saw the language name; training used gold hints while evaluation used predicted ones; and the 256-token limit dropped 425 of the 1,286 training rows. The final estimate rests on two seeds because seed 33 failed twice due to GPU contention."),
  H2("5.5  Verification, repair and selection (M4)"),
  ...TBL(["Row", "System", "Score", "Zero", "Entropy"],
    [["3d", "M2 1-shot + hint + retry (ref.)", "76.02", "0.177", "–"], ["6", "Filter (best of 8)", "75.63 ± 0.65", "0.181", "3.720"],
     ["7", "Filter + repair", "**76.04 ± 0.56**", "0.177", "3.722"], ["8", "+ reranker + diversity", "75.47 ± 0.38", "0.189", "3.704"]],
    [420, 1800, 1000, 520, 625], "**Table 10:** M4 selection (dev macro, mean ± sd over seeds 11/22/33). Entropy is the diversity of changed words; the minimal and creative references reach 3.817 and 4.300 (seed 11).", { leftCols: [1] }),
  P("Selecting from eight candidates with the filter gives 75.63, and one repair round raises it to 76.04 ± 0.56 (Table 10). The difference to M2's single run (0.02) is far inside the seed standard deviation, so we do not claim that selection improves on prompting. The reranker lowers the mean (75.47) and raises the zero rate: it helps Georgian, Ukrainian, Polish, Slovene and Romanian but costs 7.28 points on Persian and about 3 on Portuguese and Latvian, consistent with a meaning-and-fluency score that prefers a bland literal rewrite. Output diversity (≈3.72) matches the minimal references and stays well below the creative ones. For seed 11, 95.5% of sentences have at least one valid candidate, 97.2% after repair."),
  H2("5.6  Consolidated comparison and test results"),
  ...FIGURE("fig_team_systems.png", COL_W, "**Figure 6:** The main system of each member and the reference rows on one axis (dev macro)."),
  P("Figure 6 places the members' best systems on one axis. Every system that receives the finder's expression scores above the organizers' baseline, although M3 is only 0.07 points above it; the systems that use the hint with a prompt cluster at 74 to 76; and the gold hint shows 14 points of remaining headroom that a better finder could recover."),
  P("**Official test and leaderboard.** The blind test set (`test.blind.json`, about 100 sentences per language, including English and Italian) is released in early January 2027, with evaluation from 10 to 31 January, after the course deadline of 12 December 2026. We therefore cannot report a leaderboard result in this version. The team is registered for the task (expression-of-interest form and participants' mailing list; screenshots in `proof/`). The test-time path is ready and uses no gold information: `find_spans.py --train-on all --predict-split test.blind` writes the finder's test spans, the generator reads them with `--hint pred`, and `run_zero_shot.py` refuses the gold hint on any sentence without a gold span. Table 11 reports development and test separately and will be completed with the official result."),
  ...TBL(["System", "Dev (ours)", "Test (official)"],
    [["Organizers' baseline", "70.53", "to be released"], ["M1: predicted hint + retry", "73.72", "pending (Jan. 2027)"],
     ["M2: 1-shot + hint + retry", "76.02", "pending (Jan. 2027)"], ["M4: filter + repair", "76.04 ± 0.56", "pending (Jan. 2027)"]],
    [1900, 1100, 1365], "**Table 11:** Development and test results, reported separately. No test labels were used at any point.", { leftCols: [] }),
);

// ---------------- 6 Analysis ----------------
C(H1("6  Analysis and Discussion"),
  H2("6.1  Where the hinted system fails"),
  P("We categorise every dev sentence of row 3 automatically (`scripts/export_error_analysis.py`). The finder's span is exact for 157 sentences, partial for 107 and misses the gold expression entirely for 51. Row 3 passes the gate on 252 of 315 sentences (row 1: 155, row 4: 308). Of the 63 failures, **47** are finder misses (the generator dutifully changed the wrong words), **15** are partial spans where the generator changed only the part that was not the expression, and only **1** is a generator error, in which the finder was right and the generator kept every word (Figure 7). By type, nominal expressions account for most finder misses (27 of 135 NID, 20%), because they look literal; adjectival expressions are missed at the highest rate (8 of 29, 28%) and verbal ones least (12 of 151, 8%). Georgian accounts for 6 of the 15 partial spans: its verbal expressions often span several inflected words."),
);
W(...FIGURE("fig_row3_errors.png", TEXT_W - 300, "**Figure 7:** Outcome of row 3 (predicted hint) per language. Almost all remaining failures are finder errors; the generator alone fails once."));
C(P("Table 12 shows typical cases from French. A partial or wrong span can still pass the gate by changing other words of the expression, and a correct span can still lose the meaning."),
  ...TBL(["Gold / predicted", "Row 3 output (excerpt)", "Gate, issue"],
    [["*familles nobles* / exact", "issus des familles **aisées** de la ville", "pass; 'noble' became 'wealthy': meaning lost"],
     ["*tenter … chance* / exact", "pour venir **essayer** sa chance", "pass; same idiom in another form"],
     ["*Académie militaire* / *militaire*", "à l'Académie **d'ingénierie**", "pass; partial span, meaning changed"],
     ["*remporte … course* / *record personnel*", "(son **meilleur temps** et le record…)", "zero; finder chose other words"],
     ["*étudiants universitaires scientifiques* / *fédérative*", "Association nationale des étudiants…", "zero; finder miss, deletes another word"]],
    [1500, 1650, 1215], "**Table 12:** Examples from French dev (row 3). Bold marks the change made by the generator.", { size: 15, leftCols: [1, 2] }),
  H2("6.2  The metric versus meaning"),
  P("Because the gate needs only one changed word and BERTScore barely penalises a wrong synonym, the automatic score can be high for outputs that lose the idiom's meaning. We rated 20 row-3 outputs (seeded, covering every language and error category) on the organizers' manual scale. No team member reads these languages, so the rating was done by an LLM and is reported as an **LLM-assisted judgement, not a manual evaluation**. 14 of the 20 outputs pass the gate, but only **4 of 20** keep the idiom's meaning (idiom score ≥ 2), and 10 of the 14 gate passes lose it; the mean judged score is 30.4 out of 100, against 64.02 for the automatic score of the same 20 outputs (73.72 on all dev sentences; the sample over-represents failures, with 6 gate zeros in 20). Once an output passes the gate, its automatic score lies between 67 and 99 whatever its judged quality: a garbled Latvian output scores 96.5 automatically and 8.3 when judged. The errors were: idiom kept (7: finder chose other words 5, generator 1, gate false positive 1), meaning shift (5), garbled output (3), the same idiom in another form (2) and good paraphrases (3). M2's judged sample of its best run gives a similar picture (4 acceptable of 20; 8 changed the wrong words, 5 lost meaning). The gate also has loopholes: an inflected form of the same idiom passes, and so does a token that only lost its punctuation."),
  H2("6.3  Other components"),
  P("**M2.** The best run has 55 zero-scored outputs: in 44 the finder found no word of the expression, in 11 only part of it; nine outputs mix in a foreign script, one Georgian output is cut off at the token limit and two are copies. **M3.** Seeds 12 and 22 have 76 and 77 zeros, of which 19 and 12 are exact copies of the input; the remaining zeros were not attributed to causes. **M4.** The verifier can check only the predicted expression: when the finder points to the wrong words, a candidate passes the verifier while a reader still sees the idiom, and a correct rewrite of the real idiom can be discarded. All three analyses lead back to the finder."),
  H2("6.4  Limitations"),
  ...BUL([
    "All scores are on a development split of 13 to 30 sentences per language, and several configurations (prompt v2, M2's example seed and retry) were selected on it, so test scores are expected to be lower. English and Italian, which have no training data, are not evaluated.",
    "Only 13.7% of dev expressions occur in the train split, but the test set may contain up to 50% seen expressions; the relative value of the lexicon and of fine-tuning may differ there.",
    "There is no native-speaker evaluation; the meaning judgements are LLM-assisted, and M2's translated instructions were not checked by native speakers.",
    "The generator is a 7B model in 4-bit; 4-bit greedy decoding is not bit-exact across sessions (one French rerun moved from 34.44 to 34.63). M1's generator rows are single deterministic runs; seeds are reported for the finder, M2, M3 and M4.",
    "M3's results carry the defects listed in Section 5.4, and M4's seeds 22 and 33 logged fewer diagnostics than seed 11.",
  ], 21),
);

// ---------------- 7 Conclusion ----------------
C(H1("7  Conclusion and Future Work"),
  P("For idiom paraphrasing with an open 7B model, knowing *which words* form the expression matters more than how the model is prompted, fine-tuned or how its outputs are selected. A trained multilingual tagger finds the expression far better than prompting or a lexicon, and its prediction as a one-line hint turns a 44.63-point zero-shot model into a 73.72-point system that beats the organizers' gpt-oss baseline; prompting with one example and a retry adds 2.3 points, while fine-tuning and candidate selection do not improve on it. The organizers' own prompt does not help our model, which confirms that the baseline's advantage lies in the model. The automatic metric, however, rewards one-word substitutions that change the meaning."),
  P("Future work: train the finder on the PARSEME 2.0 identification corpus (about 140,000 annotated MWEs, allowed by the organizers), especially for Japanese and Persian, and try `xlm-roberta-large`; combine the finder with M2's prompt and M4's repair at equal candidate counts; repair M3's prompt template and train with predicted hints; obtain a native-speaker evaluation; and run the frozen system on the blind test set in January 2027."),
);

// ---------------- 8 Ethics + AI ----------------
C(H1("8  Ethics, Limitations and AI-Tool Declaration"),
  P("**Data and models.** We use only the organizers' released data, whose sentences come mainly from the PARSEME 2.0 corpus with per-language licences; the `par-parseme` folder itself contains no licence file. All models are open-weight and run locally, as the organizers request; no commercial API was used for any system. We never used test labels; the gold expression is used only for training and as a labelled development upper bound, and the code refuses it on unlabelled data."),
  P("**Risks.** Paraphrases can silently change the meaning of a sentence (Section 6.2), so outputs should not be used without review in settings where meaning matters, such as legal or medical text. Errors are not uniform across languages: Japanese, Hebrew and Persian are served worst. Reported meaning judgements come from an LLM, not from native speakers."),
  P("**AI-assistant use.** AI assistants were used throughout the project under the members' supervision. They wrote most of the code from the members' specifications, suggested hyperparameter values and experiment settings, helped write tests and checks of the code (for example, the check that our retry rule agrees with the official gate), and helped reword the prompts. Each member discussed these suggestions and the resulting outputs, chose which recommendations to adopt and which to reject, decided the system design and the models, ran all experiments, inspected the outputs and drew the conclusions reported in this paper. Each member reviewed, ran and checked the code of their own part and is responsible for it. Tools: M1, Claude Code (Claude Opus 5.5); M2, Claude (Claude Sonnet 5.5); M3, the Sisyphus/OpenCode agent (`opencode/hy4-flash-free`); M4, the OpenCode agent (`opencode/big-pickle`). In addition, an LLM was used as an instrument inside two experiments, and both uses are reported with their results: as the judge of the 20-sentence meaning check (Section 6.2) and to translate the instructions of M2's row 3c (Section 3.3)."),
);

// ---------------- References ----------------
const refs = [
  "Jaime G. Carbonell and Jade Goldstein. 1998. The use of MMR, diversity-based reranking for reordering documents and producing summaries. In *Proceedings of the ACM SIGIR Conference on Research and Development in Information Retrieval (SIGIR '98)*, pages 335–336, Melbourne, Australia. ACM.",
  "Alexis Conneau, Kartikay Khandelwal, Naman Goyal, Vishrav Chaudhary, Guillaume Wenzek, Francisco Guzmán, Edouard Grave, Myle Ott, Luke Zettlemoyer, and Veselin Stoyanov. 2020. Unsupervised cross-lingual representation learning at scale. In *Proceedings of the 58th Annual Meeting of the Association for Computational Linguistics*, pages 8440–8451, Online. Association for Computational Linguistics.",
  "Tim Dettmers, Artidoro Pagnoni, Ari Holtzman, and Luke Zettlemoyer. 2023. QLoRA: Efficient finetuning of quantized LLMs. In *Advances in Neural Information Processing Systems 36 (NeurIPS 2023)*.",
  "Fangxiaoyu Feng, Yinfei Yang, Daniel Cer, Naveen Arivazhagan, and Wei Wang. 2022. Language-agnostic BERT sentence embedding. In *Proceedings of the 60th Annual Meeting of the Association for Computational Linguistics (Volume 1: Long Papers)*, pages 878–891, Dublin, Ireland. Association for Computational Linguistics.",
  "Edward J. Hu, Yelong Shen, Phillip Wallis, Zeyuan Allen-Zhu, Yuanzhi Li, Shean Wang, Lu Wang, and Weizhu Chen. 2022. LoRA: Low-rank adaptation of large language models. In *International Conference on Learning Representations (ICLR 2022)*.",
  "OpenAI. 2025. gpt-oss-120b & gpt-oss-20b model card. *arXiv:2508.10925*.",
  "RACAI. mwe_baseline: Baseline script for detecting MWEs with LLMs. GitHub repository, https://github.com/racai-ai/mwe_baseline (accessed December 2026).",
  "Manon Scholivet, Agata Savary, Carlos Ramisch, Eric Bilinski, Takuya Nakamura, Maria Mitrofan, and Vasile Pais. 2026. Edition 2.0 of the PARSEME shared task on multilingual identification and paraphrasing of multiword expressions. In *Proceedings of the 22nd Workshop on Multiword Expressions (MWE 2026)*, pages 254–275, Rabat, Morocco. Association for Computational Linguistics.",
  "An Yang, Baosong Yang, Beichen Zhang, Binyuan Hui, et al. (Qwen). 2024. Qwen2.5 technical report. *arXiv:2412.15115*.",
  "Tianyi Zhang, Varsha Kishore, Felix Wu, Kilian Q. Weinberger, and Yoav Artzi. 2020. BERTScore: Evaluating text generation with BERT. In *International Conference on Learning Representations (ICLR 2020)*.",
];

// ---------------- Appendices ----------------
C(H1("A  Author Contribution Statement"),
  P("Contributions are experiments for model building, as the course requires; the shared repository structure and evaluation harness are infrastructure and are not listed as anyone's contribution. Every member also wrote the paper section and error analysis of their component."),
);
W(...TBL(["Member", "Code and experiments owned", "Rows"],
  [["M1: Maryam Ibrahim", "Baselines: zero-shot Qwen2.5-7B with prompt variants v1–v3 and the organizers'-prompt control, lexicon baseline; idiom finder: prompted (v3, zero- and 3-shot) and fine-tuned XLM-R token tagger with 3 seeds; hint ablation (none, predicted, gold). Re-scoring of the organizers' baseline (reported, not a contribution).", "1, 1-org, c, 3, 4"],
   ["M2: Judy Elnaggar", "Prompted generator: number of examples (0–5), predicted-expression hint, instruction language, retry, example seeds.", "2, 2a, 2b, 3, 3a–3d"],
   ["M3: Mohamed Ghonien", "Hint-conditioned QLoRA fine-tuning (`src/finetune.py`, `scripts/eval_m3.py`, `src/m3_shots.py`); ablations: no hint, fixed truncation, hint + retry, hint-trained, 1-shot.", "5"],
   ["M4: Asmaa Mahmoud", "Candidate generation, finder-based filter, repair loop, LaBSE/fluency reranker and diversity-aware selection.", "6, 7, 8"]],
  [1500, 6370, 1200], "**Table 13:** Author contributions (also in the repository README).", { leftCols: [1], size: 17 }));
W(H1("B  Prompts"),
  P("**M1 prompt v1** (zero-shot):", { after: 30 }),
  ...CODE(["The following {lang} sentence contains exactly one idiomatic", "expression. Rewrite the sentence in {lang} so that the idiom is", "replaced by a literal, non-idiomatic wording with the same meaning.", "Keep the rest of the sentence unchanged. Output only the rewritten", "sentence.", "", "Sentence: {text}"]),
  P("**M1 prompt v2** (rows 1, 3, 4; also M2's base instruction):", { after: 30 }),
  ...CODE(["The following {lang} sentence contains exactly one idiomatic", "multiword expression: a fixed combination of words used as a unit.", "It can be verbal (like \"kick the bucket\"), nominal (like \"red", "tape\" or \"high school\") or adjectival, and it may look literal.", "Rewrite the sentence in {lang} so that this expression no longer", "occurs: replace its words with different words that keep the same", "meaning. Do not reuse the words of the expression. Keep the rest of", "the sentence as it is. Output only the rewritten sentence, with no", "explanation.", "", "Sentence: {text}"]),
  P("**Hint line** (rows 3, 4, M2 3–3d, M3, M4), appended to the question:", { after: 30 }),
  ...CODE(["The multiword expression to replace is: \"{hint}\""]),
  P("**M1 prompt v3** (prompted finder):", { after: 30 }),
  ...CODE(["The following {lang} sentence contains exactly one multiword", "expression: a fixed combination of words that works as a unit. It", "can be verbal (like \"take place\" or \"make a decision\"), nominal", "(like \"red tape\", \"high school\" or \"stepfather\") or adjectival", "(like \"full-time\"). It often looks literal.", "Step 1: find the expression and copy its words exactly as they", "appear in the sentence.", "Step 2: rewrite the sentence in {lang} so that the expression no", "longer occurs: replace or remove at least its main word with a", "paraphrase that keeps the meaning. Change nothing else: keep names,", "titles, numbers, dates and all other words exactly as they are.", "Answer in exactly two lines:", "EXPRESSION: <the expression>", "SENTENCE: <the rewritten sentence>", "", "Sentence: {text}"]),
  P("**Retry messages** (v2; with a hint, the second one):", { after: 30 }),
  ...CODE(["Your sentence is identical to the original, so the multiword", "expression is still there. Find the expression and rewrite the", "sentence again, replacing the words of the expression with other", "{lang} words that keep the meaning. Output only the rewritten", "sentence.", "", "Your sentence still contains every word of \"{expr}\", so the", "expression is still there. Rewrite the sentence again so that at", "least the main word of \"{expr}\" is replaced by other {lang} words", "that keep the meaning. Keep everything else unchanged. Output only", "the rewritten sentence."]),
  P("**Organizers' prompt** (row 1-org; RACAI `mwe_baseline` templates, verbatim, LANG filled in). System message:", { after: 30 }),
  ...CODE(["You are a linguist specialized in identifying and working with", "multiword expressions. Multiword expressions are idiosyncratic", "interpretations that cross word boundaries. Named entities are not", "multiword expressions."]),
  P("User message:", { after: 30 }),
  ...CODE(["Rephrase the following sentence in the {lang} language to remove", "multiword expressions. Keep the same meaning without multiword", "expressions. Preserve as many words as possible. Do not provide", "explanations. Respond only with the rephrased sentence. SENTENCE", "```{text}```"]),
  P("**Few-shot format (M2).** Each example is an earlier user turn (`Sentence: …` plus its hint line, when hints are used) followed by an assistant turn with the minimal reference paraphrase. **Target-language instructions (M2 row 3c)** are LLM translations of prompt v2, stored in `configs/prompts/v2_target.json`. **M3** uses prompt v2's instruction as the system message and `Sentence: {text}` plus the hint line as the user turn; the literal `{lang}` was not substituted (Section 5.4). **M4** reuses M2's best prompt and retry message."),
  H1("C  Reproducibility"),
  P("The repository README gives detailed instructions; `bash run_all.sh --smoke` runs an end-to-end check without a GPU in a few minutes, and `bash run_all.sh` reproduces the main rows. Pinned revisions are listed below. Libraries: PyTorch 2.11.0, Transformers 5.20.2, bitsandbytes 0.50.2, Accelerate 1.15.0, bert-score 0.3.13, spaCy 3.8.16 (`requirements.txt`, `results/pip_freeze.txt`). Seeds: dev split 4417; trained or sampled runs 11, 22, 33. Main commands:"),
  ...CODE(["Qwen/Qwen2.5-7B-Instruct          a09a35458c702b33eeacc393d103063234e8bc28", "xlm-roberta-base                  e73636d4f797dec63c3081bb6ed5c7b0bb3f2089", "sentence-transformers/LaBSE       836121a0533e5664b21c7aacc5d22951f2b8b25b", "bert-base-multilingual-cased      3f076fdb1ab68d5b2880cb87a0886f315b8146f8", "diversutils (estevelouis/WG4)     fe5936a"], 15),
  ...CODE(["python scripts/get_data.py && python scripts/make_dev_split.py", "python scripts/make_dev_gold.py", "python scripts/find_spans.py --name xlmr_base", "python scripts/run_zero_shot.py --variant 2_zs_prompt_v2 --prompt v2", "python scripts/run_zero_shot.py --variant 3_v2_predhint --prompt v2 \\", "    --retry --hint pred --hint-dir results/spans/xlmr_base", "python scripts/run_zero_shot.py --variant 8_v2_goldhint --prompt v2 \\", "    --retry --hint gold", "python scripts/run_zero_shot.py --variant 9_zs_org_prompt --prompt org", "python scripts/lexicon_baseline.py", "python scripts/run_zero_shot.py --variant m2_fs1_hint_retry --prompt v2 \\", "    --hint pred --hint-dir results/spans/xlmr_base --shots 1 --retry", "python scripts/score_dev.py --variant <variant>", "python paper/figures/make_figures.py"], 14),
);

// ---------------- Appendix D: demo and deployment ----------------
C(H1("D  Demo and Deployment (IdiomClear)"),
  P("**What the demo does.** IdiomClear is a demo built on precomputed dev predictions of our systems only; it runs no live model inference and needs no GPU. A user picks a language and an example sentence, and the app shows the idiom hint, the paraphrase, the gate status, the source system and the latency."),
  P("**Variants.** The default is the best bundled M3 run, `m3_pooled_hint_s12_hint_retry` (about 70.6 dev); `0_organizer_baseline` is bundled as a reference. M2's best run (`m2_fs1_hint_retry`, 76.02) is not bundled in `results/preds`, so it cannot be shown in the demo."),
  P("**Interface.** A result card instead of raw JSON, a pipeline strip, a model on/off control for the failure test with a fallback banner, request, cache-hit and p95-latency counters, an advanced raw-JSON view, a translate-to-English link, a copy button and a recommended/advanced variant selector."),
  P("**Local deployment.** `python -m uvicorn demo.api.main:app --host 127.0.0.1 --port 8000` starts a FastAPI service with an embedded UI. The demo code is copied from the Space into `demo/`."),
  P("**Cloud deployment.** Hugging Face Space `12412mohamed/idiomclear_demo` (Gradio SDK, free ZeroGPU hardware), confirmed live by the team. A no-op `@spaces.GPU` function satisfies the ZeroGPU detection; no GPU inference happens. An earlier attempt to mount the Gradio app inside FastAPI failed with a port-binding error (Errno 98, port 7861) and was replaced by a plain `demo.launch()`."),
  P("**Load and failure tests.** An earlier Locust test of the local FastAPI `/paraphrase` endpoint (60 users, 856 requests, 0 failures, p95 13 ms) ran on a member's machine; its files are not in the repository. On the public Space, a stepped Locust test sustained 20 concurrent users with 0% errors and a p95 latency of about 330 to 380 ms; at 25 users, 25% of requests were refused with HTTP 429 by the hosting platform's rate limit. With the model switched off, 5 of 5 requests still returned the stored result with a warning. Scripts, raw data, graphs, costs and the business plan are in `proof/bonus/` (`design_document.pdf`)."),
);

C(H1("References"), ...refs.map((r) => new Paragraph({ children: runs(r, { size: 18 }), alignment: AlignmentType.LEFT,
  spacing: { after: 70, line: 230 }, indent: { left: 220, hanging: 220 } })));

// ======================================================================================
//                                      ASSEMBLY
// ======================================================================================
const pageProps = (cols) => ({
  page: { size: { width: PAGE_W, height: PAGE_H }, margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN } },
  column: cols === 2 ? { count: 2, space: GAP, equalWidth: true } : { count: 1 },
});
const sections = [{ properties: { ...pageProps(1) }, children: title }];
let cur = [];
const flush = () => { if (cur.length) { sections.push({ properties: { type: SectionType.CONTINUOUS, ...pageProps(2) }, children: cur }); cur = []; } };
for (const b of body) {
  if (b && b.wide) { flush(); sections.push({ properties: { type: SectionType.CONTINUOUS, ...pageProps(1) }, children: b.wide }); }
  else cur.push(b);
}
flush();

const doc = new Document({
  creator: "TransformersPrime", title: "TransformersPrime at SemEval-2027 Task 4",
  styles: { default: { document: { run: { font: FONT, size: 22 } } } },
  numbering: { config: [{ reference: "bul", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
    style: { paragraph: { indent: { left: 280, hanging: 200 } } } }] }] },
  sections,
});
const out = path.join(HERE, "paper.docx");
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(out, buf); console.log("wrote", out, buf.length, "bytes,", sections.length, "sections"); });
