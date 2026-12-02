/* graph.js — the interactive skill graph.
 *
 * Owner: C.  Reads assets/graph/graph.json (built from content/ by scripts/build_graph.py) and
 * draws it with cytoscape. The model lives in graph-data.js; this file is only wiring: events,
 * DOM, and the styles that ride on the theme's design tokens.
 *
 * Interaction:
 *   hover a node   -> one-line preview next to the pointer, everything unrelated dims
 *   click a node   -> the panel below lists the detail; a skill lists its projects and how it
 *                     was used in each, a project lists its skills by category
 *   click empty    -> panel clears
 *   keyboard       -> tab into the graph, arrows move between skills, Enter opens, Escape closes
 *   touch          -> tap is the same as click; the panel is not a tooltip, so it works there
 */
(function () {
  "use strict";

  var DATA_URL = "assets/graph/graph.json";
  var CATEGORY_ORDER = ["technique", "tool"];

  function el(tag, attrs, children) {
    var node = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (key) {
      if (key === "text") node.textContent = attrs[key];
      else if (key === "class") node.className = attrs[key];
      else node.setAttribute(key, attrs[key]);
    });
    (children || []).forEach(function (child) {
      if (child) node.appendChild(child);
    });
    return node;
  }

  function tokenColour(name, fallback) {
    var value = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return value || fallback;
  }

  function reduceMotion() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }

  function init(graph) {
    var model = window.CVGraphData.create(graph);
    var counts = model.summary();
    var elements = model.elements();
    if (!elements.nodes.length || !elements.edges.length) {
      document.getElementById("skill-graph").appendChild(
        el("p", { class: "graph-empty", text: "No skills or no projects yet: fill content/ and rebuild." })
      );
      return;
    }

    var colours = {};
    CATEGORY_ORDER.forEach(function (category) {
      colours[category] = tokenColour("--category-" + category, "#55555a");
    });

    var tooltip = document.getElementById("graph-tooltip");
    var panel = document.getElementById("graph-panel");
    var container = document.getElementById("skill-graph");
    var stats = document.getElementById("graph-stats");

    if (stats) {
      stats.textContent = counts.skills + " skills \u00b7 " + counts.projects + " projects \u00b7 " +
        counts.links + " links";
    }

    /* The tooltip is written as a sibling of the graph box in skills.qmd, but its position is
       computed relative to that box. Unless it is a child of the box, `position: absolute`
       resolves against the page instead, and the tooltip lands up and to the left of the pointer -
       exactly the bug that was reported. Move it in before drawing anything. */
    container.appendChild(tooltip);

    var cy = cytoscape({
      container: container,
      elements: elements,
      wheelSensitivity: 0.2,
      minZoom: 0.35,
      maxZoom: 2.5,
      style: [
        {
          selector: "node",
          style: {
            "background-color": "#55555a",
            "border-width": 2,
            "border-color": "#ffffff",
            label: "data(label)",
            "font-size": 13,
            "font-family": "system-ui, -apple-system, Segoe UI, Roboto, sans-serif",
            color: "#1c1c1e",
            "text-valign": "bottom",
            "text-margin-y": 6,
            "text-wrap": "wrap",
            "text-max-width": "120px",
            "text-outline-width": 2.5,
            "text-outline-color": "#ffffff",
            "min-zoomed-font-size": 0,
            "transition-property": "opacity, border-width",
            "transition-duration": "120ms"
          }
        },
        {
          selector: "node[kind = 'project']",
          style: {
            shape: "round-rectangle",
            width: 22,
            height: 22,
            "background-color": "#1c1c1e",
            "font-weight": "bold",
            "font-size": 15,
            "text-valign": "bottom",
            "text-halign": "center",
            "text-margin-y": 6,
            color: "#1c1c1e",
            "text-wrap": "wrap",
            "text-max-width": "170px",
            padding: "0px"
          }
        },
        {
          selector: "node[kind = 'skill']",
          style: {
            width: "data(size)",
            height: "data(size)"
          }
        }
      ].concat(CATEGORY_ORDER.map(function (category) {
        return {
          selector: "node[category = '" + category + "']",
          style: { "background-color": colours[category] }
        };
      })).concat(CATEGORY_ORDER.map(function (category) {
        return {
          selector: "edge[category = '" + category + "']",
          style: { "line-color": colours[category] }
        };
      })).concat([
        {
          selector: "edge",
          style: {
            width: 1.1,
            "curve-style": "bezier",
            opacity: 0.45,
            "transition-property": "opacity, width",
            "transition-duration": "120ms"
          }
        },
        { selector: "edge[hasEvidence = false]", style: { "line-style": "dashed", opacity: 0.3 } },
        { selector: ".dimmed", style: { opacity: 0.08 } },
        { selector: "node.highlighted", style: { "border-width": 4, "border-color": "#1c1c1e" } },
        { selector: "node:selected", style: { "border-width": 4, "border-color": "#1c1c1e" } },
        { selector: "node:active", style: { "overlay-opacity": 0 } }
      ]),
      /* Label sizes count in the layout, so labels do not land on top of each other.
*/
      layout: { name: "cose", animate: false, randomize: true, nodeRepulsion: 22000, nodeOverlap: 200, componentSpacing: 80,
                idealEdgeLength: 100, gravity: 0.6, numIter: 4000, padding: 30,
                nodeDimensionsIncludeLabels: true,
                /* Lay out across the whole box, so the graph is drawn at full size and the
                   labels stay readable instead of shrinking to fit a tall, narrow cluster. */
                boundingBox: { x1: 0, y1: 0, w: container.clientWidth || 800,
                               h: container.clientHeight || 600 } }
    });

    /* ---- hover: one line, next to the pointer ----
       Driven by mousemove, not by mouseover: those are edge-triggered, and a click re-renders the
       node (select, and the viewport move below), which can emit a stray mouseout while the
       pointer is still inside the node. Because no new mouseover follows - the pointer never left
       - the tooltip then stayed dead until the pointer left the node and came back. Re-deciding
       on every mousemove fixes that by construction: whatever is under the pointer now is what the
       tooltip shows, no matter what events were missed. */
    var hovered = null;

    function pointerPosition(evt) {
      var rect = container.getBoundingClientRect();
      var original = evt.originalEvent || {};
      return { x: (original.clientX || 0) - rect.left, y: (original.clientY || 0) - rect.top };
    }

    function placeTooltip(x, y) {
      var width = container.clientWidth || 320;
      var height = container.clientHeight || 320;
      var boxWidth = tooltip.offsetWidth || 220;
      var boxHeight = tooltip.offsetHeight || 80;
      var gap = 14;

      /* Beside the pointer, never on top of it: to the right if there is room, otherwise to the
         left. Above it when there is room, otherwise below - a node near the top edge would
         otherwise push the tooltip out of the box, which reads as "it appeared somewhere else". */
      var left = x + gap;
      if (left + boxWidth > width - 8) left = x - gap - boxWidth;
      left = Math.min(Math.max(8, left), Math.max(8, width - boxWidth - 8));

      var top = y - boxHeight - 8;
      if (top < 8) top = y + gap + 8;
      top = Math.min(Math.max(8, top), Math.max(8, height - boxHeight - 8));

      tooltip.style.left = left + "px";
      tooltip.style.top = top + "px";
    }

    /* The preview answers three questions in order: what is this, where was it used, how. A
       visitor who does not know what "distributed lag non-linear models" are should be able to
       read the whole tooltip in a couple of seconds, so it stays short by construction: the CSS
       clamps each line, and the model never sends more than four of them. */
    /* Skills get no box on hover, only the highlight of their projects. A project shows its
       dates and description; clicking it opens the project page. */
    function showTooltipFor(node) {
      var info = model.hover(node.id());
      if (!info) return false;
      tooltip.textContent = "";
      if (info.kind !== "project") {
        tooltip.hidden = true;
        return true;
      }
      tooltip.appendChild(el("p", { class: "graph-tooltip-date", text: info.tag }));
      if (info.what) {
        tooltip.appendChild(el("p", { class: "graph-tooltip-desc", text: info.what }));
      }
      tooltip.hidden = false;
      return true;
    }

    function projectPage(nodeId) {
      return "projects/" + String(nodeId).replace(/^project:/, "") + ".html";
    }

    function highlight(node) {
      cy.elements().addClass("dimmed");
      node.removeClass("dimmed").addClass("highlighted");
      node.connectedEdges().removeClass("dimmed");
      node.connectedEdges().connectedNodes().removeClass("dimmed");
    }

    function clearHover() {
      hovered = null;
      tooltip.hidden = true;
      cy.elements().removeClass("dimmed highlighted");
    }

    cy.on("mousemove", function (evt) {
      if (!evt.target || evt.target === cy || !evt.target.isNode || !evt.target.isNode()) {
        if (hovered) clearHover();
        return;
      }
      var node = evt.target;
      if (node.id() !== hovered) {
        hovered = node.id();
        if (!showTooltipFor(node)) { clearHover(); return; }
        highlight(node);
      } else if (tooltip.hidden && node.data("kind") === "project") {
        /* something hid it (a re-render, a stray mouseout): put it back */
        if (showTooltipFor(node)) highlight(node);
      }
      var point = pointerPosition(evt);
      placeTooltip(point.x, point.y);
    });

    container.addEventListener("mouseleave", clearHover);
    cy.on("mouseout", function (evt) {
      if (evt.target === cy) clearHover();
    });

    /* ---- click / tap: the panel ---- */
    function renderSkillPanel(detail) {
      panel.textContent = "";
      var head = el("div", { class: "graph-panel-head" }, [
        el("h3", { text: detail.label }),
        el("span", { class: "chip chip--" + detail.category, text: detail.category })
      ]);
      panel.appendChild(head);
      if (detail.what) panel.appendChild(el("p", { class: "graph-panel-what", text: detail.what }));
      panel.appendChild(el("p", {
        class: "graph-panel-meta",
        text: detail.count + (detail.count === 1 ? " project uses it" : " projects use it") +
              (detail.withoutEvidence ? " \u00b7 " + detail.withoutEvidence + " without a written note" : "")
      }));
      var list = el("ul", { class: "graph-panel-list" });
      detail.projects.forEach(function (item) {
        var body = el("div", { class: "graph-panel-project" }, [
          el("span", { class: "graph-panel-dates", text: item.dates }),
          el("p", { class: item.evidence ? "graph-panel-evidence" : "graph-panel-evidence is-missing",
                    text: item.evidence || "How it was used here is not written down yet." }),
          el("p", { class: "graph-panel-summary", text: item.summary })
        ]);
        if (item.page) {
          body.appendChild(el("a", { class: "graph-panel-link", href: item.page, text: "project page \u2192" }));
        }
        list.appendChild(el("li", {}, [el("strong", { text: item.title }), body]));
      });
      panel.appendChild(list);
    }

    function renderProjectPanel(detail) {
      panel.textContent = "";
      panel.appendChild(el("div", { class: "graph-panel-head" }, [
        el("h3", { text: detail.label }),
        el("span", { class: "chip chip--project", text: "project" })
      ]));
      panel.appendChild(el("p", { class: "graph-panel-meta",
        text: [detail.dates, detail.artifacts + " outputs"].filter(Boolean).join(" \u00b7 ") }));
      if (detail.summary) panel.appendChild(el("p", { class: "graph-panel-summary", text: detail.summary }));
      detail.groups.forEach(function (group) {
        panel.appendChild(el("h4", { class: "graph-panel-sub", text: group.category }));
        var list = el("ul", { class: "graph-panel-list" });
        group.skills.forEach(function (skill) {
          list.appendChild(el("li", {}, [
            el("strong", { text: skill.label }),
            el("span", { class: skill.evidence ? "graph-panel-evidence" : "graph-panel-evidence is-missing",
                         text: skill.evidence || "not written down yet" })
          ]));
        });
        panel.appendChild(list);
      });
      if (detail.page) {
        panel.appendChild(el("a", { class: "graph-panel-link", href: detail.page, text: "project page \u2192" }));
      }
    }

    function clearPanel() {
      panel.textContent = "";
    }

    function select(nodeId) {
      var node = cy.getElementById(nodeId);
      if (!node || node.empty()) return;
      cy.elements().unselect();
      node.select();
      var id = node.id();
      if (model.skill(id)) renderSkillPanel(model.skillDetail(id));
      else {
        var detail = model.projectDetail(id);
        if (detail) renderProjectPanel(detail);
      }
      /* Only move the viewport when the node is actually out of sight. Zooming on every click
         used to slide the graph out from under the pointer, which made hovering feel broken. */
      var point = node.renderedPosition();
      var outside = point.x < 0 || point.y < 0 ||
        point.x > container.clientWidth || point.y > container.clientHeight;
      if (outside) {
        cy.animate({ center: { eles: node } }, { duration: reduceMotion() ? 0 : 200 });
      }
    }

    cy.on("tap", "node", function (evt) {
      /* Forget the hover state, so the next mousemove rebuilds it: the click re-rendering the
         node must not be able to leave a stale tooltip or a half-dimmed graph behind. */
      clearHover();
      if (evt.target.data("kind") === "project") {
        window.location.href = projectPage(evt.target.id());
        return;
      }
      select(evt.target.id());
    });
    cy.on("mouseover", "node[kind = 'project']", function () { container.style.cursor = "pointer"; });
    cy.on("mouseout", "node[kind = 'project']", function () { container.style.cursor = ""; });
    cy.on("tap", function (evt) {
      if (evt.target === cy) { clearPanel(); clearHover(); cy.elements().unselect(); }
    });

    /* ---- keyboard: arrows walk the skills, Enter opens, Escape closes ---- */
    var order = elements.nodes
      .filter(function (node) { return node.data.kind === "skill"; })
      .map(function (node) { return node.data.id; })
      .sort(function (a, b) {
        var sa = model.skill(a), sb = model.skill(b);
        return (sb.degree - sa.degree) || sa.label.localeCompare(sb.label);
      });
    var position = -1;

    container.tabIndex = 0;
    container.addEventListener("keydown", function (event) {
      if (!order.length) return;
      if (event.key === "ArrowRight" || event.key === "ArrowDown" || event.key === "ArrowLeft" ||
          event.key === "ArrowUp") {
        event.preventDefault();
        var step = (event.key === "ArrowRight" || event.key === "ArrowDown") ? 1 : -1;
        position = (position + step + order.length) % order.length;
        select(order[position]);
        var current = cy.getElementById(order[position]);
        hovered = current.id();
        if (showTooltipFor(current)) {
          var spot = current.renderedPosition();
          placeTooltip(spot.x, spot.y);
          highlight(current);
        }
      } else if (event.key === "Enter" && position >= 0) {
        select(order[position]);
      } else if (event.key === "Escape") {
        clearHover();
        clearPanel();
        cy.elements().unselect();
        position = -1;
      }
    });
    container.addEventListener("blur", clearHover);

    /* ---- filter by category, and a search box ---- */
    var activeCategory = "all";
    var query = "";

    function applyFilter() {
      var filter = { category: activeCategory, query: query };
      cy.batch(function () {
        cy.nodes().forEach(function (node) {
          node.toggleClass("dimmed", !model.matches(node.id(), filter));
        });
        cy.edges().forEach(function (edge) {
          var visible = !edge.source().hasClass("dimmed") && !edge.target().hasClass("dimmed");
          edge.toggleClass("dimmed", !visible);
        });
      });
    }

    Array.prototype.forEach.call(document.querySelectorAll("[data-graph-filter]"), function (button) {
      button.addEventListener("click", function () {
        activeCategory = button.getAttribute("data-graph-filter");
        Array.prototype.forEach.call(document.querySelectorAll("[data-graph-filter]"), function (other) {
          other.setAttribute("aria-pressed", String(other === button));
          other.classList.toggle("is-active", other === button);
        });
        applyFilter();
      });
    });

    var search = document.getElementById("graph-search");
    if (search) {
      search.addEventListener("input", function () {
        query = search.value;
        applyFilter();
      });
    }

    /* ---- the same data as a table, for printing and screen readers ---- */
    var tableBox = document.getElementById("graph-table");
    if (tableBox) {
      var table = el("table", { class: "graph-table" });
      var head = el("tr", {}, [
        el("th", { text: "Skill" }),
        el("th", { text: "Category" }),
        el("th", { text: "Projects" }),
        el("th", { text: "How it was used" })
      ]);
      table.appendChild(el("thead", {}, [head]));
      var body = el("tbody");
      model.table().forEach(function (row) {
        row.projects.forEach(function (item, index) {
          var cells = [];
          if (index === 0) {
            cells.push(el("td", { rowspan: String(row.projects.length) }, [
              el("strong", { text: row.label }),
              row.what ? el("span", { class: "graph-table-what", text: row.what }) : null
            ].filter(Boolean)));
            cells.push(el("td", { rowspan: String(row.projects.length), text: row.category }));
          }
          cells.push(el("td", { text: item.title }));
          cells.push(el("td", { text: item.evidence || item.summary }));
          body.appendChild(el("tr", {}, cells));
        });
      });
      table.appendChild(body);
      tableBox.appendChild(table);
    }

    clearPanel();
    cy.ready(function () { cy.fit(undefined, 30); });
    if (counts.withEvidence < counts.links) {
      var notice = document.getElementById("graph-notice");
      if (notice) {
        notice.textContent = (counts.links - counts.withEvidence) + " of " + counts.links +
          " links have no written note yet, so their panel shows the project summary instead. " +
          "Add `evidence:` to the edge in content/projects/<id>.yml.";
        notice.hidden = false;
      }
    }
  }

  /* The data comes from a file next to the page, except in the single-file build
     (scripts/build_standalone.py), where it is inlined as window.CV_GRAPH so that the page can be
     opened straight from disk, mailed to a reviewer, or attached to a poster. */
  function loadData() {
    if (window.CV_GRAPH) return Promise.resolve(window.CV_GRAPH);
    return fetch(DATA_URL, { cache: "no-cache" }).then(function (response) {
      if (!response.ok) throw new Error(response.status + " " + response.statusText);
      return response.json();
    });
  }

  function fail(message) {
    var box = document.getElementById("skill-graph");
    if (box) box.appendChild(el("p", { class: "graph-empty", text: message }));
  }

  document.addEventListener("DOMContentLoaded", function () {
    if (!window.cytoscape) { fail("cytoscape.js did not load: check assets/js/vendor/"); return; }
    if (!window.CVGraphData) { fail("graph-data.js did not load"); return; }
    loadData()
      .then(init)
      .catch(function (error) {
        fail("could not load the graph data (" + error.message + "). Run: python scripts/build_graph.py");
      });
  });
})();
