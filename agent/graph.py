"""The workflow: read -> rate -> draft -> review, then save, draft again or stop.

It has no tool for sending email or signing anything.
"""
from langgraph.graph import END, START, StateGraph

from agent.nodes import Nodes
from agent.state import Deal

NEXT = {"approve": "save", "redraft": "draft", "stop": END}


def build(nodes: Nodes, checkpointer):
    graph = StateGraph(Deal)
    for name in ("read", "rate", "draft", "review", "save"):
        graph.add_node(name, getattr(nodes, name))
    graph.add_edge(START, "read")
    graph.add_edge("read", "rate")
    graph.add_edge("rate", "draft")
    graph.add_edge("draft", "review")
    # An answer that is not one of the three choices asks again. It never saves.
    graph.add_conditional_edges("review", lambda deal: NEXT.get(deal["decision"], "review"),
                                ["save", "draft", "review", END])
    graph.add_edge("save", END)
    return graph.compile(checkpointer=checkpointer)
