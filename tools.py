"""The functions the agent may call. Each only sees data up to the moment of the case."""
import networkx as nx
import numpy as np
import pandas as pd
from config import EMBED_MODEL

class Tools:
    def __init__(self, client=None):
        self.df = pd.read_csv("data/transactions.csv")
        self.scores = pd.read_csv("results/scores.csv").set_index("tx_id")
        self.client = client
        self.rules = [p.strip() for p in open("policies/rules.md").read().split("\n\n") if p.strip()]
        self.rule_vecs = self._embed(self.rules) if client else None
        self.case = None

    def set_case(self, tx_id):
        self.case = self.df[self.df.tx_id == tx_id].iloc[0]

    def _past(self):
        return self.df[self.df.ts <= self.case.ts]

    def get_transaction(self):
        return self.case[["tx_id", "account", "payee", "amount", "device", "memo"]].to_dict()

    def account_history(self):
        h = self._past()
        h = h[(h.account == self.case.account) & (h.tx_id != self.case.tx_id)]
        if h.empty:
            return {"previous_payments": 0}
        return {"previous_payments": len(h), "average_amount": round(h.amount.mean(), 2),
                "largest_amount": round(h.amount.max(), 2),
                "known_devices": sorted(h.device.unique())[:5],
                "current_device_seen_before": bool((h.device == self.case.device).any())}

    def graph_neighbours(self):
        """Build an account-device-payee graph from the last 24 hours and look around the case."""
        p = self._past()
        p = p[p.ts >= self.case.ts - 1]
        g = nx.Graph()
        for r in p.itertuples():
            g.add_edge(("acc", r.account), ("dev", r.device))
            g.add_edge(("acc", r.account), ("payee", r.payee))
        on_device = sorted(n[1] for n in g.neighbors(("dev", self.case.device)))
        on_payee = sorted(n[1] for n in g.neighbors(("payee", self.case.payee)))
        return {"accounts_on_this_device_24h": len(on_device),
                "accounts_paying_this_payee_24h": len(on_payee),
                "device_accounts": on_device[:8]}

    def model_score(self):
        return {"ml_risk_score_0_to_1": round(float(self.scores.loc[self.case.tx_id, "score"]), 3)}

    def _embed(self, texts):
        data = self.client.embeddings.create(model=EMBED_MODEL, input=texts).data
        v = np.array([d.embedding for d in data])
        return v / np.linalg.norm(v, axis=1, keepdims=True)

    def search_policy(self, query=""):
        """Retrieval: return the 3 rules closest in meaning to the query."""
        sims = self.rule_vecs @ self._embed([query or "fraud"])[0]
        return {"rules": [self.rules[i] for i in np.argsort(sims)[::-1][:3]]}
