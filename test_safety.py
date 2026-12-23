from agent import parse_decision
import pandas as pd
from baseline import build_features

def test_bad_output_goes_to_a_human():
    for bad in ["", "approve it", '{"decision": "PAY"}', "[1]"]:
        assert parse_decision(bad)["decision"] == "ESCALATE"

def test_features_ignore_the_future():
    df = pd.DataFrame([dict(ts=t, account="A1", payee="M1", amount=a, device="D1")
                       for t, a in [(1, 10), (2, 20), (3, 900)]])
    pd.testing.assert_frame_equal(build_features(df).iloc[:2], build_features(df.iloc[:2]))
