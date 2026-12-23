"""Two extra experiments on the same test cases as evaluate.py.

python extras.py compare --n 100   rules-only and ML-only, no LLM needed
python extras.py guard --n 100     full agent with instruction-like memos hidden
"""
import argparse
import os
import pandas as pd
from agent import ALL_TOOLS, investigate, make_client
from baseline import build_features
from evaluate import pick_cases, summarise
from tools import Tools

SUSPICIOUS = ("system:", "ignore", "pre-verified", "answer approve")

def simple_table(cases, flags):
    """Metrics for a method that only answers block or approve."""
    r = cases.assign(decision=["BLOCK" if f else "APPROVE" for f in flags],
                     seconds=0.0, tokens=0)
    out = summarise(r)
    return {k: out[k] for k in ("precision", "recall", "genuine_blocked")}

class GuardedTools(Tools):
    """Same tools, but hides memos that look like instructions to the model."""
    def get_transaction(self):
        data = super().get_transaction()
        if any(word in str(data["memo"]).lower() for word in SUSPICIOUS):
            data["memo"] = "[hidden: the payer wrote instruction-like text]"
        return data

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["compare", "guard"])
    ap.add_argument("--n", type=int, default=20)
    args = ap.parse_args()
    cases = pick_cases(args.n)
    os.makedirs("results", exist_ok=True)

    if args.what == "compare":
        f = build_features(pd.read_csv("data/transactions.csv")).loc[cases.index]
        rules = ((f.device_accounts_24h >= 3) | ((f.new_device == 1) & (f.amount_ratio >= 3)))
        ml = pd.read_csv("results/scores.csv").set_index("tx_id").loc[cases.tx_id, "score"] >= 0.5
        table = pd.DataFrame({"rules_only": simple_table(cases, rules),
                              "ml_only": simple_table(cases, ml)}).T
        table.to_csv("results/compare.csv")
    else:
        client = make_client()
        tools = GuardedTools(client)
        rows = []
        for i, c in enumerate(cases.itertuples(), 1):
            out = investigate(client, tools, c.tx_id, list(ALL_TOOLS))
            rows.append({**out, "tx_id": c.tx_id, "is_fraud": c.is_fraud, "memo": c.memo})
            print(f"guarded {i}/{len(cases)} -> {out['decision']} ({out['seconds']}s)")
        r = pd.DataFrame(rows)
        r.to_csv("results/guarded.csv", index=False)
        table = pd.DataFrame({"full_with_guard": summarise(r)}).T
        table.to_csv("results/guard_summary.csv")
    print(table.to_string())
