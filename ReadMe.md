# ResumeRadar 🎯
A personalised job-hunting pipeline that scrapes job boards daily, fetches full job descriptions, and matches them against your resume profiles using LLM-powered keyword scoring.

## What it does
0. **Automated Trigger** Runs every morning at 5 am via cron — no manual effort needed.
1. **Scrapes** LinkedIn, Indeed, Glassdoor, and BuiltIn for roles you care about
2. **Fetches** full job descriptions via headless Playwright
3. **Matches** each JD against your resume keyword profiles and scores them
4. **Outputs** a dated JSON + HTML viewer to browse results

Built with LangGraph. Runs on a daily cron schedule.

## Setup
```bash
pip install -r requirements.txt
playwright install
```

Add keys to `.env`:
```
Gemini_API=…
GROQ_API_KEY=…
OLLAMA_MODEL=llama3.2:3b
```

## Run
```bash
python pipeline.py          # scrape + match in one shot
python scrapperAgent.py     # scrape only
python resumematcher.py     # match only
python resumeParser.py      # extract keywords from your PDF resumes
```

Results in `output/`. Open `output/jobs_frontend.html` to browse.

## Automated Daily Run
Runs every morning at 5 am via cron — no manual effort needed.
```bash
chmod +x run_pipeline.sh
crontab -e
# add this line:
0 5 * * * cd "/JobPosts" && ./run_pipeline.sh
```
Logs saved to `logs/pipeline_YYYY-MM-DD.log`. Ollama is auto-started if not already running.

## Structure
```
├── pipeline.py               # full pipeline
├── scrapperAgent.py          # scraper graph
├── resumematcher.py          # matcher graph
├── resumeParser.py           # resume keyword extractor
├── nodesforscraping.py       # scraping nodes
├── nodesforsortingjobs.py    # matching nodes
├── Scapperfiles/             # per-site scrapers
├── config.json               # roles to search
├── keyword.json              # your resume profiles
└── output/                   # results land here
```
