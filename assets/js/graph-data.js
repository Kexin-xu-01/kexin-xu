/* graph-data.js — the model behind the skill graph. No DOM, no network, no cytoscape.
 *
 * Owner: C.  Loaded before graph.js and tested by scripts/test_graph_js.js in node, so the
 * logic that turns build/site-data.json into "what the panel says" is checked without a
 * browser.
 *
 * The rule that matters: a sentence about how a skill was used may only come from
 * edges[].evidence, which a human wrote. When it is missing, we say so and show the project's
 * own summary instead - never a sentence invented here.
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CVGraphData = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var CATEGORY_ORDER = ["language", "method", "tool", "domain", "soft"];

  function fmtDate(value) {
    if (value === null || value === undefined || value === "") return "";
    var text = String(value);
    var parts = text.split("-");
    if (parts.length === 2) {
      var month = parseInt(parts[1], 10);
      if (month >= 1 && month <= 12) return MONTHS[month - 1] + " " + parts[0];
    }
    return parts[0];
  }

  function dateRange(start, end) {
    var from = fmtDate(start);
    var to = end === null || end === undefined || end === "" ? "present" : fmtDate(end);
    if (!from && !to) return "";
    if (!from) return "until " + to;
    if (from === to) return from;
    return from + " \u2013 " + to;
  }

  function index(graph) {
    var skills = new Map();
    var projects = new Map();
    var links = new Map();
    (graph.nodes || []).forEach(function (node) {
      if (node.kind === "skill") skills.set(strip(node.id), node);
      if (node.kind === "project") projects.set(strip(node.id), node);
    });
    (graph.edges || []).forEach(function (edge) {
      links.set(strip(edge.source) + "\u0000" + strip(edge.target), edge);
    });
    return { skills: skills, projects: projects, links: links };
  }

  function strip(id) {
    return String(id).replace(/^(skill|project):/, "");
  }

  function create(graph) {
    var idx = index(graph || { nodes: [], edges: [] });
    var meta = (graph && graph.meta) || {};

    function link(skillId, projectId) {
      return idx.links.get(strip(skillId) + "\u0000" + strip(projectId)) || null;
    }

    function skill(skillId) {
      return idx.skills.get(strip(skillId)) || null;
    }

    function project(projectId) {
      return idx.projects.get(strip(projectId)) || null;
    }

    /* Everything the side panel shows for a skill: which projects, when, and how it was used. */
    function skillDetail(skillId) {
      var node = skill(skillId);
      if (!node) return null;
      var items = (node.projects || []).map(function (projectId) {
        var p = project(projectId);
        var l = link(node.id, projectId);
        return {
          id: projectId,
          title: p ? p.label : projectId,
          short: p ? (p.short || p.label) : projectId,
          dates: p ? dateRange(p.start, p.end) : "",
          summary: p ? p.summary : "",
          page: p ? p.page : null,
          start: p ? p.start : null,
          evidence: l ? l.evidence : null
        };
      });
      items.sort(function (a, b) { return a.title.localeCompare(b.title); });
      return {
        kind: "skill",
        id: node.id,
        label: node.label,
        category: node.category,
        what: (node.what || "").trim(),
        count: items.length,
        projects: items,
        withoutEvidence: items.filter(function (item) { return !item.evidence; }).length
      };
    }

    function projectDetail(projectId) {
      var node = project(projectId);
      if (!node) return null;
      var groups = CATEGORY_ORDER.map(function (category) {
        return {
          category: category,
          skills: (node.skills || [])
            .map(function (id) { return skill(id); })
            .filter(function (s) { return s && s.category === category; })
            .map(function (s) {
              var l = link(s.id, node.id);
              return { id: s.id, label: s.label, evidence: l ? l.evidence : null };
            })
        };
      }).filter(function (group) { return group.skills.length > 0; });
      return {
        kind: "project",
        id: node.id,
        label: node.label,
        dates: dateRange(node.start, node.end),
        summary: node.summary || "",
        page: node.page || null,
        artifacts: node.artifacts || 0,
        groups: groups,
        withoutEvidence: groups.reduce(function (total, group) {
          return total + group.skills.filter(function (s) { return !s.evidence; }).length;
        }, 0)
      };
    }

    /* A project title long enough to fill a tooltip is not a name you can read at a glance:
       "Sex and gender differences in social determinants of atrial fibrillation outcomes" says
       everything and identifies nothing. Cut it at a word, keep the first part. */
    function shorten(text, limit) {
      var value = String(text || "").trim();
      var max = limit || 32;
      if (value.length <= max) return value;
      var cut = value.slice(0, max);
      var space = cut.lastIndexOf(" ");
      if (space > max * 0.55) cut = cut.slice(0, space);
      cut = cut.replace(/[\s,;:.\u2013-]+$/, "");
      /* "Climate hazards and…" is not a name: drop a dangling joining word. */
      cut = cut.replace(/\s+(and|or|of|in|the|for|with|to|on|at|by)$/i, "");
      return cut + "\u2026";
    }

    /* Rank a skill's projects: written evidence first, then the most recent. The preview shows
       one example, so it had better be the most relevant and the most recent one. */
    function bestExample(items) {
      var written = items.filter(function (item) { return item.evidence; });
      var pool = written.length ? written : items;
      return pool.slice().sort(function (a, b) {
        var sa = String(a.start || ""), sb = String(b.start || "");
        if (sa === sb) return a.title.localeCompare(b.title);
        return sb.localeCompare(sa);
      })[0] || null;
    }

    /* The preview shown while hovering. Four short lines, no more: what the thing is, where it
       was used, how it was used, and what a click gives you. Everything here comes from the
       content files; nothing about the person is written at view time. */
    function hover(nodeId) {
      var node = skill(nodeId) || project(nodeId);
      if (!node) return null;

      if (node.kind === "skill") {
        var detail = skillDetail(node.id);
        var example = bestExample(detail.projects);
        return {
          kind: "skill",
          title: node.label,
          tag: node.category,
          what: detail.what,
          where: example ? shorten(example.short || example.title, 34) : "",
          usage: example ? (example.evidence || "") : "",
          missing: !!(example && !example.evidence),
          foot: detail.count + (detail.count === 1 ? " project" : " projects") +
                " \u00b7 click for the full list"
        };
      }

      var skills = (node.skills || []).map(function (id) { return skill(id); })
        .filter(Boolean)
        .sort(function (a, b) { return (b.degree || 0) - (a.degree || 0) || a.label.localeCompare(b.label); });
      var named = skills.slice(0, 3).map(function (s) { return s.label; });
      var rest = skills.length - named.length;
      return {
        kind: "project",
        title: node.label,
        tag: (node.start || node.end) ? dateRange(node.start, node.end) : "project",
        what: node.summary || "",
        where: named.length ? "skills here: " + named.join(", ") + (rest > 0 ? " and " + rest + " more" : "") : "",
        usage: "",
        missing: false,
        foot: skills.length + (skills.length === 1 ? " skill" : " skills") +
              (node.artifacts ? " \u00b7 " + node.artifacts + " outputs" : "") + " \u00b7 click for the list"
      };
    }

    /* Does this node survive a filter? A project survives when one of its own skills does:
       filtering by "method" must not empty the graph of the projects that use methods. */
    function matches(nodeId, filter) {
      var options = filter || {};
      var category = options.category || "all";
      var needle = (options.query || "").trim().toLowerCase();
      var node = skill(nodeId) || project(nodeId);
      if (!node) return false;
      if (node.kind === "project") {
        if (needle && String(node.label).toLowerCase().indexOf(needle) !== -1) return true;
        if (category === "all" && !needle) return true;
        return (node.skills || []).some(function (id) {
          var s = skill(id);
          if (!s) return false;
          if (category !== "all" && s.category !== category) return false;
          if (needle && String(s.label).toLowerCase().indexOf(needle) === -1) return false;
          return true;
        });
      }
      if (category !== "all" && node.category !== category) return false;
      if (needle && String(node.label).toLowerCase().indexOf(needle) === -1) return false;
      return true;
    }

    /* Cytoscape elements. Data payload rides along so the event handlers need no lookups. */
    function elements() {
      var nodes = (graph.nodes || []).map(function (node) {
        return {
          data: {
            id: node.id,
            label: node.label,
            kind: node.kind,
            category: node.category || "project",
            shape: node.kind === "project" ? "round-rectangle" : "ellipse",
            degree: node.degree || 0,
            size: node.kind === "project"
              ? 46 + 4 * (node.skills || []).length
              : 22 + 7 * (node.degree || 0)
          }
        };
      });
      var edges = (graph.edges || []).map(function (edge) {
        return {
          data: {
            id: edge.id,
            source: edge.source,
            target: edge.target,
            category: (skill(edge.source) || {}).category || "soft",
            hasEvidence: Boolean(edge.evidence)
          }
        };
      });
      return { nodes: nodes, edges: edges };
    }

    /* The same data as a plain table, for screen readers, printing, and no-javascript. */
    function table() {
      var rows = [];
      idx.skills.forEach(function (node) {
        var detail = skillDetail(node.id);
        rows.push({
          label: node.label,
          what: (node.what || "").trim(),
          category: node.category,
          count: detail.count,
          projects: detail.projects
        });
      });
      rows.sort(function (a, b) {
        return b.count - a.count || a.label.localeCompare(b.label);
      });
      return rows;
    }

    function summary() {
      var counts = meta.counts || {};
      return {
        skills: counts.skills || idx.skills.size,
        projects: counts.projects || idx.projects.size,
        links: counts.links || 0,
        withEvidence: counts.with_evidence || 0,
        person: meta.person || ""
      };
    }

    return {
      index: idx,
      skill: skill,
      project: project,
      link: link,
      skillDetail: skillDetail,
      projectDetail: projectDetail,
      hover: hover,
      matches: matches,
      elements: elements,
      table: table,
      summary: summary
    };
  }

  return { create: create, dateRange: dateRange, fmtDate: fmtDate, CATEGORY_ORDER: CATEGORY_ORDER };
});
