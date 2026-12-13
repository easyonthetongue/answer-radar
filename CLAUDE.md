# Answer Radar: notes for Claude

Weekly SEO/AEO tracker for ~20 brands. CSVs in git are the database; `web/build.py` turns them into a static
site on GitHub Pages (public).
Owner: N. N likes short bullets and plain sentences.

## Layout
- `config/brands.yaml`: entities (brands + competitors, aliases, domains) and tracked brands (competitors, email senders,
  site URLs, founders' X/LinkedIn, company socials, ad-library queries).
- `config/prompts/<brand>.yaml`: ~40 prompts per brand. Categories: informational, category, competitor, use-case, branded.
- `config/settings.yaml`: engine models, effort, geo, concurrency.
- `data/schema/*.yaml`: the contract for every CSV. Change a schema first, then the writer, then run `validate.py`.
- `pipeline/`: `run_prompts.py`, `check_sites.py`, `collect_emails.py`, `collect_social.py`, `make_report.py`,
  `validate.py`, `metrics.py` (all metric definitions), `import_baseline.py` (one-off), `common.py`.
- `web/build.py` (one function per page, listed in `PAGES`) writes `_site/<brand>/<week>/<page>.html`;
  look and feel in `web/theme.py`. `.github/workflows/site.yml` builds and deploys it to GitHub Pages.
  The site is public: everything in `data/` ends up on the web.

## Rules
- Never invent data. Anything not collected gets a row with status NOT_COLLECTED / NOT_RUN and a reason.
- Engines going forward: `openai-api` and `claude-api` only, web search on, US geo. Week 2026-W50 is a **baseline**
  from consumer web UIs (ChatGPT, Gemini, Google AI Overviews) collected by a browser agent; label it, never mix it
  into API trends without saying so. 8 Gemini runs were localized to Pakistan and are EXCLUDED.
- Gmail is read-only: never send, label, archive or delete. The OAuth client must have only `gmail.readonly`.
- API keys live in GitHub repo secrets. Never ask N to paste a key in chat.
- `python pipeline/validate.py` must pass before any commit that touches `data/`.

## Design rules (dashboard)
- Style inspired by joinvalley.co across its pages: warm paper canvas `#F8F9F7`, white panels with 1px `#D4DEDB`
  hairlines and 2px radius, ink-teal headings `#1C292D` (500 weight, tight tracking), slate body `#4A5E68`,
  mono uppercase labels (JetBrains Mono), big tight-tracked stat numbers in hairline-divided rows, dark ink buttons.
  Inspiration only: no Valley logo, names or copy.
- **No faces, people, animals or any animate beings anywhere in the UI** (no avatars, illustrations, photos, icons).
  Emoji are stripped from displayed text with `ui.clean()` because many depict people/animals.
- Charts: categorical palette in `ui.SERIES` (validated); the tracked brand is always slot 1, competitors follow
  config order (color follows the entity, never its rank). Direct labels or a table view on every chart.

## Weekly browser pass (X, LinkedIn, ad libraries)
No free API reads other people's X/LinkedIn posts or US commercial ads, so a Claude session does this with the
built-in browser, **logged out** where possible, and appends rows to `data/social/*.csv` and `data/ads/<brand>.csv`:
1. X: `x.com/<handle>` for each founder and the company. Logged-out view shows ~5 latest posts; record what is
   visible (aria-label of each post's stats has replies/reposts/likes/views). Status PARTIAL.
2. LinkedIn: public profile pages only. Do **not** browse LinkedIn while signed in as N (it shows N in
   "who viewed your profile"). If blocked, log NOT_COLLECTED.
3. Ads: Google `adstransparency.google.com/?region=anywhere&domain=<domain>`; Meta Ad Library exact phrase, all
   countries, all statuses; LinkedIn `linkedin.com/ad-library/search?accountOwner=<name>`. Log a zero-result check
   as one row with `ads_found=0`.
YouTube is automatic (`collect_social.py`, YouTube Data API key).

## Commands
- Dashboard: `python web/build.py && python -m http.server -d _site` (http://localhost:8000)
- Smoke test one brand: `python pipeline/run_prompts.py --brand empirical-health --limit 3`
- Add a brand: entity + brand entry in `brands.yaml`, a prompt file, then run the pipeline with `--brand`.
