from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END
from nodesforscraping import load_inputs, crawl_all_sites, save_raw_jobs, fetch_job_descriptions


class AgentState(TypedDict):
    roles: list
    location: str
    raw_jobs: list
    output_path: Optional[str]
    error: Optional[str]


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_inputs", load_inputs)
    graph.add_node("crawl_all_sites", crawl_all_sites)
    graph.add_node("save_raw_jobs", save_raw_jobs)
    graph.add_node("fetch_job_descriptions", fetch_job_descriptions)
    graph.set_entry_point("load_inputs")
    graph.add_edge("load_inputs", "crawl_all_sites")
    graph.add_edge("crawl_all_sites", "fetch_job_descriptions")
    graph.add_edge("fetch_job_descriptions", "save_raw_jobs")
    graph.add_edge("save_raw_jobs", END)
    return graph.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke({
        "roles": [],
        "location": "",
        "raw_jobs": [],
        "output_path": None,
        "error": None,
    })
    print(f"Done. Total jobs: {len(result['raw_jobs'])}")