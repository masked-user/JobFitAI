from typing import TypedDict, Optional
from langgraph.graph import StateGraph, END
from nodesforsortingjobs import load_inputs, match_jobs, save_matched_jobs


class AgentState(TypedDict):
    raw_jobs: list
    keywords: dict
    matched_jobs: list
    output_path: Optional[str]
    error: Optional[str]


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("load_inputs", load_inputs)
    graph.add_node("match_jobs", match_jobs)
    graph.add_node("save_matched_jobs", save_matched_jobs)
    graph.set_entry_point("load_inputs")
    graph.add_edge("load_inputs", "match_jobs")
    graph.add_edge("match_jobs", "save_matched_jobs")
    graph.add_edge("save_matched_jobs", END)
    return graph.compile()


if __name__ == "__main__":
    app = build_graph()
    result = app.invoke({
        "raw_jobs": [],
        "keywords": {},
        "matched_jobs": [],
        "output_path": None,
        "error": None,
    })
    print(f"Done. Total matched jobs: {len(result['matched_jobs'])}")