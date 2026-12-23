"""Exports temporels communs pour Orange et KNIME. Le test terminal n'est pas exporté."""
import pandas as pd

from maroc_connect.common import ROOT, config, write_json
from maroc_connect.data import load_series
from maroc_connect.model import FEATURES, supervised

frame = load_series()
p = config()["training"]
end = len(frame) - p["holdout_quarters"]
start = end - p["validation_quarters"]
X, y = supervised(frame.iloc[:end])
data = pd.DataFrame(X, columns=FEATURES)
data["growth"] = y - X[:, 0]
out = ROOT / "workflows/lowcode"
out.mkdir(parents=True, exist_ok=True)
train, validation = data.iloc[:start - 5], data.iloc[start - 5:]
for name, subset in [("train", train), ("validation", validation)]:
    subset.to_csv(out / f"{name}.csv", index=False)
    header = "\t".join(subset.columns) + "\n" + "\t".join(["continuous"] * len(subset.columns)) + "\n"
    header += "\t".join([""] * (len(subset.columns) - 1) + ["class"]) + "\n"
    (out / f"{name}.tab").write_text(header + subset.to_csv(sep="\t", header=False, index=False), encoding="utf-8")
write_json(out / "split.json", {"train_end": frame.quarter.iloc[start - 1],
    "validation_start": frame.quarter.iloc[start], "validation_end": frame.quarter.iloc[end - 1],
    "train_rows": len(train), "validation_rows": len(validation), "target": "growth", "holdout_exported": False})
print(f"Exports créés dans {out}")
