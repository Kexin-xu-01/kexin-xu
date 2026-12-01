# The interview: what to ask, in what order

The CV is a partial record. This interview fills the gaps, and it is where an otherwise
mechanical conversion becomes a website somebody recognises as their own.

## The rules that keep the interview alive

1. **Five questions per message, maximum.** Numbered. In one batch. Then wait.
2. **Only what the CV does not already say.** Read `data/cv-text.txt` before asking. Asking
   something the CV answers tells the user you did not read it, and they stop answering.
3. **Every question has a default and an exit.** "If you'd rather not say, I'll leave it out and
   note it as open."
4. **Never ask for what the schema cannot hold.** No "tell me about yourself" — that is prose
   you draft from the CV in step 7, not a question.
5. **Show the reconstruction, do not interrogate about method.** "Here is the timeline I read
   from your CV — is entry 3's end date right?" beats "how should I parse your date ranges?"
6. **One follow-up, with options.** Vague answer → offer concrete choices taken from the CV.
7. **Stop when the user stops.** Remaining gaps become `null` and stay in `reports/gaps.md`.
   An incomplete honest site beats an abandoned complete one.
8. **"Defaults" is an answer.** A user who replies "defaults" to five questions, or to all four
   rounds, has decided — write it into `docs/DATA-NOTES.md` as such and move on. It only holds
   up if every default you offered was the conservative one: gaps stay empty, no email, no
   unpublished paper, no invented date, no unevidenced skill. Then say which items are now
   settled by that decision and which are still listed as open, so nobody mistakes a defaulted
   gap for a fact.

## Round 1 — timeline facts (blocking)

Ask only the entries the gap report flags. Typical five:

1. "The PhD entry says 2021 – present: still ongoing, or did it end this year? If so, which month?"
2. "Entry 2 (Research Assistant) has no start month — do you remember it, or shall I use just the year?"
3. "There is a gap between Aug 2020 and Sep 2021 with nothing in it. Do you want something there
   (work, leave, caring, travel), or leave it empty?"
4. "You list a Teaching Assistant role at the same time as the MSc. Was it part-time alongside
   the degree? If yes I'll note it on the entry."
5. "Should the PhD appear as education only, or also as a job (many countries treat it as both)?"

→ writes `timeline[]`, `role`, `org`, `start`, `end`, `note`.

## Round 2 — projects (the important round)

1. "These lines look like separate projects: A, B, C. Is that right, or are some of them one project?"
2. "For project A: what came out of it — a paper, a poster, code, a dataset? I can look up the
   DOI if you give it."
3. "Which three of these would you want a visitor to see first?"
4. "For project B I only have one line. What was the problem, and what was your part in it?"
5. "Is there a project that is not on the CV at all but should be on the site?"

→ writes `content/projects/<id>.yml` and `<id>.md`; artifacts with `type`, `value`, `url`.

## Round 3 — skills

1. "Here is the vocabulary I propose (table). Anything merged wrongly, or missing?"
2. "Which project did *X* belong to? It is in your skill list but no project uses it."
3. "I found *Y* in a project description but not in your skill list — should it become a node?"
4. "Are there skills you would rather not show publicly? I can leave them out."
5. "Should the graph include soft skills (teaching, communication) or only technical ones?"

→ writes `content/skills.yml`, `projects[].skills`, and therefore `edges`.

## Round 4 — enrichment (optional, never blocking)

1. "Your ORCID? With it I can pull your publication list automatically, and it replaces Google
   Scholar, which has no API."
2. "GitHub user? I can list your public repositories and attach the relevant ones to projects."
3. "Do you have posters or talk slides as PDF or PowerPoint? Drop them in the project files;
   big files go in `data/` or `shared/`, not in git."
4. "A LinkedIn profile link for the contact bar? There is no API, so it stays a manual link."
5. "Should the site show an email address? It will be scraped; I can omit it or obfuscate it."

→ writes `person.links`, `artifacts`, and C's fetch scripts take over from there.

## Tone

Plain words, no jargon, no praise. "I read three projects from your CV; two questions about
them" — not "Excellent! Let's dive into your impressive journey." The user is a researcher, not
a customer. And when an answer is short, do not fill the silence with invented detail: ask the
one follow-up, then move on.

## Recording answers

Every round, before writing YAML:

```
docs/DATA-NOTES.md
- 2024-01-15, round 1: PhD end = null (still ongoing), user confirmed.
- 2024-01-15, round 1: TA role was part-time, note added.
- 2024-01-15, round 2: projects A and B are one project ("the estuary work").
```

This is the audit trail: the CV says one thing, the user said another, and the notes say who won.
