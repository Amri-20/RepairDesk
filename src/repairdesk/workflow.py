"""Compile the three-agent workflow, with explicit branch labels for inspection."""

from langgraph.graph import END, START, StateGraph

from .agents.calling_agent import calling_agent
from .agents.decision_agent import decision_agent, human_handoff
from .agents.detail_agent import detail_agent
from .domain import State


def create_graph(repo, detail_chain):
    builder = StateGraph(State)
    builder.add_node("calling", calling_agent(repo))
    builder.add_node("details", detail_agent(detail_chain))
    builder.add_node("decision", decision_agent(repo))
    builder.add_node("human_handoff", human_handoff)
    builder.add_edge(START, "calling")

    def next_node(s):
        if "result" in s:
            return "replayed"
        return "collect" if s["disposition"] == "collect" else "decide"

    builder.add_conditional_edges(
        "calling", next_node, {"replayed": END, "collect": "details", "decide": "decision"}
    )
    builder.add_edge("details", "decision")
    builder.add_conditional_edges(
        "decision",
        lambda s: "human" if s["result"]["human_handoff"] else "done",
        {"human": "human_handoff", "done": END},
    )
    builder.add_edge("human_handoff", END)
    return builder.compile()
