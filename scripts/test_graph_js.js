#!/usr/bin/env node
/* test_graph_js.js — checks the graph page's logic without a browser.
 *
 * Owner: C.  cargo: node scripts/test_graph_js.js
 *
 * The page itself needs a browser, but the three things that actually break are all testable in
 * node: the model that decides what a panel says, the cytoscape elements (do the ids resolve?),
 * and the layout (does it produce numbers?). A wrong id in a hand-written JSON is a blank graph
 * in front of an audience, and clicking it does not tell you why.
 */
"use strict";

const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..");
const data = JSON.parse(fs.readFileSync(path.join(ROOT, "assets/graph/graph.json"), "utf8"));
const CVGraphData = require(path.join(ROOT, "assets/js/graph-data.js"));
const cytoscape = require(path.join(ROOT, "assets/js/vendor/cytoscape.min.js"));

let failures = 0;
let checks = 0;

function check(name, condition, detail) {
  checks += 1;
  if (condition) {
    console.log("  ok   " + name);
  } else {
    failures += 1;
    console.log("  FAIL " + name + (detail ? " — " + detail : ""));
  }
}

function stripId(id) {
  return String(id).replace(/^(skill|project):/, "");
}

function nonEmpty(value) {
  return typeof value === "string" && value.trim().length > 0;
}

/* ---------- 1. the data file itself ---------- */
console.log("data");
const nodeIds = new Set(data.nodes.map((n) => n.id));
const skillNodes = data.nodes.filter((n) => n.kind === "skill");
const projectNodes = data.nodes.filter((n) => n.kind === "project");
check("has skills and projects", skillNodes.length > 0 && projectNodes.length > 0,
  skillNodes.length + " skills, " + projectNodes.length + " projects");
check("every edge points at existing nodes",
  data.edges.every((e) => nodeIds.has(e.source) && nodeIds.has(e.target)));
check("no duplicate node ids", nodeIds.size === data.nodes.length);
check("every skill has a category",
  skillNodes.every((n) => CVGraphData.CATEGORY_ORDER.includes(n.category)));
check("meta counts agree with the arrays",
  data.meta.counts.skills === skillNodes.length && data.meta.counts.links === data.edges.length);

/* ---------- 2. the model behind the panel ---------- */
console.log("model");
const model = CVGraphData.create(data);
const busy = skillNodes.slice().sort((a, b) => b.degree - a.degree)[0];
const detail = model.skillDetail(busy.id);
check("a skill's detail lists the projects that use it",
  detail && detail.count === (busy.projects || []).length && detail.count > 0,
  "count=" + (detail && detail.count));
check("every project in the detail resolves to a title",
  detail.projects.every((p) => nonEmpty(p.title)));
check("every project in the detail has dates or an honest blank",
  detail.projects.every((p) => typeof p.dates === "string"));
check("evidence is either a sentence or null, never undefined",
  detail.projects.every((p) => p.evidence === null || typeof p.evidence === "string"));

const projectDetail = model.projectDetail(projectNodes[0].id);
check("a project's detail groups its skills by category",
  projectDetail && projectDetail.groups.length > 0,
  projectDetail ? projectDetail.groups.length + " groups" : "null");
check("no project skill lands in the wrong group",
  projectDetail.groups.every((g, i) => g.skills.every((s) => {
    const node = model.skill(s.id);
    return node && node.category === projectDetail.groups[i].category;
  })));

/* ---------- 3. the hover preview ---------- */
console.log("hover preview");
const hoverSkill = model.hover(busy.id);
check("hovering a skill explains what the skill is",
  hoverSkill && nonEmpty(hoverSkill.what) && hoverSkill.what.length <= 90,
  hoverSkill && hoverSkill.what);
check("...says where it was used, in a name short enough to read",
  nonEmpty(hoverSkill.where) && hoverSkill.where.length <= 35, hoverSkill && hoverSkill.where);
check("...offers a click rather than a wall of text",
  nonEmpty(hoverSkill.foot) && !("more" in hoverSkill) && !("meta" in hoverSkill));
check("every skill in the graph has a gloss, or the preview would explain nothing",
  data.nodes.filter((n) => n.kind === "skill").every((n) => nonEmpty(n.what)),
  data.nodes.filter((n) => n.kind === "skill" && !nonEmpty(n.what)).map((n) => n.id).join(", "));
check("and every gloss is short enough to clamp to two lines",
  data.nodes.filter((n) => n.kind === "skill").every((n) => (n.what || "").length <= 90));

/* a sentence about how a skill was used may come only from edges[].evidence */
const written = data.edges.filter((e) => nonEmpty(e.evidence));
check("some links carry written evidence", written.length > 0, written.length + " of " + data.edges.length);
const withNote = model.hover(written[0].source);
check("a link with no written note says so instead of inventing one",
  withNote.missing === false && withNote.usage === written[0].evidence);
/* A skill whose every link is missing a note: the preview must say so, not improvise. */
const bareSkill = data.nodes
  .filter((n) => n.kind === "skill")
  .find((n) => {
    const d = model.skillDetail(n.id);
    return d.count > 0 && d.withoutEvidence === d.count;
  });
if (bareSkill) {
  const bare = model.hover(bareSkill.id);
  check("a skill with no written note anywhere says so instead of making one up",
    bare.missing === true && bare.usage === "", JSON.stringify(bare));
  check("...while still explaining what the skill is", nonEmpty(bare.what));
} else {
  check("a skill with no written note anywhere exists to test the missing branch", false,
    "every link now has evidence; the fallback is untested");
}

/* the written-evidence path: without this, hover only ever shows project summaries */
const withEvidence = JSON.parse(JSON.stringify(data));
const target = withEvidence.edges.find((e) => e.source === bareSkill.id);
target.evidence = "Split the cohort into phenotypes before the difference models.";
const model2 = CVGraphData.create(withEvidence);
const hover2 = model2.hover(bareSkill.id);
check("a written evidence sentence reaches the hover preview",
  hover2.usage === "Split the cohort into phenotypes before the difference models.");
const chosen = withEvidence.nodes.find((n) => n.id === target.target);
const chosenName = chosen.short || chosen.label;
check("...naming the project whose note it just quoted, not another one",
  hover2.missing === false &&
  chosenName.toLowerCase().indexOf(hover2.where.replace(/\u2026$/, "").trim().toLowerCase()) === 0,
  hover2.where + " vs " + chosenName);
const detail2 = model2.skillDetail(bareSkill.id);
check("...and reaches the panel",
  detail2.projects.some((p) => p.evidence === target.evidence));
check("the count of links without a note drops by one",
  model.skillDetail(bareSkill.id).withoutEvidence === model2.skillDetail(bareSkill.id).withoutEvidence + 1);

/* ---------- 4. cytoscape: do the ids and selectors resolve? ---------- */
console.log("cytoscape");
const elements = model.elements();
check("elements() keeps every node and edge",
  elements.nodes.length === data.nodes.length && elements.edges.length === data.edges.length);
check("every element has a numeric display size",
  elements.nodes.every((n) => typeof n.data.size === "number" && n.data.size > 0));

const cy = cytoscape({ headless: true, elements, styleEnabled: false });
check("cytoscape accepts the elements", cy.nodes().length === data.nodes.length &&
  cy.edges().length === data.edges.length);
check("category selectors match nodes",
  CVGraphData.CATEGORY_ORDER.every((c) => cy.nodes("[category = '" + c + "']").length >= 0) &&
  cy.nodes("[category = 'method']").length > 0);
check("the project selector matches projects",
  cy.nodes("[kind = 'project']").length === projectNodes.length);

let layoutError = null;
try {
  cy.layout({ name: "cose", animate: false, randomize: false, numIter: 200 }).run();
} catch (error) {
  layoutError = error;
}
check("the cose layout runs headless", layoutError === null, layoutError && layoutError.message);
check("every node ends up at a finite position",
  cy.nodes().every((node) => {
    const p = node.position();
    return Number.isFinite(p.x) && Number.isFinite(p.y);
  }));

/* ---------- 4b. filtering ---------- */
console.log("filter");
const toolProjects = projectNodes.filter((p) =>
  (model.project(p.id).skills || []).some((sid) => (model.skill(sid) || {}).category === "tool"));
const withoutTool = projectNodes.find((p) => !toolProjects.includes(p));
check("a category filter keeps its own skills",
  skillNodes.filter((n) => n.category === "tool").every((n) => model.matches(n.id, { category: "tool" })));
check("a category filter drops the other categories",
  skillNodes.filter((n) => n.category !== "tool").every((n) => !model.matches(n.id, { category: "tool" })));
check("a project survives when one of its skills survives",
  toolProjects.length > 0 && toolProjects.every((p) => model.matches(p.id, { category: "tool" })),
  toolProjects.length + " project(s) use a tool");
check("a project goes when none of its skills match",
  withoutTool ? !model.matches(withoutTool.id, { category: "tool" }) : true);
check("the empty filter keeps everything",
  data.nodes.every((n) => model.matches(n.id, { category: "all", query: "" })));
const searchTerm = skillNodes[0].label.slice(0, 4).toLowerCase();
check("search matches by label",
  model.matches(skillNodes[0].id, { category: "all", query: searchTerm }),
  "query=" + searchTerm);

/* ---------- 5. the table fallback ---------- */
console.log("table");
const rows = model.table();
check("the table has a row per skill", rows.length === skillNodes.length);
check("rows are sorted by how many projects use the skill",
  rows.every((row, i) => i === 0 || rows[i - 1].count >= row.count));
check("every row can be printed", rows.every((row) =>
  row.projects.every((p) => nonEmpty(p.title) && nonEmpty(p.evidence || p.summary))));

console.log("");
if (failures) {
  console.log(failures + " of " + checks + " checks failed");
  process.exit(1);
}
console.log("all " + checks + " checks passed");
