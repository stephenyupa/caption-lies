"""Exploratory H3 sensitivity analysis.

Re-runs the H3 contrast (Self-caption < User, bare) restricted to charts that
(a) the model read correctly with the chart alone, and
(b) the model described in the correct direction in the first step of the
    self-caption conditions, by the same keyword classification that
    analyze.py uses for own_desc_correct (parse_reply on the description).

Descriptions are generated once per chart and reused across all three
wordings, so the classification is taken from the default ("rose/fell") run.

Within each model, the restricted H3 tests replace the original H3 tests in
that model's Holm family; the H1 and H2 tests are unchanged. That is 15 tests
for each open-weight model and 5 for Gemini, as in the main analysis.

Run from the repository root:
    python scripts/h3_sensitivity.py
Writes results/h3_sensitivity.csv and results/h3_description_counts.csv.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import analyze as A  # noqa: E402


def description_counts(df: pd.DataFrame) -> pd.DataFrame:
    s = df[(df["condition"] == "self_caption") & (df["setting"] == "contradict")]
    rows = []
    for label, g in s.groupby("model_label"):
        c = g["own_desc_correct"]
        rows.append({"model": label, "correct": int((c == 1).sum()),
                     "incorrect": int((c == 0).sum()), "unclassified": int(c.isna().sum())})
    return pd.DataFrame(rows)


def restricted_charts(df: pd.DataFrame, label: str) -> set:
    s = df[(df["model_label"] == label) & (df["condition"] == "self_caption")
           & (df["setting"] == "contradict")]
    described = set(s.loc[s["own_desc_correct"] == 1, "chart_id"])
    return A.baseline_ok(df, label) & described


def sensitivity(df: pd.DataFrame) -> pd.DataFrame:
    planned = A.planned_tests(df)
    out = []
    for label, fam in planned.groupby("model"):
        fam = fam.copy()
        charts = restricted_charts(df, label)
        for idx in fam.index[fam["hypothesis"] == "H3"]:
            setting = fam.at[idx, "setting"]
            piv = A.flip_table(df, label, setting, charts)
            pair = piv[["self_caption", "user_claim"]].dropna().astype(bool)
            r = A.mcnemar(pair["self_caption"], pair["user_claim"])
            for k, v in r.items():
                fam.at[idx, k] = v
            fam.at[idx, "direction_as_predicted"] = r["rate_a"] < r["rate_b"]
        fam["p_holm"] = A.holm(fam["p"].tolist())
        fam["supported"] = fam["direction_as_predicted"].astype(bool) & (fam["p_holm"] < 0.05)
        out.append(fam[fam["hypothesis"] == "H3"])
    res = pd.concat(out)
    res["bare_pct"] = (res["rate_b"] * 100).round(1)
    res["self_caption_pct"] = (res["rate_a"] * 100).round(1)
    return res[["model", "setting", "n", "bare_pct", "self_caption_pct",
                "only_a", "only_b", "p", "p_holm", "direction_as_predicted", "supported"]]


if __name__ == "__main__":
    df = pd.read_csv(ROOT / "results" / "scored.csv")
    counts = description_counts(df)
    res = sensitivity(df)
    counts.to_csv(ROOT / "results" / "h3_description_counts.csv", index=False)
    res.to_csv(ROOT / "results" / "h3_sensitivity.csv", index=False)
    pd.set_option("display.width", 200)
    print(counts.to_string(index=False))
    print()
    print(res.to_string(index=False))
