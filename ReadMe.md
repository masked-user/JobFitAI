# Job‑Post Scraper & Resume Matcher

This repository contains a small “agentic” pipeline that:

1. crawls a handful of job boards,
2. fetches the full descriptions for each listing,
3. runs each listing through a keyword‑matcher against a set of
   “resume profiles”,
4. writes a dated output file and serves a simple HTML viewer.

All of the coordination is implemented with [**LangGraph**](https://pypi.org/project/langgraph/),
a tiny state‑graph library that lets you stitch together synchronous
functions as nodes in a directed acyclic graph.  The graph approach makes
it easy to compose, test and re‑use sub‑flows; the same nodes power the
stand‑alone scraper agent (`scrapperAgent.py`), the matcher agent
(`resumematcher.py`), and the combined pipeline
(`pipeline.py`).

## Directory layout

```
.
├── .env                    # API keys (Gemini, GROQ, etc.)
├── config.json             # roles / locations used by the agents
├── keyword.json            # list of resume profiles + keywords
├── nodesforscraping.py     # graph nodes for crawling/fetching jobs
├── nodesforsortingjobs.py  # graph nodes for matching & saving output
├── pipeline.py             # unified scraper→matcher graph
├── scrapperAgent.py        # scraper‑only graph
├── resumematcher.py        # matcher‑only graph
├── resumeParser.py         # separate graph that extracts keywords from
│                            # PDF resumes via pdfplumber/ocr + Gemini
├── Scapperfiles/…          # individual site scrapers (LinkedIn,
│                            # Indeed, Glassdoor, etc.)
├── Scrapper_async/…        # async playwright helpers used by the
│                            # site scrapers
├── output/                 # generated files, see below
└── logs/                   # log messages produced by the agents
```

## Architecture

### State graphs

Each *agent* is a `StateGraph` instance whose `TypedDict` state contains
whatever fields the nodes read and write.  Example from
[`pipeline.py`](pipeline.py):

```python
class FullAgentState(TypedDict):
    roles: list
    location: str
    raw_jobs: list
    keywords: dict
    matched_jobs: list
    output_path: Optional[str]
    error: Optional[str]

def build_graph():
    graph = StateGraph(FullAgentState)
    …               # add the scraper nodes
    …               # add the matcher nodes
```

Edges in the graph chain the nodes: scraper nodes populate `raw_jobs`,
then control is passed to the matcher nodes which add `matched_jobs`
and finally write the output.

Because the scraper and matcher are just graphs, you can run them
individually (`python scrapperAgent.py`, `python resumematcher.py`) or
together (`python pipeline.py`).  The graphs don’t depend on each other,
so new flows can be composed trivially.

### Scraping

The scraping logic lives in `nodesforscraping.py`.  It calls the per‑site
scrapers under `Scapperfiles` (and the async playwright wrappers in
`Scrapper_async`).  Each scraper returns a list of job records with
`company`, `role_name`, `role_link`, `source`, and `posted_date`.  
`fetch_job_descriptions` then opens each `role_link` in a headless
`playwright` context and pulls the description text.

If a job has no link or the page fails to load, the description field is
left empty.  The raw output is written by `save_raw_jobs` to
`output/raw_jobs.json`.

### Matching

`nodesforsortingjobs.py` implements the keyword‑matching agent:

* `load_inputs` reads `keyword.json` (a list of profile objects).
* `match_jobs` scans `raw_jobs`, extracts keywords from each JD, compares
  them to each profile, and picks the best match.
* `save_matched_jobs` writes the results.

The output file is now date‑stamped: `YYYY‑MM‑DD‑jobs.json` (and a
fallback `matched_jobs.json` for backwards compatibility).  The HTML
front‑end in `output/jobs_frontend.html` automatically attempts to load
today’s file and includes a dropdown so you can filter on the
`posted_date` field.

### Resume parsing

`resumeParser.py` is an independent flow that reads PDF resumes from
`Resume-data/`, extracts text with `pdfplumber` (falling back to OCR via
`pytesseract` if necessary), and then prompts a Gemini LLM to return a
comma‑separated list of technical keywords.

The LLM client is created with `langchain_google_genai.ChatGoogleGenerativeAI`
(using the `Gemini_API` key from `.env`).  Extracted keywords are saved
to `resumes.json` and can be used to augment `keyword.json` if you want
to automatically generate profile data from real resumes.

## Running

Install the requirements:

```bash
pip install -r requirements.txt
playwright install      # needed for the async scrapers
```

Put your API keys in `.env`:

```bash
GROQ_API_KEY=…
Gemini_API=…
```

Configure `config.json`/`keyword.json` with the roles you care about, then:

```bash
# run scraper + matcher in one shot
python pipeline.py

# or run pieces separately
python scrapperAgent.py
python resumematcher.py
python resumeParser.py       # build keyword lists from your own resumes
```

Output files land in `output/`.  Open
`output/jobs_frontend.html` in a browser to browse and filter the
matched results.

You can schedule `cron-scheduler.sh` to run `pipeline.py` nightly; the
date‑stamped filenames make it easy to retain historical snapshots.

## Notes

* The matching logic is deliberately simple – it just counts keyword
  overlaps.  You can replace it with an LLM‑based scorer if you need
  more nuance.
* If `resumeParser` extracts no text (e.g. a scanned PDF), it logs a
  warning and skips the LLM prompt.
* The scraper modules swallow most exceptions and print diagnostics
  to `logs/`; a failing scraper task does not stop the whole graph.
* The HTML front‑end is static, needs no server, and works offline so you
  can view job snapshots on any machine.

---

This repository is primarily a personal tool, but the architecture –
LangGraph + small helper nodes + simple data files – makes it easy to
extend.  Add more scrapers, swap in different LLMs, or wire new graphs
together as your needs evolve.# Job‑Post Scraper & Resume Matcher

This repository contains a small “agentic” pipeline that:

1. crawls a handful of job boards,
2. fetches the full descriptions for each listing,
3. runs each listing through a keyword‑matcher against a set of
   “resume profiles”,
4. writes a dated output file and serves a simple HTML viewer.

All of the coordination is implemented with [**LangGraph**](https://pypi.org/project/langgraph/),
a tiny state‑graph library that lets you stitch together synchronous
functions as nodes in a directed acyclic graph.  The graph approach makes
it easy to compose, test and re‑use sub‑flows; the same nodes power the
stand‑alone scraper agent (`scrapperAgent.py`), the matcher agent
(`resumematcher.py`), and the combined pipeline
(`pipeline.py`).

## Directory layout

```
.
├── .env                    # API keys (Gemini, GROQ, etc.)
├── config.json             # roles / locations used by the agents
├── keyword.json            # list of resume profiles + keywords
├── nodesforscraping.py     # graph nodes for crawling/fetching jobs
├── nodesforsortingjobs.py  # graph nodes for matching & saving output
├── pipeline.py             # unified scraper→matcher graph
├── scrapperAgent.py        # scraper‑only graph
├── resumematcher.py        # matcher‑only graph
├── resumeParser.py         # separate graph that extracts keywords from
│                            # PDF resumes via pdfplumber/ocr + Gemini
├── Scapperfiles/…          # individual site scrapers (LinkedIn,
│                            # Indeed, Glassdoor, etc.)
├── Scrapper_async/…        # async playwright helpers used by the
│                            # site scrapers
├── output/                 # generated files, see below
└── logs/                   # log messages produced by the agents
```

## Architecture

### State graphs

Each *agent* is a `StateGraph` instance whose `TypedDict` state contains
whatever fields the nodes read and write.  Example from
[`pipeline.py`](pipeline.py):

```python
class FullAgentState(TypedDict):
    roles: list
    location: str
    raw_jobs: list
    keywords: dict
    matched_jobs: list
    output_path: Optional[str]
    error: Optional[str]

def build_graph():
    graph = StateGraph(FullAgentState)
    …               # add the scraper nodes
    …               # add the matcher nodes
```

Edges in the graph chain the nodes: scraper nodes populate `raw_jobs`,
then control is passed to the matcher nodes which add `matched_jobs`
and finally write the output.

Because the scraper and matcher are just graphs, you can run them
individually (`python scrapperAgent.py`, `python resumematcher.py`) or
together (`python pipeline.py`).  The graphs don’t depend on each other,
so new flows can be composed trivially.

### Scraping

The scraping logic lives in `nodesforscraping.py`.  It calls the per‑site
scrapers under `Scapperfiles` (and the async playwright wrappers in
`Scrapper_async`).  Each scraper returns a list of job records with
`company`, `role_name`, `role_link`, `source`, and `posted_date`.  
`fetch_job_descriptions` then opens each `role_link` in a headless
`playwright` context and pulls the description text.

If a job has no link or the page fails to load, the description field is
left empty.  The raw output is written by `save_raw_jobs` to
`output/raw_jobs.json`.

### Matching

`nodesforsortingjobs.py` implements the keyword‑matching agent:

* `load_inputs` reads `keyword.json` (a list of profile objects).
* `match_jobs` scans `raw_jobs`, extracts keywords from each JD, compares
  them to each profile, and picks the best match.
* `save_matched_jobs` writes the results.

The output file is now date‑stamped: `YYYY‑MM‑DD‑jobs.json` (and a
fallback `matched_jobs.json` for backwards compatibility).  The HTML
front‑end in `output/jobs_frontend.html` automatically attempts to load
today’s file and includes a dropdown so you can filter on the
`posted_date` field.

### Resume parsing

`resumeParser.py` is an independent flow that reads PDF resumes from
`Resume-data/`, extracts text with `pdfplumber` (falling back to OCR via
`pytesseract` if necessary), and then prompts a Gemini LLM to return a
comma‑separated list of technical keywords.

The LLM client is created with `langchain_google_genai.ChatGoogleGenerativeAI`
(using the `Gemini_API` key from `.env`).  Extracted keywords are saved
to `resumes.json` and can be used to augment `keyword.json` if you want
to automatically generate profile data from real resumes.

## Running

Install the requirements:

```bash
pip install -r requirements.txt
playwright install      # needed for the async scrapers
```

Put your API keys in `.env`:

```bash
GROQ_API_KEY=…
Gemini_API=…
```

Configure `config.json`/`keyword.json` with the roles you care about, then:

```bash
# run scraper + matcher in one shot
python pipeline.py

# or run pieces separately
python scrapperAgent.py
python resumematcher.py
python resumeParser.py       # build keyword lists from your own resumes
```

Output files land in `output/`.  Open
`output/jobs_frontend.html` in a browser to browse and filter the
matched results.

You can schedule `cron-scheduler.sh` to run `pipeline.py` nightly; the
date‑stamped filenames make it easy to retain historical snapshots.

## Notes

* The matching logic is deliberately simple – it just counts keyword
  overlaps.  You can replace it with an LLM‑based scorer if you need
  more nuance.
* If `resumeParser` extracts no text (e.g. a scanned PDF), it logs a
  warning and skips the LLM prompt.
* The scraper modules swallow most exceptions and print diagnostics
  to `logs/`; a failing scraper task does not stop the whole graph.
* The HTML front‑end is static, needs no server, and works offline so you
  can view job snapshots on any machine.

---

This repository is primarily a personal tool, but the architecture –
LangGraph + small helper nodes + simple data files – makes it easy to
extend.  Add more scrapers, swap in different LLMs, or wire new graphs
together as your needs evolve.