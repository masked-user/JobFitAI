from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END

# first‑stage helpers
from nodesforscraping import (
    load_inputs        as load_scraper_inputs,
    crawl_all_sites,
    fetch_job_descriptions,
    save_raw_jobs,
)

# second‑stage helpers
from nodesforsortingjobs import (
    load_inputs        as load_match_inputs,
    match_jobs,
    save_matched_jobs,
)


class FullAgentState(TypedDict):
    roles: list
    location: str
    raw_jobs: list
    keywords: dict            # populated by load_match_inputs
    matched_jobs: list
    output_path: Optional[str]
    error: Optional[str]


def build_graph():
    graph = StateGraph(FullAgentState)

    # --- scraping subgraph ---------------------------------------------
    graph.add_node("load_scraper_inputs", load_scraper_inputs)
    graph.add_node("crawl_all_sites", crawl_all_sites)
    graph.add_node("fetch_job_descriptions", fetch_job_descriptions)
    graph.add_node("save_raw_jobs", save_raw_jobs)

    # --- matching subgraph ---------------------------------------------
    graph.add_node("load_match_inputs", load_match_inputs)
    graph.add_node("match_jobs", match_jobs)
    graph.add_node("save_matched_jobs", save_matched_jobs)

    graph.set_entry_point("load_scraper_inputs")

    graph.add_edge("load_scraper_inputs", "crawl_all_sites")
    graph.add_edge("crawl_all_sites", "fetch_job_descriptions")
    graph.add_edge("fetch_job_descriptions", "save_raw_jobs")

    # once the raw_jobs list exists, pass control to the matcher
    graph.add_edge("save_raw_jobs", "load_match_inputs")
    graph.add_edge("load_match_inputs", "match_jobs")
    graph.add_edge("match_jobs", "save_matched_jobs")
    graph.add_edge("save_matched_jobs", END)

    return graph.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke({
        "roles": [],
        "location": "",
        "raw_jobs": [],
        "keywords": {},      # ignored by scraper, populated by match-inputs
        "matched_jobs": [],
        "output_path": None,
        "error": None,
    })
    print(
        f"Done. scraped {len(result['raw_jobs'])} jobs "
        f"and wrote {len(result['matched_jobs'])} matched records."
    )