/* cv-core.js — turning a CV into the site's data, without a server.
 *
 * Owner: C.  No DOM, no network, no dependency: tested by scripts/test_cv_app.js in node, and
 * inlined into app/cv-builder.src.html by scripts/build_app.py.
 *
 * The rules it enforces are the ones the rest of the project already lives by:
 *   - nothing is invented. A fact the CV does not give becomes null and a line in the gaps.
 *   - private data never leaves the page: phone, address, date of birth, ID numbers, referees.
 *   - the output is the same contract the site is built from (docs/CONTRACT.md), so a CV parsed
 *     here can be dropped into content/ and rendered by the same scripts as everything else.
 */
(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.CVBuilder = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  var CATEGORIES = ["language", "method", "tool", "domain", "soft"];
  var ARTIFACT_TYPES = ["doi", "pdf", "poster", "slides", "code", "dataset", "video", "other"];
  var MAX_CV_CHARS = 24000;   /* a long CV still fits a deepseek-flash context with room to answer */

  /* Fields that must not reach the page, let alone the repository. */
  var PRIVATE = /(phone|mobile|tel\b|address|postcode|zip\b|dob\b|birth|age\b|national|passport|ssn|insurance|referee|reference[s]?\b|emergency|salary|gender\b|marital)/i;

  function slug(text) {
    return String(text || "")
      .toLowerCase()
      .replace(/&/g, " and ")
      .replace(/[^a-z0-9]+/g, "-")
      .replace(/^-+|-+$/g, "")
      .slice(0, 60);
  }

  function text(value) {
    if (value === null || value === undefined) return null;
    var s = String(value).replace(/\s+/g, " ").trim();
    return s === "" ? null : s;
  }

  /* "2019-09", "Sept 2019", "2019" -> "2019-09" / "2019-09" / "2019"; anything else -> null. */
  function normDate(value, problems, where) {
    var raw = text(value);
    if (!raw) return null;
    var months = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"];
    var m = raw.match(/^(\d{4})(?:[-/.](\d{1,2}))?$/);
    if (m) {
      var month = m[2] ? parseInt(m[2], 10) : null;
      if (month !== null && (month < 1 || month > 12)) {
        problems.push({ level: "important", text: where + ": month " + month + " is not a month, left empty" });
        return m[1];
      }
      return month ? m[1] + "-" + (month < 10 ? "0" + month : month) : m[1];
    }
    var named = raw.match(/^([A-Za-z]{3,9})\.?\s+(\d{4})$/);
    if (named) {
      var index = months.indexOf(named[1].slice(0, 3).toLowerCase());
      if (index >= 0) return named[2] + "-" + (index + 1 < 10 ? "0" : "") + (index + 1);
    }
    problems.push({ level: "nice", text: where + ': date "' + raw + '" is not YYYY or YYYY-MM, left empty' });
    return null;
  }

  /* ---------------- the prompt ---------------- */

  function buildPrompt(vocabulary) {
    var known = (vocabulary || []).map(function (s) {
      return "- " + s.id + " (" + s.label + ", " + s.category + ")";
    }).join("\n");

    return [
      "You read one CV and return JSON that an academic website is generated from.",
      "You are strict about evidence: the site's promise is that every claim can be traced back",
      "to what the CV says. Nothing here is an opportunity to be helpful by filling a gap.",
      "",
      "Rules, in order of importance:",
      "1. Use only what the CV states. Where a fact is absent, write null and add one line to",
      "   \"gaps\" saying what is missing and where it would go. Never invent a date, an",
      "   institution, a DOI, a number, a co-author, a title or a result.",
      "2. Leave out private data entirely: phone, street address, date of birth, age, ID or",
      "   insurance numbers, marital status, nationality, referee names and their contact",
      "   details, salary. Do not put an email address in links unless the CV presents it as a",
      "   public contact.",
      "3. \"timeline\" holds every education and employment entry, oldest or newest first as given,",
      "   with kind \"education\" or \"employment\", role (the person's role), org, start, end.",
      "   end null means ongoing.",
      "4. \"projects\" groups the CV's papers, talks, posters, grants and analyses into pieces of",
      "   work a reader would call one project. One paper is a project; five papers on the same",
      "   question are one project. Give each a title in plain words, a summary of one or two",
      "   sentences, and a short name of at most 30 characters for tooltips.",
      "5. \"skills\" must reuse these ids where they fit, and only these, unless the CV shows",
      "   something genuinely missing from the list:\n" + known,
      "   A new skill needs a lowercase-hyphenated id, a label, a category (" + CATEGORIES.join(", ") +
        ") and a \"what\" sentence of at most 90 characters",
      "   saying what the thing is, for a reader who does not know the term.",
      "6. Every skill a project uses is a link, and every link takes one \"evidence\" sentence of at",
      "   most 200 characters saying how that skill was used in that project, in the CV's own",
      "   terms. If the CV does not say how, use null - do not paraphrase the title.",
      "7. Every skill id a project lists must exist in \"skills\". Every project must be",
      "   evidenced by at least one paper, talk, grant, dataset or course in the CV.",
      "8. \"artifacts\" are the concrete outputs: type is one of " + ARTIFACT_TYPES.join(", ") +
        ", value is a DOI",
      "   when type is doi, url is a full https address, thumb is null.",
      "9. Return JSON only. No prose, no code fences, no comments.",
      "",
      "Shape:",
      JSON.stringify({
        person: { name: "string", affiliation: "string or null", links: { orcid: "https://orcid.org/…" } },
        timeline: [{ kind: "education|employment", role: "string", org: "string", start: "YYYY-MM", end: "YYYY-MM or null", place: "string or null", note: "string or null" }],
        skills: [{ id: "lowercase-hyphenated", label: "string", category: "language|method|tool|domain|soft", what: "one sentence" }],
        projects: [{
          id: "lowercase-hyphenated", title: "string", short: "string", summary: "string",
          start: "YYYY or YYYY-MM or null", end: "YYYY or YYYY-MM or null",
          skills: ["skill-id"],
          evidence: { "skill-id": "how it was used, or null" },
          artifacts: [{ type: "doi", value: "10.…", title: "string", url: "https://…", thumb: null }]
        }],
        gaps: [{ item: "what is missing", where: "which entry", why: "why it matters" }]
      }, null, 1)
    ].join("\n");
  }

  function buildMessages(cvText, vocabulary) {
    var body = String(cvText || "").slice(0, MAX_CV_CHARS);
    return [
      { role: "system", content: buildPrompt(vocabulary) },
      { role: "user", content: "The CV follows between the markers.\n\n<CV>\n" + body + "\n</CV>" }
    ];
  }

  /* The model may still wrap the JSON, or add a sentence before it. Find the object. */
  function parseModelJson(raw) {
    var s = String(raw || "").trim();
    s = s.replace(/^```(?:json)?\s*/i, "").replace(/```\s*$/, "").trim();
    var start = s.indexOf("{");
    var end = s.lastIndexOf("}");
    if (start < 0 || end <= start) throw new Error("the answer contains no JSON object");
    return JSON.parse(s.slice(start, end + 1));
  }

  /* ---------------- normalising ---------------- */

  function cleanPerson(raw, problems) {
    var source = raw || {};
    var person = { name: text(source.name) || "Your name", affiliation: text(source.affiliation) };
    if (!text(source.affiliation)) {
      problems.push({ level: "important", text: "person: no affiliation in the CV - add one, the sidebar needs it" });
    }
    person.links = {};
    var links = source.links || {};
    Object.keys(links).forEach(function (key) {
      if (PRIVATE.test(key)) {
        problems.push({ level: "important", text: "person: left out the private field \"" + key + "\"" });
        return;
      }
      var value = text(links[key]);
      if (!value) return;
      if (key === "email") {
        problems.push({ level: "important", text: "person: email left out by default - add it to content/person.yml if you want it public" });
        return;
      }
      person.links[key] = value;
    });
    return person;
  }

  function cleanTimeline(raw, problems) {
    return (Array.isArray(raw) ? raw : []).map(function (entry, index) {
      var role = text(entry.role);
      var org = text(entry.org);
      var kind = entry.kind === "education" ? "education" : entry.kind === "employment" ? "employment" : null;
      var where = "timeline[" + index + "] " + (role || "?") + " at " + (org || "?");
      if (!kind) {
        problems.push({ level: "blocking", text: where + ": kind is neither education nor employment, entry dropped" });
        return null;
      }
      if (!role || !org) {
        problems.push({ level: "blocking", text: where + ": role or org missing, entry dropped" });
        return null;
      }
      return {
        kind: kind,
        role: role,
        org: org,
        start: normDate(entry.start, problems, where),
        end: entry.end === null || entry.end === undefined || text(entry.end) === null
          ? null : normDate(entry.end, problems, where),
        place: text(entry.place),
        url: text(entry.url),
        note: text(entry.note)
      };
    }).filter(Boolean);
  }

  /* The vocabulary is closed, but a CV can genuinely show something new (Python, say). A new
     skill is kept and flagged rather than dropped: the reader sees it, and A decides whether it
     enters content/skills.yml. */
  function cleanSkills(raw, vocabulary, problems) {
    var known = {};
    (vocabulary || []).forEach(function (skill) { known[skill.id] = true; });

    var skills = (vocabulary || []).map(function (skill) {
      return { id: skill.id, label: skill.label, category: skill.category, what: text(skill.what) || "" };
    });

    (Array.isArray(raw) ? raw : []).forEach(function (entry) {
      var id = slug(entry.id || entry.label);
      if (!id) return;
      if (known[id]) {
        var existing = skills.filter(function (s) { return s.id === id; })[0];
        if (existing) {
          existing.label = text(entry.label) || existing.label;
          existing.what = text(entry.what) || existing.what;
        }
        return;
      }
      var category = CATEGORIES.indexOf(entry.category) >= 0 ? entry.category : "method";
      if (CATEGORIES.indexOf(entry.category) < 0) {
        problems.push({ level: "nice", text: "skill " + id + ": category \"" + entry.category + "\" is not one of " + CATEGORIES.join("/") + ", filed under method" });
      }
      var what = text(entry.what) || "";
      if (!what) {
        problems.push({ level: "important", text: "skill " + id + ": no one-line \"what it is\" - the hover preview will be empty" });
      }
      known[id] = true;
      skills.push({ id: id, label: text(entry.label) || id, category: category, what: what, isNew: true });
      problems.push({ level: "important", text: "skill " + id + " is not in content/skills.yml yet: add it there, or delete it from the project" });
    });
    return skills;
  }

  function cleanArtifacts(raw, problems, where) {
    return (Array.isArray(raw) ? raw : []).map(function (entry) {
      var type = ARTIFACT_TYPES.indexOf(entry.type) >= 0 ? entry.type : "other";
      var value = text(entry.value);
      var url = text(entry.url);
      if (url && !/^https:\/\//i.test(url)) {
        problems.push({ level: "important", text: where + ": held back a link that is not https: " + url });
        url = null;
      }
      if (type === "doi" && value && !/^10\.\d{4,9}\//.test(value)) {
        problems.push({ level: "important", text: where + ": \"" + value + "\" does not look like a DOI" });
      }
      return { type: type, value: value, title: text(entry.title), url: url, thumb: null };
    }).filter(function (artifact) { return artifact.value || artifact.url; });
  }

  function cleanProjects(raw, skills, problems) {
    var byId = {};
    skills.forEach(function (s) { byId[s.id] = s; });
    var seen = {};

    return (Array.isArray(raw) ? raw : []).map(function (entry, index) {
      var title = text(entry.title);
      if (!title) {
        problems.push({ level: "blocking", text: "projects[" + index + "]: no title, dropped" });
        return null;
      }
      var id = slug(entry.id || title);
      if (seen[id]) {
        problems.push({ level: "important", text: "project " + id + ": two projects share this id, the second is dropped" });
        return null;
      }
      seen[id] = true;
      var where = "project " + id;

      var used = [];
      (Array.isArray(entry.skills) ? entry.skills : []).forEach(function (skill) {
        var sid = slug(typeof skill === "string" ? skill : skill.id);
        if (!sid) return;
        if (!byId[sid]) {
          problems.push({ level: "important", text: where + ": uses skill " + sid + " which is not in the vocabulary; link ignored" });
          return;
        }
        if (used.indexOf(sid) < 0) used.push(sid);
      });

      var notes = entry.evidence || {};
      var evidence = {};
      used.forEach(function (sid) {
        var sentence = text(notes[sid]);
        evidence[sid] = sentence;
        if (!sentence) {
          problems.push({ level: "nice", text: where + " / " + sid + ": no sentence on how it was used - hover will say so" });
        }
      });

      var summary = text(entry.summary) || "";
      if (!summary) problems.push({ level: "important", text: where + ": no summary - the project page needs one" });

      return {
        id: id,
        title: title,
        short: text(entry.short) || title.slice(0, 30),
        summary: summary,
        start: normDate(entry.start, problems, where),
        end: entry.end === null || entry.end === undefined || text(entry.end) === null
          ? null : normDate(entry.end, problems, where),
        skills: used,
        evidence: evidence,
        artifacts: cleanArtifacts(entry.artifacts, problems, where)
      };
    }).filter(Boolean);
  }

  function normalise(raw, vocabulary) {
    var problems = [];
    var person = cleanPerson(raw.person, problems);
    var timeline = cleanTimeline(raw.timeline, problems);
    var skills = cleanSkills(raw.skills, vocabulary, problems);
    var projects = cleanProjects(raw.projects, skills, problems);

    if (!timeline.length) problems.push({ level: "blocking", text: "no education or employment entries survived: the timeline would be empty" });
    if (!projects.length) problems.push({ level: "blocking", text: "no projects survived: the graph would be empty" });

    var edges = [];
    projects.forEach(function (project) {
      project.skills.forEach(function (skillId) {
        edges.push({ skill: skillId, project: project.id, weight: 1, evidence: project.evidence[skillId] || null });
      });
    });

    /* a skill nothing uses is not drawn: say so instead of leaving a floating node */
    var used = {};
    edges.forEach(function (edge) { used[edge.skill] = true; });
    var unused = skills.filter(function (s) { return !used[s.id]; });
    unused.forEach(function (s) {
      problems.push({ level: "nice", text: "skill " + s.id + " is not used by any project: it will not appear on the graph" });
    });

    (Array.isArray(raw.gaps) ? raw.gaps : []).forEach(function (gap) {
      var line = typeof gap === "string" ? gap : [text(gap.item), text(gap.where), text(gap.why)].filter(Boolean).join(" - ");
      if (line) problems.push({ level: "important", text: "the CV does not say: " + line });
    });

    var level = problems.some(function (p) { return p.level === "blocking"; }) ? "blocking"
      : problems.some(function (p) { return p.level === "important"; }) ? "important" : "ok";

    return {
      site: {
        version: 1,
        person: person,
        timeline: timeline,
        skills: skills.filter(function (s) { return used[s.id] || !s.isNew; }),
        projects: projects.map(function (p) {
          var copy = {};
          Object.keys(p).forEach(function (key) { if (key !== "evidence") copy[key] = p[key]; });
          copy.page = "projects/" + p.id + ".html";
          return copy;
        }),
        edges: edges
      },
      problems: problems,
      level: level
    };
  }

  /* ---------------- the graph the page draws ---------------- */

  function toGraph(site) {
    var skills = site.skills || [];
    var projects = site.projects || [];
    var edges = site.edges || [];

    var degree = {};
    var projectsOf = {};
    edges.forEach(function (edge) {
      degree[edge.skill] = (degree[edge.skill] || 0) + 1;
      (projectsOf[edge.skill] = projectsOf[edge.skill] || []).push(edge.project);
    });
    var skillsOf = {};
    projects.forEach(function (project) { skillsOf[project.id] = project.skills || []; });

    return {
      meta: {
        person: (site.person || {}).name || "",
        version: site.version || 1,
        counts: {
          skills: skills.length,
          projects: projects.length,
          links: edges.length,
          with_evidence: edges.filter(function (e) { return e.evidence; }).length
        }
      },
      nodes: skills.map(function (skill) {
        return {
          id: "skill:" + skill.id,
          label: skill.label,
          kind: "skill",
          category: skill.category,
          what: skill.what || "",
          degree: degree[skill.id] || 0,
          projects: projectsOf[skill.id] || []
        };
      }).concat(projects.map(function (project) {
        return {
          id: "project:" + project.id,
          label: project.title,
          short: project.short || project.title,
          kind: "project",
          summary: project.summary || "",
          start: project.start || null,
          end: project.end || null,
          page: project.page || null,
          skills: skillsOf[project.id] || [],
          artifacts: (project.artifacts || []).length
        };
      })),
      edges: edges.map(function (edge) {
        return {
          id: edge.skill + "--" + edge.project,
          source: "skill:" + edge.skill,
          target: "project:" + edge.project,
          weight: edge.weight || 1,
          evidence: edge.evidence || null
        };
      })
    };
  }

  /* ---------------- YAML, so the result can go straight into content/ ---------------- */

  function scalar(value) {
    if (value === null || value === undefined) return "null";
    if (typeof value === "number" || typeof value === "boolean") return String(value);
    var s = String(value);
    if (s === "") return '""';
    if (/^[A-Za-z0-9][A-Za-z0-9 .,()/+&'’%-]*$/.test(s) && !/^(true|false|null|yes|no|on|off)$/i.test(s) &&
        !/^\s|\s$/.test(s) && s.indexOf(": ") < 0 && s.indexOf(" #") < 0) {
      return s;
    }
    return JSON.stringify(s);
  }

  function toYaml(value, indent) {
    var pad = indent || "";
    var next = pad + "  ";

    if (Array.isArray(value)) {
      if (!value.length) return "[]";
      return value.map(function (item) {
        if (item && typeof item === "object" && !Array.isArray(item)) {
          var body = toYaml(item, next);
          var lines = body.split("\n");
          return pad + "- " + lines[0].trimStart() + (lines.length > 1 ? "\n" + lines.slice(1).join("\n") : "");
        }
        return pad + "- " + scalar(item);
      }).join("\n");
    }
    if (value && typeof value === "object") {
      var keys = Object.keys(value);
      if (!keys.length) return "{}";
      return keys.map(function (key) {
        var item = value[key];
        if (item && typeof item === "object") {
          var inner = toYaml(item, next);
          var head = pad + key + ":";
          if (Array.isArray(item) && item.length === 0) return head + " []";
          if (!Array.isArray(item) && Object.keys(item).length === 0) return head + " {}";
          return head + "\n" + inner;
        }
        return pad + key + ": " + scalar(item);
      }).join("\n");
    }
    return pad + scalar(value);
  }

  /* The files the repository eats: content/*.yml and build/site-data.json. */
  function files(site) {
    var out = [];
    out.push({ name: "content/person.yml", text: toYaml(site.person) + "\n" });
    out.push({ name: "content/timeline.yml", text: "# education and employment, in display order\n" + toYaml(site.timeline) + "\n" });
    out.push({ name: "content/skills.yml", text: "# the closed vocabulary: every id used by a project must appear here\n" + toYaml(site.skills) + "\n" });
    (site.projects || []).forEach(function (project) {
      var body = {
        id: project.id, title: project.title, short: project.short, summary: project.summary,
        start: project.start, end: project.end, page: project.page,
        skills: project.skills,
        evidence: (function () {
          var notes = {};
          (site.edges || []).forEach(function (edge) {
            if (edge.project === project.id && edge.evidence) notes[edge.skill] = edge.evidence;
          });
          return notes;
        })(),
        artifacts: project.artifacts
      };
      out.push({ name: "content/projects/" + project.id + ".yml", text: toYaml(body) + "\n" });
    });
    out.push({ name: "build/site-data.json", text: JSON.stringify(site, null, 2) + "\n" });
    out.push({ name: "graph.json", text: JSON.stringify(toGraph(site), null, 1) + "\n" });
    return out;
  }


  /* ---------------- reading a document, in the browser, with no server ----------------
     Every format a CV arrives in, handled without a dependency except pdf.js, which is used when
     it is there and skipped when it is not. */

  function bytesToLatin1(bytes) {
    var out = "";
    var step = 8192;
    for (var i = 0; i < bytes.length; i += step) {
      out += String.fromCharCode.apply(null, bytes.subarray(i, i + step));
    }
    return out;
  }

  function decodeText(bytes) {
    var utf8 = new TextDecoder("utf-8").decode(bytes);
    /* Word's "UTF-16" XML exports and old .txt files are not always UTF-8; the replacement
       character count tells us, and UTF-16 is the other usual case. */
    if (utf8.indexOf("\uFFFD") >= 0 && bytes.length > 1) {
      var guess = new TextDecoder("windows-1252").decode(bytes);
      if (guess.indexOf("\uFFFD") < guess.length) return guess;
    }
    return utf8;
  }

  function xmlToText(xml) {
    /* Paragraph and line-break elements become newlines; everything else is stripped. The
       earlier version turned "<text:p>" into "<text:p " and the tag stripper then ate the whole
       paragraph - a reminder that rewriting markup by regex is only safe when the tags stay
       well formed. */
    return String(xml)
      .replace(/<\/(?:w|text):p\s*>/g, "\n")
      .replace(/<(?:w|text):p\b[^>]*>/g, "\n")
      .replace(/<(?:w|text):br\b[^>]*\/?>/g, "\n")
      .replace(/<(?:w|text):tab\b[^>]*\/?>/g, "\t")
      .replace(/<\/(?:w|text):h\d\s*>/g, "\n")
      .replace(/<[^>]+>/g, " ")
      .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"')
      .replace(/&apos;/g, "'")
      .replace(/&#(\d+);/g, function (m, code) { return String.fromCharCode(parseInt(code, 10)); })
      .replace(/&#x([0-9a-f]+);/gi, function (m, hex) { return String.fromCharCode(parseInt(hex, 16)); })
      .replace(/&amp;/g, "&")
      .replace(/[ \t]+/g, " ")
      .replace(/ *\n */g, "\n")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  function htmlToText(html) {
    return xmlToText(String(html)
      .replace(/<script[\s\S]*?<\/script>/gi, " ")
      .replace(/<style[\s\S]*?<\/style>/gi, " ")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/(p|div|li|h[1-6]|tr)>/gi, "\n"));
  }

  function rtfToText(rtf) {
    return String(rtf)
      .replace(/\\'([0-9a-f]{2})/gi, function (m, hex) { return String.fromCharCode(parseInt(hex, 16)); })
      .replace(/\\u(-?\d+)\??/g, function (m, code) {
        var value = parseInt(code, 10);
        return String.fromCharCode(value < 0 ? value + 65536 : value);
      })
      .replace(/\\par[d]?\b/g, "\n")
      .replace(/\\line\b/g, "\n")
      .replace(/\\tab\b/g, "\t")
      .replace(/\\[*\\][a-z]+-?\d*\s?/gi, "")
      .replace(/[{}]/g, "")
      .replace(/\n{3,}/g, "\n\n")
      .trim();
  }

  /* ---- a zip, read without a library (docx and odt are zips) ---- */

  function inflateRaw(bytes) {
    if (typeof DecompressionStream !== "function") {
      return Promise.reject(new Error("this browser cannot unzip a .docx (no DecompressionStream); "
        + "paste the text instead"));
    }
    var stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
    return new Response(stream).arrayBuffer().then(function (buffer) { return new Uint8Array(buffer); });
  }

  function unzipEntry(bytes, wanted) {
    var view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
    var eocd = -1;
    for (var i = bytes.length - 22; i >= 0 && i > bytes.length - 66000; i--) {
      if (view.getUint32(i, true) === 0x06054b50) { eocd = i; break; }
    }
    if (eocd < 0) return Promise.reject(new Error("not a zip file"));
    var count = view.getUint16(eocd + 10, true);
    var offset = view.getUint32(eocd + 16, true);

    for (var n = 0; n < count; n++) {
      if (view.getUint32(offset, true) !== 0x02014b50) break;
      var method = view.getUint16(offset + 10, true);
      var compressed = view.getUint32(offset + 20, true);
      var nameLength = view.getUint16(offset + 28, true);
      var extraLength = view.getUint16(offset + 30, true);
      var commentLength = view.getUint16(offset + 32, true);
      var localOffset = view.getUint32(offset + 42, true);
      var name = decodeText(bytes.subarray(offset + 46, offset + 46 + nameLength));
      if (name === wanted) {
        var localName = view.getUint16(localOffset + 26, true);
        var localExtra = view.getUint16(localOffset + 28, true);
        var start = localOffset + 30 + localName + localExtra;
        var chunk = bytes.subarray(start, start + compressed);
        return method === 0 ? Promise.resolve(chunk) : inflateRaw(chunk);
      }
      offset += 46 + nameLength + extraLength + commentLength;
    }
    return Promise.reject(new Error("the archive has no " + wanted + ": is it really that file type?"));
  }

  /* ---- text out of PDF content streams, without pdf.js ----
     The fallback, for when pdf.js is missing or refuses a file. PDFs keep text as literal strings
     ("…") Tj or hex strings <…> Tj inside content streams, usually deflated. This finds the
     streams, inflates what it can, and reads the strings in order. It cannot resolve a font's own
     encoding, so a PDF with subset CID fonts comes out garbled - pdf.js is tried first for that
     reason, and the caller can tell the difference by the amount of text it got. */

  function pdfStringsIn(content) {
    var lines = [];
    var current = "";
    var push = function () {
      var line = current.replace(/\s+$/, "");
      if (line.trim()) lines.push(line.trim());
      current = "";
    };
    var i = 0;
    while (i < content.length) {
      var ch = content[i];
      if (ch === "(") {
        i += 1;
        var text = "";
        var depth = 0;
        while (i < content.length) {
          var c = content[i];
          if (c === "\\") {
            var next = content[i + 1];
            if (next === "n") { text += "\n"; i += 2; continue; }
            if (next === "r") { text += "\r"; i += 2; continue; }
            if (next === "t") { text += "\t"; i += 2; continue; }
            if (next === "(" || next === ")" || next === "\\") { text += next; i += 2; continue; }
            var octal = content.slice(i + 1, i + 4).match(/^[0-7]{1,3}/);
            if (octal) { text += String.fromCharCode(parseInt(octal[0], 8)); i += 1 + octal[0].length; continue; }
            i += 2;
            continue;
          }
          if (c === "(") { depth += 1; text += c; i += 1; continue; }
          if (c === ")") {
            if (depth === 0) { i += 1; break; }
            depth -= 1; text += c; i += 1; continue;
          }
          text += c; i += 1;
        }
        current += text;
        continue;
      }
      if (ch === "<" && content[i + 1] !== "<") {
        var close = content.indexOf(">", i + 1);
        if (close < 0) break;
        var hex = content.slice(i + 1, close).replace(/\s+/g, "");
        var chars = "";
        if (hex.length % 4 === 0) {
          for (var k = 0; k < hex.length; k += 4) {
            var code = parseInt(hex.slice(k, k + 4), 16);
            if (code) chars += String.fromCharCode(code);
          }
        } else {
          for (var h = 0; h < hex.length; h += 2) chars += String.fromCharCode(parseInt(hex.slice(h, h + 2), 16));
        }
        current += chars;
        i = close + 1;
        continue;
      }
      if (content.startsWith("Td", i) || content.startsWith("TD", i) ||
          content.startsWith("T*", i) || content.startsWith("ET", i) ||
          content.startsWith("TJ", i) || content[i] === "'") {
        push();
        i += 2;
        continue;
      }
      i += 1;
    }
    push();
    return lines;
  }

  function pdfCrudeText(bytes) {
    var latin = bytesToLatin1(bytes);
    var jobs = [];
    var cursor = 0;
    while (true) {
      var streamAt = latin.indexOf("stream", cursor);
      if (streamAt < 0) break;
      var dataStart = streamAt + 6;
      if (latin.slice(streamAt, dataStart + 1).indexOf("\r\n") > 0) dataStart += 2;
      else if (latin[dataStart] === "\n" || latin[dataStart] === "\r") dataStart += 1;
      var dataEnd = latin.indexOf("endstream", dataStart);
      if (dataEnd < 0) break;
      var chunk = bytes.subarray(dataStart, dataEnd);
      var head = latin.slice(Math.max(0, streamAt - 400), streamAt);
      cursor = dataEnd + 9;
      if (/\/Subtype\s*\/Image|\/DCTDecode|\/JPXDecode/.test(head)) continue;
      jobs.push(chunk);
    }

    var lines = [];
    var chain = Promise.resolve();
    jobs.forEach(function (chunk) {
      chain = chain.then(function () {
        return inflateRaw(chunk).catch(function () { return chunk; });
      }).then(function (plain) {
        pdfStringsIn(bytesToLatin1(plain)).forEach(function (line) {
          var printable = line.replace(/[^\x20-\x7E\xA0-\xFF]/g, "").length / Math.max(1, line.length);
          if (printable > 0.75 && /[A-Za-z]{2}/.test(line)) lines.push(line);
        });
      });
    });
    return chain.then(function () { return lines.join("\n").trim(); });
  }

  /* One entry point for every file the user can drop on the page. */
  function readDocument(options) {
    var name = String(options.name || "").toLowerCase();
    var bytes = options.bytes;
    var pdfjs = options.pdfjs || null;

    if (/\.pdf$/.test(name)) {
      var viaPdfjs = pdfjs && bytes ? Promise.resolve().then(function () {
        return pdfjs.getDocument({ data: bytes.slice(0), isEvalSupported: false }).promise;
      }).then(function (doc) {
        var pages = Math.min(doc.numPages, 30);
        var texts = [];
        var chain = Promise.resolve();
        for (var page = 1; page <= pages; page += 1) {
          (function (number) {
            chain = chain.then(function () {
              return doc.getPage(number).then(function (p) { return p.getTextContent(); });
            }).then(function (content) {
              var line = [];
              content.items.forEach(function (item) {
                if (typeof item.str !== "string") return;
                line.push(item.str);
                if (item.hasEOL) { texts.push(line.join("")); line = []; }
              });
              if (line.length) texts.push(line.join(""));
              texts.push("");
            });
          })(page);
        }
        return chain.then(function () { return texts.join("\n"); });
      }).catch(function () { return ""; }) : Promise.resolve("");

      return viaPdfjs.then(function (text) {
        if (text && text.trim().length >= 40) return { text: text, via: "pdf.js" };
        return pdfCrudeText(bytes).then(function (fallback) {
          if (text && text.trim().length >= fallback.trim().length) {
            return { text: text, via: "pdf.js (little text: a scanned PDF?)" };
          }
          if (!fallback.trim()) {
            throw new Error("no text came out of this PDF, which is what a scanned page looks like; "
              + "paste the text instead");
          }
          return { text: fallback, via: "the built-in reader (pdf.js found little)" };
        });
      });
    }

    if (/\.docx$/.test(name)) {
      return unzipEntry(bytes, "word/document.xml")
        .then(function (data) { return { text: xmlToText(decodeText(data)), via: "word/document.xml" }; });
    }
    if (/\.odt$/.test(name)) {
      return unzipEntry(bytes, "content.xml")
        .then(function (data) { return { text: xmlToText(decodeText(data)), via: "content.xml" }; });
    }
    if (/\.rtf$/.test(name)) return Promise.resolve({ text: rtfToText(decodeText(bytes)), via: "rtf" });
    if (/\.(html|htm)$/.test(name)) return Promise.resolve({ text: htmlToText(decodeText(bytes)), via: "html" });
    if (/\.doc$/.test(name)) {
      return Promise.reject(new Error("old .doc files are a binary format this page cannot read; "
        + "open it in Word or LibreOffice and save as .docx or PDF"));
    }
    return Promise.resolve({ text: decodeText(bytes), via: "plain text" });
  }

  function counts(site) {
    var problems = { blocking: 0, important: 0, nice: 0 };
    return {
      timeline: (site.timeline || []).length,
      skills: (site.skills || []).length,
      projects: (site.projects || []).length,
      links: (site.edges || []).length,
      withEvidence: (site.edges || []).filter(function (e) { return e.evidence; }).length,
      problems: problems
    };
  }

  return {
    CATEGORIES: CATEGORIES,
    ARTIFACT_TYPES: ARTIFACT_TYPES,
    slug: slug,
    normDate: normDate,
    buildPrompt: buildPrompt,
    buildMessages: buildMessages,
    parseModelJson: parseModelJson,
    normalise: normalise,
    toGraph: toGraph,
    toYaml: toYaml,
    files: files,
    counts: counts,
    readDocument: readDocument,
    pdfCrudeText: pdfCrudeText,
    unzipEntry: unzipEntry,
    xmlToText: xmlToText,
    rtfToText: rtfToText,
    htmlToText: htmlToText,
    decodeText: decodeText
  };
});
