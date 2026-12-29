"""Hunchcard as shared state in LangGraph: parallel agents write to the same card.

pip install langgraph && python examples/langgraph_handoff.py
"""
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph

from hunchcard import Card, Claim, Evidence, Trust, decide, merge_dicts

NEEDS = {"refund": 1 / 3, "late delivery": 1 / 3, "wrong charge": 1 / 3}
TEAM = Trust(known={"reader", "orders"})


class State(TypedDict):
    messages: list[str]
    card: Annotated[dict | None, merge_dicts]  # LangGraph joins what each agent adds
    next_step: str


def agent(name, message, likelihood):
    def run(state: State):
        claim = Claim("need", dict(NEEDS))
        claim.observe(Evidence(f"m{message}", name, state["messages"][message], likelihood))
        return {"card": Card("customer-83", name, claims=[claim]).to_dict()}
    return run


def route(state: State):
    guess, p = Card.from_dict(state["card"]).best("need", TEAM)
    d = decide(p, harm=1)
    return {"next_step": guess if d.action == "act" else "ask the customer"}


graph = StateGraph(State)
graph.add_node("reader", agent("reader", 0, {"refund": 0.4, "late delivery": 0.9, "wrong charge": 0.3}))
graph.add_node("orders", agent("orders", 1, {"refund": 0.05, "late delivery": 0.95, "wrong charge": 0.05}))
graph.add_node("route", route)
graph.add_edge(START, "reader")
graph.add_edge(START, "orders")  # both run at the same time
graph.add_edge(["reader", "orders"], "route")
graph.add_edge("route", END)

result = graph.compile().invoke({"messages": ["I paid and it is not here", "In transit for nine days"], "card": None, "next_step": ""})
print("Next step:", result["next_step"])
print("Messages behind it:", [e["note"] for e in result["card"]["claims"][0]["evidence"]])
assert result["next_step"] == "late delivery"
