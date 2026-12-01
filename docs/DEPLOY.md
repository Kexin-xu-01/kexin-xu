# Deploying the site

The site is published with **GitHub Pages**, from a copy of this repository on GitHub.
`https://<user>.github.io/<repo>/` shows whatever is on that copy's `main` branch.

**The group's git server stays the source of truth.** GitHub is only where the finished
site is rendered and served. Nothing is ever edited there.

## How a page gets published

```
edit on your branch  ->  merge into main  ->  push main to the GitHub copy
     (git.gcp.pupe.dk)                          (github.com)
                                                      |
                        .github/workflows/publish.yml runs on GitHub
                                                      |
                        assemble data -> quarto render -> _site -> published
```

`build/site-data.json` is generated, never committed, so the workflow makes it: from
`content/` when that has real content, and from `examples/sample-data.json` while
`content/` still holds the TODO templates. A public page should not read
"TODO your full name". `quarto render` then builds `_site/`, and GitHub serves it.

Anything that fails — the data not validating, Quarto not rendering — stops the
publication and leaves the previous version live. That is on purpose.

## The one-time setup

Done once, by hand, in a browser:

1. Create a **public** repository on GitHub (Pages on a private repository needs a paid
   plan; a public site is public anyway). Any name: `<user>.github.io` publishes at the
   address root, any other name publishes at `https://<user>.github.io/<repo>/`.
2. In that repository: **Settings -> Pages -> Source: "GitHub Actions"**.
3. Give this workspace a way to push to it, without pasting any token into a chat:
   either run `gh auth login` in the terminal here, or add an *access token* to this
   workspace's git credentials by hand. A token is a password: it never goes into a
   file in the repository, into a commit, or into the chat.

Nothing else: there is no `gh-pages` branch to keep in sync and no publish step to
remember. The workflow file itself is `publish.yml` here.

## Publishing a new version

On the group's git server, `main` is merged as usual. Then that `main` is pushed to the
GitHub copy:

```bash
git push github main
```

Two ways to keep the GitHub copy up to date, pick one:

- **By hand**, as above, after each merge into `main`. Simple, and nothing happens
  without someone deciding it should.
- **A push mirror**: in the group's Forgejo repository, Settings -> Mirroring pushes
  every change to GitHub automatically. Less to remember, but then every push to `main`
  is published within a minute — including a half-finished merge.

Recommendation: by hand until the site is real, a mirror afterwards if the group wants
it. A public page is a statement about a person: it should not change by accident.

## Privacy, before anything real is published

GitHub Pages is public and search engines will find it. Rules, from `docs/CONTRACT.md`:

- The CV is a seed, never published as a file. Only the text A puts in `content/` is.
- No phone number, home address, date of birth, ID number or referee contact details.
- A CV in `data/` or `shared/` is **not** in git, so it is not on GitHub either. Keep it
  that way: `data/` and `shared/` never contain anything the site publishes directly.
- Run `python scripts/validate_data.py --data build/site-data.json` and read
  `reports/gaps.md` before the first real publication, and look at the rendered page.

## If it breaks

- **The site shows an older version.** The workflow failed. GitHub -> the repository ->
  Actions -> the last red run: the failing step is the one in the log.
- **404 at the address.** Pages is not set to "GitHub Actions" (setup step 2), or the
  repository is private, or the workflow has never run on `main`.
- **Links between pages are broken.** The site was rendered with a base address that
  does not match where it is served; tell B, who owns `_quarto.yml`.
