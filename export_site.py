"""Turns your real results into docs/data.js, which the website reads.

Run after evaluate.py / extras.py / hybrid.py:   python export_site.py
No AI model is needed.
"""
import json
import os
import pandas as pd
from tools import Tools

def table(path):
    if not os.path.exists(path):
        return {}
    t = pd.read_csv(path, index_col=0)
    return {name: {k: (None if pd.isna(v) else v) for k, v in row.items()}
            for name, row in t.to_dict("index").items()}

def plain(o):
    return o.item() if hasattr(o, "item") else str(o)

def main():
    tools = Tools()                                   # no client: policy search is not needed
    source = next((p for p in ("results/v2_hybrid.csv", "results/full.csv")
                   if os.path.exists(p)), None)
    if source is None:
        raise SystemExit("No results found. Run evaluate.py or hybrid.py first.")
    cases = []
    for r in pd.read_csv(source).to_dict("records"):
        r = {k: (None if pd.isna(v) else v) for k, v in r.items()}
        tools.set_case(r["tx_id"])
        cases.append({
            "id": r["tx_id"], "truth": int(r["is_fraud"]), "kind": r.get("kind"),
            "decision": r["decision"], "reason": r["reason"], "path": r.get("path") or "llm",
            "tools": r.get("tools_used"),
            "tx": tools.get_transaction(), "history": tools.account_history(),
            "graph": tools.graph_neighbours(), "score": tools.model_score()["ml_risk_score_0_to_1"],
        })
    data = {"source": os.path.basename(source), "cases": cases, "rules": tools.rules,
            "first": table("results/summary.csv"), "simple": table("results/compare.csv"),
            "guard": table("results/guard_summary.csv"), "v2": table("results/v2_summary.csv")}
    os.makedirs("docs", exist_ok=True)
    with open("docs/data.js", "w", encoding="utf-8") as f:
        f.write("window.CASE_DATA = " + json.dumps(data, default=plain) + ";\n")
    print(f"Wrote docs/data.js with {len(cases)} cases from {source}. Open docs/index.html")

if __name__ == "__main__":
    main()
