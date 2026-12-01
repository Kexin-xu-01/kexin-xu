#!/usr/bin/env node
/* test_cv_app.js — checks the CV page's logic without a browser and without the API.
 *
 * Owner: C.  cargo: node scripts/test_cv_app.js
 *
 * What cannot be tested here: the API call itself (it needs the user's key) and the PDF worker
 * (it needs a browser). What can, and must, be tested: that the prompt carries the rules, that
 * private data cannot slip through, that a parsed CV becomes exactly the graph the existing page
 * draws, and that the YAML offered for download is YAML.
 */
"use strict";

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const core = require(path.join(ROOT, "assets/js/cv-core.js"));
const siteData = JSON.parse(fs.readFileSync(path.join(ROOT, "build/site-data.json"), "utf8"));
const graphJson = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/graph/graph.json"), "utf8"));

let checks = 0;
let failures = 0;
function check(name, ok, detail) {
  checks += 1;
  if (ok) console.log("  ok   " + name);
  else { failures += 1; console.log("  FAIL " + name + (detail ? " — " + detail : "")); }
}

const vocabulary = siteData.skills.map((s) => ({ id: s.id, label: s.label, category: s.category, what: s.what }));

/* ---------- 1. the prompt ---------- */
console.log("prompt");
const prompt = core.buildPrompt(vocabulary);
check("the user's rules are in the prompt: no invention", /Never invent/i.test(prompt));
check("...missing facts become null and a gap", /null/.test(prompt) && /gaps/.test(prompt));
check("...private data is named", /phone/i.test(prompt) && /date of birth/i.test(prompt) && /referee/i.test(prompt));
check("...the closed vocabulary is listed", vocabulary.every((s) => prompt.includes(s.id)));
check("...JSON only", /JSON only/i.test(prompt));
check("...the evidence sentence is per link, not per project", /evidence/.test(prompt) && /how that skill was used/i.test(prompt));

const messages = core.buildMessages("x".repeat(100000), vocabulary);
check("two messages, system then user", messages.length === 2 && messages[0].role === "system" && messages[1].role === "user");
check("a huge CV is truncated before it is sent", messages[1].content.length < 26000, messages[1].content.length);
check("the CV is marked so the model cannot mistake it for instructions", /<CV>[\s\S]*<\/CV>/.test(messages[1].content));

/* ---------- 2. reading the model's answer ---------- */
console.log("answer");
check("fenced JSON is read", core.parseModelJson('```json\n{"a":1}\n```').a === 1);
check("a sentence before the JSON is tolerated", core.parseModelJson('Here you go:\n{"a":2}').a === 2);
check("no JSON is an error, not a crash later", (() => {
  try { core.parseModelJson("I cannot help with that."); return false; } catch (e) { return /no JSON/.test(e.message); }
})());

/* ---------- 3. normalising: privacy first ---------- */
console.log("privacy");
const raw = {
  person: {
    name: "Ada Example",
    affiliation: null,
    links: { orcid: "https://orcid.org/0000-0001-0000-0001", email: "ada@example.org", phone: "+1 555 0100" }
  },
  timeline: [{ kind: "employment", role: "Fellow", org: "Some Hospital", start: "2024-03", end: null, place: "Toronto" }],
  skills: [{ id: "newthing", label: "New thing", category: "method", what: "Does a thing." }],
  projects: [{
    id: "one-story", title: "One story", short: "One story", summary: "A summary.",
    start: "2024", end: null, skills: ["statistics", "newthing", "ghost-skill"],
    evidence: { statistics: "Fitted the models." },
    artifacts: [{ type: "doi", value: "10.1000/xyz", title: "Paper", url: "http://insecure.example/paper" }]
  }],
  gaps: [{ item: "the end date", where: "the fellowship", why: "it is ongoing" }]
};
const result = core.normalise(raw, vocabulary);
const site = result.site;

check("phone is dropped", site.person.links.phone === undefined);
check("email is dropped by default", site.person.links.email === undefined);
check("...and both are reported, not silently lost",
  result.problems.some((p) => /phone/.test(p.text)) && result.problems.some((p) => /email/.test(p.text)));
check("ORCID survives", site.person.links.orcid.startsWith("https://orcid.org/"));

/* ---------- 4. normalising: the data ---------- */
console.log("data");
check("a new skill is kept, so the reader can see what the CV shows",
  site.skills.some((s) => s.id === "newthing"));
check("...and flagged for the vocabulary owner",
  result.problems.some((p) => /newthing/.test(p.text) && /skills\.yml/.test(p.text)));
check("...and an edge is drawn to it",
  site.edges.some((e) => e.skill === "newthing" && e.project === "one-story"));
check("a link to a skill that does not exist is ignored",
  !site.edges.some((e) => e.skill === "ghost-skill") &&
  result.problems.some((p) => /ghost-skill/.test(p.text)));
check("an http link is held back", site.projects[0].artifacts[0].url === null);
check("the evidence sentence is kept", site.edges.find((e) => e.skill === "statistics").evidence === "Fitted the models.");
check("a link with no sentence keeps null, it does not get a summary pasted in",
  site.edges.find((e) => e.skill === "newthing").evidence === null);
check("the model's own gap list reaches the report",
  result.problems.some((p) => /the end date/.test(p.text)));

const bad = core.normalise({
  person: { name: "X", affiliation: "Y" },
  timeline: [{ kind: "holiday", role: "R", org: "O", start: "2020" }, { kind: "education", role: "", org: "O", start: "2019" }],
  skills: [], projects: [], gaps: []
}, vocabulary);
check("an entry with no valid kind is dropped and blocks", bad.problems.some((p) => p.level === "blocking"));
check("an empty result is blocking, not published", bad.level === "blocking");

/* ---------- 5. the graph the page draws ---------- */
console.log("graph");
const built = core.toGraph(siteData);
check("every node id is prefixed, like build_graph.py writes them",
  built.nodes.every((n) => /^(skill|project):/.test(n.id)));
check("every edge resolves to two existing nodes", built.edges.every((e) =>
  built.nodes.some((n) => n.id === e.source) && built.nodes.some((n) => n.id === e.target)));
check("the edge ids match build_graph.py", built.edges.every((e) =>
  e.id === e.source.replace("skill:", "") + "--" + e.target.replace("project:", "")));
check("degree is the number of projects using the skill", (() => {
  const node = built.nodes.find((n) => n.kind === "skill" && n.degree > 0);
  const counted = built.edges.filter((e) => e.source === node.id).length;
  return node.degree === counted;
})());
check("counts match the file the site itself uses",
  built.meta.counts.skills === graphJson.meta.counts.skills &&
  built.meta.counts.projects === graphJson.meta.counts.projects);

/* the regression that matters: parsing the real CV must produce the real graph */
const realIds = new Set(graphJson.nodes.map((n) => n.id));
check("the real data rebuilds the same set of nodes", [...realIds].every((id) => built.nodes.some((n) => n.id === id)));
const realEdges = graphJson.edges.map((e) => e.source + ">" + e.target + ">" + Boolean(e.evidence)).sort();
const builtEdges = built.edges.map((e) => e.source + ">" + e.target + ">" + Boolean(e.evidence)).sort();
check("...and the same edges, with the same evidence", JSON.stringify(realEdges) === JSON.stringify(builtEdges),
  realEdges.length + " vs " + builtEdges.length);

/* ---------- 6. the files offered for download ---------- */
console.log("files");
const out = core.files(siteData);
check("one file per project, plus person, timeline, skills and the two data files",
  out.length === 3 + siteData.projects.length + 2, out.length);
check("paths are the ones the repository uses",
  out.every((f) => /^(content\/(person|timeline|skills)\.yml|content\/projects\/[a-z0-9-]+\.yml|build\/site-data\.json|graph\.json)$/.test(f.name)));
check("the YAML quotes what has to be quoted", (() => {
  const yaml = core.toYaml({ a: "Plain words", b: "Colon: inside", c: null, d: ["x", "y"] });
  return /^a: Plain words$/m.test(yaml) && /^b: "Colon: inside"$/m.test(yaml) && /^c: null$/m.test(yaml);
})());
check("the project YAML carries its evidence map", (() => {
  const file = out.find((f) => f.name === "content/projects/atrial-fibrillation-sdoh.yml");
  return /evidence:/.test(file.text) && /latent-class-analysis:/.test(file.text);
})());
check("no key ever reaches a generated file", out.every((f) => !/sk-[a-z0-9]{16,}/i.test(f.text)));


/* ---------- 7. reading the file formats a CV arrives in ---------- */
console.log("formats");
const zlib = require("zlib");

/* a zip, written by hand so the test does not need a library either */
function zip(entries) {
  const locals = [];
  const central = [];
  let offset = 0;
  const names = Object.keys(entries);
  for (const name of names) {
    const data = Buffer.from(entries[name], "utf8");
    const packed = zlib.deflateRawSync(data);
    const nameBuf = Buffer.from(name, "utf8");
    const local = Buffer.alloc(30);
    local.writeUInt32LE(0x04034b50, 0);
    local.writeUInt16LE(20, 4); local.writeUInt16LE(0, 6); local.writeUInt16LE(8, 8);
    local.writeUInt32LE(packed.length, 18); local.writeUInt32LE(data.length, 22);
    local.writeUInt16LE(nameBuf.length, 26);
    locals.push(local, nameBuf, packed);
    const cd = Buffer.alloc(46);
    cd.writeUInt32LE(0x02014b50, 0);
    cd.writeUInt16LE(20, 4); cd.writeUInt16LE(20, 6);
    cd.writeUInt16LE(8, 10);
    cd.writeUInt32LE(packed.length, 20); cd.writeUInt32LE(data.length, 24);
    cd.writeUInt16LE(nameBuf.length, 28);
    cd.writeUInt32LE(offset, 42);
    central.push(cd, nameBuf);
    offset += local.length + nameBuf.length + packed.length;
  }
  const centralBuf = Buffer.concat(central);
  const eocd = Buffer.alloc(22);
  eocd.writeUInt32LE(0x06054b50, 0);
  eocd.writeUInt16LE(names.length, 8); eocd.writeUInt16LE(names.length, 10);
  eocd.writeUInt32LE(centralBuf.length, 12); eocd.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, centralBuf, eocd]);
}

const asBytes = (buffer) => new Uint8Array(buffer);

const docx = zip({ "word/document.xml": '<w:document><w:body><w:p><w:r><w:t>Ada Example</w:t></w:r></w:p><w:p><w:r><w:t>Fellow, Some Hospital</w:t></w:r></w:p></w:body></w:document>' });
const odt = zip({ "content.xml": '<office:document><text:p>Ada Example</text:p><text:p>Fellow, Some Hospital</text:p></office:document>' });

/* a PDF with an uncompressed text stream: what the fallback reader is for */
function crudePdf() {
  const content = "BT /F1 12 Tf 24 100 Td (Ada Example)Tj 0 -18 Td (Fellow, Some Hospital)Tj ET";
  return Buffer.from(
    "%PDF-1.4\n1 0 obj <</Type/Catalog/Pages 2 0 R>> endobj\n2 0 obj <</Type/Pages/Kids[3 0 R]/Count 1>> endobj\n" +
    "3 0 obj <</Type/Page/Parent 2 0 R/Contents 4 0 R>> endobj\n" +
    "4 0 obj <</Length " + content.length + ">>\nstream\n" + content + "\nendstream\nendobj\n" +
    "trailer <</Root 1 0 R>>\n%%EOF\n", "latin1");
}

const run = [];
const step = (name, promise, assertion) =>
  run.push(Promise.resolve(promise).then((value) => assertion(name, value), (error) => assertion(name, { text: error.message, via: "threw" })));

step(".txt is read as text", core.readDocument({ name: "cv.txt", bytes: asBytes(Buffer.from("Ada Example\nFellow")) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Fellow/.test(r.text)));
step(".md is read as text", core.readDocument({ name: "cv.md", bytes: asBytes(Buffer.from("# Ada\n- Fellow")) }),
  (name, r) => check(name, /Ada/.test(r.text) && /Fellow/.test(r.text)));
step(".html has its tags removed", core.readDocument({ name: "cv.html", bytes: asBytes(Buffer.from("<h1>Ada Example</h1><p>Fellow, <b>Some</b> Hospital</p>")) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Fellow/.test(r.text) && !/<[a-z]/i.test(r.text)));
step(".rtf is read without a library", core.readDocument({ name: "cv.rtf", bytes: asBytes(Buffer.from("{\\rtf1\\ansi Ada Example\\par Fellow, Some Hospital}")) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Fellow, Some Hospital/.test(r.text)));
step(".docx is unzipped and its XML read", core.readDocument({ name: "cv.docx", bytes: asBytes(docx) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Fellow, Some Hospital/.test(r.text)));
step(".odt likewise", core.readDocument({ name: "cv.odt", bytes: asBytes(odt) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Some Hospital/.test(r.text)));
step("a PDF with no pdf.js falls back to the built-in reader", core.readDocument({ name: "cv.pdf", bytes: asBytes(crudePdf()) }),
  (name, r) => check(name, /Ada Example/.test(r.text) && /Some Hospital/.test(r.text) && /built-in/.test(r.via), r.via));
step("a PDF whose pdf.js pass finds nothing also falls back", core.readDocument({
  name: "cv.pdf", bytes: asBytes(crudePdf()),
  pdfjs: { getDocument: () => ({ promise: Promise.resolve({ numPages: 1, getPage: () => Promise.resolve({ getTextContent: () => Promise.resolve({ items: [] }) }) }) }) }
}), (name, r) => check(name, /Ada Example/.test(r.text) && /built-in/.test(r.via)));
step("a PDF that pdf.js reads is trusted", core.readDocument({
  name: "cv.pdf", bytes: asBytes(crudePdf()),
  pdfjs: { getDocument: () => ({ promise: Promise.resolve({ numPages: 1,
    getPage: () => Promise.resolve({ getTextContent: () => Promise.resolve({ items: [
      { str: "Ada Example, postdoctoral fellow in epidemiology", hasEOL: true },
      { str: "Some Hospital, Toronto, 2024 to present", hasEOL: true }
    ] }) }) }) }) }
}), (name, r) => check(name, /postdoctoral fellow/.test(r.text) && r.via === "pdf.js", r.via));
step("a scanned PDF says so instead of returning noise", core.readDocument({ name: "cv.pdf", bytes: asBytes(Buffer.from("%PDF-1.4\nno streams here\n%%EOF")) }),
  (name, r) => check(name, /scanned|no text/i.test(r.text), r.text));
step(".doc is refused with advice, not a crash", core.readDocument({ name: "cv.doc", bytes: asBytes(Buffer.from("D0CF11E0")) }),
  (name, r) => check(name, /docx|PDF/i.test(r.text), r.text));

/* the steps above resolve promises; collect their verdicts before the summary */
const verdicts = [];
run.forEach((promise, index) => promise.then((outcome) => { verdicts[index] = outcome; }));

/* YAML that python cannot parse would only fail at the next build, in front of the group */
fs.writeFileSync("/tmp/cv-app-yaml-check.yml", out.filter((f) => f.name.endsWith(".yml")).map((f) => f.text).join("\n---\n"));
console.log("  (wrote /tmp/cv-app-yaml-check.yml for the python check)");

Promise.all(run).then(function () {
  console.log("\n" + (failures ? failures + " of " + checks + " checks FAILED" : "all " + checks + " checks passed"));
  process.exit(failures ? 1 : 0);
});
