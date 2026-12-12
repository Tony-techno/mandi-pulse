import json
from pathlib import Path

STATE = Path("serving/state/latest_inputs.json")


def build_snapshot(panel):
    rows = []
    for code, g in panel.groupby("code"):
        g = g[g["price"].notna() & g["scale"].notna()].sort_values("date")
        if g.empty:
            continue
        r = g.iloc[-1]
        rows.append(
            {
                "code": str(code),
                "name": str(r["name"]),
                "tier": str(r["tier"]),
                "date": r["date"].date().isoformat(),
                "price": float(r["price"]),
                "scale": float(r["scale"]),
            }
        )
    return {"generated_from": panel["date"].max().date().isoformat(), "series": rows}


def save(snapshot, path=STATE):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(snapshot, indent=2))
    return path


def load(path=STATE):
    return json.loads(Path(path).read_text())
