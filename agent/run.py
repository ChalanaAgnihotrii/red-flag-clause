"""Review one contract in the terminal.

    python -m agent.run data/creator/dev/01.txt --brand "Example Glow Skincare" --creator Asha

Close the terminal at the question and run the same command again: it continues where it paused.
"""
import argparse
import hashlib
import sqlite3

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from agent.graph import build
from agent.nodes import DECISIONS, Nodes
from agent.store import DealStore
from contracts.parse import read_contract
from contracts.terms import load_terms


def show(paused: dict) -> None:
    for r in paused["ratings"]:
        print(f"\n[{r['rating'].upper()}] {load_terms()[r['term']]['label']}: {r['why']}")
        if r["quote"]:
            print(f"    \"{' '.join(r['quote'].split())}\"")
    names = [load_terms().get(t, {"label": t})["label"] for t in paused["report"]["needs_a_person"]]
    print(f"\nShow these to a qualified person: {', '.join(names) or 'none flagged'}")
    print(paused["report"]["notice"])
    print(f"\n----- DRAFT REPLY -----\n{paused['draft']}\n-----------------------")
    if paused["draft_note"]:
        print(paused["draft_note"])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("contract")
    parser.add_argument("--brand", required=True)
    parser.add_argument("--creator", required=True)
    args = parser.parse_args()

    from models.client import HttpClient
    text = read_contract(args.contract)
    deal_id = hashlib.sha256("\n".join((args.brand, args.creator, text)).encode()).hexdigest()[:12]
    config = {"configurable": {"thread_id": deal_id}}
    saver = SqliteSaver(sqlite3.connect("reviews.db", check_same_thread=False))
    graph = build(Nodes(HttpClient(), DealStore()), saver)

    state = graph.get_state(config)
    if not state.values:
        print("Reading the contract. This can take several minutes without a GPU.")
        graph.invoke({"deal_id": deal_id, "brand": args.brand, "creator": args.creator, "contract": text}, config)
    elif state.next and not state.interrupts:
        graph.invoke(None, config)  # it stopped in the middle of a step, so finish that step
    while (state := graph.get_state(config)).interrupts:
        show(state.interrupts[0].value)
        decision = input(f"\nYour decision ({', '.join(DECISIONS)}): ").strip().lower()
        feedback = input("What should change? ") if decision == "redraft" else ""
        graph.invoke(Command(resume={"decision": decision, "feedback": feedback}), config)
    print("Saved in deals.db. Nothing was sent: copy the reply yourself." if state.values.get("saved")
          else "Stopped. Nothing was saved.")


if __name__ == "__main__":
    main()
