# Skill normalisation: the vocabulary that keeps the graph readable

The graph is only useful if one concept is one dot. An LLM reading a CV will happily produce
"Python", "python", "Python (advanced)", "programming in Python" and "scripting" as five
skills, and the graph becomes a cloud of near-duplicates that says nothing.

## Procedure

1. Collect every skill-ish string from the CV: skill lists, tool names inside job descriptions,
   methods inside project paragraphs, publications' methods.
2. Cluster them: same concept? same level of abstraction? Decide with the tree below.
3. Propose the table to the user in one message: *this is the vocabulary I'll use, these are the
   strings it merges — anything wrong?* One message, not twenty questions.
4. Write `content/skills.yml` only after the user agrees.

## Category: the decision tree

Ask in this order, stop at the first yes:

1. Is it a programming or query language the person writes? → `language`
2. Is it a statistical, computational or analytical technique? → `method`
3. Is it named software the person operates? → `tool`
4. Is it a subject area the person knows about? → `domain`
5. Is it about working with people, writing, organising, teaching? → `soft`

| String on the CV | id | category | Why |
|---|---|---|---|
| Python, R, SQL, Bash | `python`, `r`, `sql`, `bash` | language | A language, even though R is also software |
| Bayesian inference, mixed models, survival analysis | `bayesian-inference`, `mixed-models` | method | Technique |
| Git, Docker, ArcGIS, QGIS, LaTeX | `git`, `docker`, `arcgis` | tool | Software operated |
| Remote sensing, phylogenetics, epidemiology | `remote-sensing` | domain | Subject knowledge |
| Remote sensing *analysis with Sentinel-2* | `remote-sensing` + `sentinel-2`? | — | Only split if both matter to a project. Usually not. |
| Science communication, teaching, supervision, project management | `science-communication`, `teaching` | soft | Working with people |
| Statistics | `statistics` | method | Not "maths", not "data analysis" — pick one |

**The usual confusions:** `gis` is a domain or a tool depending on the sentence (mapping is a
domain; ArcGIS is the tool — list `gis` and `arcgis` separately only if both appear); `python`
is a language while `scikit-learn` is a library — do not list libraries as skills unless a
project is really about them; `data-analysis` and `statistics` overlap, keep one.

## Merge, do not multiply

| Merge into one | Never keep separately |
|---|---|
| `machine-learning` | ML, machine learning, statistical learning, deep learning (unless DL is a project's core) |
| `statistics` | statistical analysis, statistical modelling, applied statistics |
| `python` | python3, Python programming, scripting in Python |
| `data-visualisation` | plotting, visualisation, charts, matplotlib (unless plotting is the point) |
| `science-communication` | outreach, public engagement, presenting |

## Size

Aim for **8 to 20 skills**. Under 8 and the graph has nothing to say; over 20 and it is a
hairball no visitor reads. If the CV lists 40, merge upward to the level a colleague would
name in conversation, and put the detail in the project page prose, where it belongs.

## Exclude, and say why

Out of the graph, but possibly in the page text: Microsoft Office, "teamwork", "hard-working",
"detail-oriented", driving licences, "fast learner", language levels (unless languages are
relevant to the field — then a `domain` node per language, e.g. `german`).

The test: *would a supervisor reading the graph learn something?* "Teamwork" teaches nothing.

## Evidence: every node must touch a project

A skill that no project uses is an orphan. On the graph it is a floating dot; in the gap report
it is an open question. Two ways out, both honest:

- attach it to the project where it was actually used (ask which), or
- remove it from `skills.yml` (a skill nobody can point to is a claim, not a fact).

A skill used by exactly one project is fine, but weak: it is worth asking once whether there is
a second project where it was used.

## Ids never change

`id` is the key other files point at. Once a project uses `machine-learning`, that string is
permanent. `label` can change freely ("Machine learning" → "Machine Learning" → "ML"), and so
can `category` if you were wrong. Never rename an id to "fix" a typo: add the new one, move the
projects, delete the old one, and re-run the validator to prove nothing dangles.
