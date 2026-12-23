"""Classic ML baseline. Every feature uses only transactions that happened earlier."""
from collections import defaultdict
import os
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, precision_score, recall_score
from config import SEED, TRAIN_DAYS

FEATURES = ["amount", "amount_ratio", "history_len", "new_device",
            "device_accounts_24h", "payee_accounts_24h"]

def build_features(df):
    hist, devs = defaultdict(list), defaultdict(set)
    by_dev, by_payee = defaultdict(list), defaultdict(list)
    out = []
    for r in df.itertuples():                          # df is sorted by time
        past = hist[r.account]
        out.append(dict(
            amount=r.amount,
            amount_ratio=r.amount / (sum(past) / len(past)) if past else 1.0,
            history_len=len(past),
            new_device=int(bool(past) and r.device not in devs[r.account]),
            device_accounts_24h=len({a for t, a in by_dev[r.device] if r.ts - t <= 1} | {r.account}),
            payee_accounts_24h=len({a for t, a in by_payee[r.payee] if r.ts - t <= 1} | {r.account}),
        ))
        past.append(r.amount)                          # update AFTER reading: no leakage
        devs[r.account].add(r.device)
        by_dev[r.device].append((r.ts, r.account))
        by_payee[r.payee].append((r.ts, r.account))
    return pd.DataFrame(out, index=df.index)

if __name__ == "__main__":
    df = pd.read_csv("data/transactions.csv")
    X = build_features(df)
    train, test = df.ts < TRAIN_DAYS, df.ts >= TRAIN_DAYS
    model = HistGradientBoostingClassifier(max_depth=4, learning_rate=0.05, random_state=SEED)
    model.fit(X[train], df.is_fraud[train])
    score = model.predict_proba(X)[:, 1]
    pred = (score[test] >= 0.5).astype(int)
    y = df.is_fraud[test]
    print(f"TEST precision {precision_score(y, pred):.3f}  recall {recall_score(y, pred):.3f}  "
          f"PR-AUC {average_precision_score(y, score[test]):.3f}  "
          f"({int(y.sum())} fraud / {len(y)} rows)")
    os.makedirs("results", exist_ok=True)
    X.assign(tx_id=df.tx_id, score=score).to_csv("results/scores.csv", index=False)
