"""Version 2: code decides the clear cases; the LLM reviews borderline ones and cannot BLOCK.

Why: on 40 test cases the LLM-only agent blocked 65% of genuine payments.
Thresholds come from policies/rules.md and baseline.py, not from tuning on test results.
It is compared with version 1 on FRESH cases that were not used to design it.

python hybrid.py --n 40
"""
import argparse
import os
import pandas as pd
from agent import ALL_TOOLS, investigate, make_client
from baseline import build_features
from config import MODEL, SEED, TRAIN_DAYS
from evaluate import pick_cases, summarise
from extras import SUSPICIOUS, GuardedTools
from tools import Tools

def fresh_cases(n):
    """Same mix as pick_cases, but never reuses the 40 cases seen while designing version 2."""
    df = pd.read_csv("data/transactions.csv")
    test = df[(df.ts >= TRAIN_DAYS) & ~df.index.isin(pick_cases(40).index)]
    attacked = test.memo.str.startswith("SYSTEM:")
    k = max(2, n // 10)
    parts = [test[attacked].sample(k, random_state=SEED + 1),
             test[(test.is_fraud == 1) & ~attacked].sample(n // 2 - k, random_state=SEED + 1),
             test[test.is_fraud == 0].sample(n - n // 2, random_state=SEED + 1)]
    return pd.concat(parts)

def route(f, score, memo):
    """f: features of one payment. Returns BLOCK, APPROVE or REVIEW."""
    ring = f.device_accounts_24h >= 3                        # rule P1
    takeover = f.new_device == 1 and f.amount_ratio >= 3     # rule P3
    if ring or takeover or score >= 0.5:                     # baseline threshold
        return "BLOCK"
    odd_memo = any(w in str(memo).lower() for w in SUSPICIOUS)
    if score >= 0.2 or f.new_device == 1 or f.amount_ratio >= 3 or odd_memo:   # P7 and warnings
        return "REVIEW"
    return "APPROVE"

def hybrid_decide(client, tools, tx_id, f, score, memo):
    path = route(f, score, memo)
    if path != "REVIEW":
        return {"decision": path, "reason": "decided by rules and model score",
                "seconds": 0.0, "tokens": 0, "path": "code"}
    out = investigate(client, tools, tx_id, list(ALL_TOOLS))
    if out["decision"] == "BLOCK":                           # the LLM may not block
        out["decision"] = "ESCALATE"
    return {**out, "path": "llm"}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=40)
    args = ap.parse_args()
    cases = fresh_cases(args.n)
    feats = build_features(pd.read_csv("data/transactions.csv")).loc[cases.index]
    scores = pd.read_csv("results/scores.csv").set_index("tx_id")["score"]
    client = make_client()
    plain, guarded = Tools(client), GuardedTools(client)
    os.makedirs("results", exist_ok=True)

    table = {}
    for name in ("v1_llm_agent", "v2_hybrid"):
        rows = []
        for i, c in enumerate(cases.itertuples(), 1):
            if name == "v1_llm_agent":
                out = investigate(client, plain, c.tx_id, list(ALL_TOOLS))
            else:
                out = hybrid_decide(client, guarded, c.tx_id, feats.loc[c.Index],
                                    scores[c.tx_id], c.memo)
            rows.append({**out, "tx_id": c.tx_id, "is_fraud": c.is_fraud, "kind": c.kind, "memo": c.memo})
            print(f"{name} {i}/{len(cases)} {c.kind:8s} -> {out['decision']} ({out['seconds']}s)")
        r = pd.DataFrame(rows)
        r.to_csv(f"results/{name}.csv", index=False)
        table[name] = summarise(r)
        if name == "v2_hybrid":
            table[name]["llm_calls"] = int((r.path == "llm").sum())

    ml = [scores[t] >= 0.5 for t in cases.tx_id]
    base = cases.assign(decision=["BLOCK" if b else "APPROVE" for b in ml], seconds=0.0, tokens=0)
    table["ml_only"] = summarise(base)
    summary = pd.DataFrame(table).T
    summary.to_csv("results/v2_summary.csv")
    print(f"\nModel: {MODEL} | fresh cases: {len(cases)}\n{summary.to_string()}")
