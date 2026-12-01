# Looking up what the CV does not print: DOIs, ORCID, GitHub

Artifacts are what make a project page worth reading — a paper, a poster, code. A CV usually
names them without giving a link, so someone has to resolve them. Do it in this order, and stop
as soon as you have the answer.

## 1. The PDF's own link annotations, first

The CV's author already hyperlinked the paper. `page.hyperlinks` (see SKILL.md, step 1) hands you
`https://doi.org/10.xxxx/...` for free, with no network call and no chance of picking the wrong
paper. Whatever is there is finished: do not "improve" it with a search.

## 2. Crossref, by title, one at a time

```python
import json, urllib.parse, urllib.request, time
q = urllib.parse.urlencode({
    "query.bibliographic": "the full paper title, nothing else",
    "rows": 1,
    "select": "DOI,title,issued",
})
req = urllib.request.Request("https://api.crossref.org/works?" + q,
                             headers={"User-Agent": "cv-to-site/1.0 (mailto:you@example.org)"})
with urllib.request.urlopen(req, timeout=40) as r:
    item = json.load(r)["message"]["items"][0]
print(item["DOI"], item["title"][0][:70])
```

Rules that come from experience:

- **Title only, never the author's name.** The workshop's rule is that nothing personal goes into
  an API query; a title identifies the paper on its own.
- **One request per second at most**, and **expect 429**. Crossref throttles by internet address,
  and every workspace in the workshop shares one. On 429: sleep 5–6 s, retry twice, then move on.
  Half the lookups in one real run came back 429 on the first attempt and succeeded on the third.
- **Check the year and the journal before you accept a hit.** `rows: 1` returns the best guess,
  not the right paper; a near-identical title by another group is a silent, plausible lie on the
  site.
- If Crossref has nothing, try Europe PMC (`/search?query=TITLE:"..."&format=json`) or OpenAlex.
  If they also have nothing, **stop and write it down** — `docs/DATA-NOTES.md`, under "DOIs", as
  `not found`, plus the citation as the CV gives it. Leave the artifact out or give it no URL;
  never construct a DOI from a volume and an article number because it looks right.

## 3. ORCID and GitHub

- The ORCID iD is normally in the CV's link annotations. If not, it is a PubMed/Crossref-author
  lookup — but this is C's `scripts/fetch_orcid.py` to run, not yours to hand-collect.
- GitHub: ask the user once, in round 4. There is no reliable way to find a person's account from
  a CV, and guessing publishes somebody else's repositories.

## 4. Write down what you did, not just the result

`docs/DATA-NOTES.md` gets one line per batch: date, method (annotation / Crossref / Europe PMC),
and what failed. The next person needs to know that a missing DOI is a failed lookup and not an
oversight, and that a DOI that is present was verified rather than guessed.
