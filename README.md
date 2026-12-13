# Answer Radar

Weekly tracking of how AI answer engines talk about a set of brands, plus what those brands publish and pay for.

- **AI answers**: ~40 prompts per brand on ChatGPT (OpenAI API) and Claude (Anthropic API), web search on.
  Share of voice, mentions, position, citations.
- **Site checks**: AI-crawler access in robots.txt, llms.txt, sitemap, titles, meta, JSON-LD.
- **Emails**: the brand's marketing emails to the tracking inbox (Gmail, read-only).
- **Founder and company content**: founders' X and LinkedIn, company X, LinkedIn, YouTube.
- **Paid ads**: Google Ads Transparency Center, Meta Ad Library, LinkedIn Ad Library.

Brand #1 is Empirical Health, seeded with the 2026-12-12 outside-in audit (week 2026-W50, baseline from web UIs).

**Dashboard:** https://easyonthetongue.github.io/answer-radar/ (public). A static site built from the CSVs in `data/`
and published to GitHub Pages by `.github/workflows/site.yml` after every weekly run and every push that changes data.

## Run locally
```bash
pip install -r requirements.txt
python pipeline/validate.py             # schema check for every CSV
python web/build.py                     # dashboard: static HTML in _site/
python -m http.server -d _site          # view it at http://localhost:8000
```

One-time setup for the public dashboard: repo **Settings → Pages → Source: GitHub Actions**.

## Weekly run
`.github/workflows/weekly.yml` runs Mondays 11:00 UTC (and on demand). Add these repo secrets:

| Secret | Needed for | Notes |
|---|---|---|
| `OPENAI_API_KEY` | ChatGPT answers | |
| `ANTHROPIC_API_KEY` | Claude answers | |
| `YOUTUBE_API_KEY` | YouTube stats | free Google Cloud key, YouTube Data API v3 |
| `GMAIL_CLIENT_ID`, `GMAIL_CLIENT_SECRET`, `GMAIL_REFRESH_TOKEN` | brand emails | OAuth client with only the `gmail.readonly` scope |

A step whose secret is missing is skipped. X, LinkedIn and ad libraries are collected by a weekly Claude browser
pass (see `CLAUDE.md`), because no free API covers them.

## What is not automated, and why
- **X posts**: reading other accounts needs a paid X API plan. Logged-out pages show only the latest ~5 posts.
- **LinkedIn posts**: no public API for posts by people or companies you don't admin. Logged-out pages are often blocked.
- **Meta / Google / LinkedIn ads**: the libraries are public web pages; their APIs cover political or EU ads, not US
  commercial ads. Checked by browser.

## Cost (Claude engine, rough)
Each Claude run is one Messages call with up to 5 web searches. Model and effort are in `config/settings.yaml`
(default `claude-opus-5-5`, effort `low`). Run `--limit 3` once and check usage in the Console before the first full
run across all brands; switch to `claude-sonnet-5-5` or `claude-haiku-5-5` there if cost matters more than fidelity.

## Data
| Path | One row is |
|---|---|
| `data/ai-answers/<week>/<brand>.csv` | one prompt on one engine (full answers in `raw/<brand>.jsonl`) |
| `data/site-checks/<week>/<brand>.csv` | one check on one URL |
| `data/emails/<brand>.csv` | one email |
| `data/social/accounts.csv`, `data/social/posts.csv` | one account snapshot / one post |
| `data/ads/<brand>.csv` | one ad, or one zero-result library check |
| `data/schema/*.yaml` | column contracts, enforced by `pipeline/validate.py` |
