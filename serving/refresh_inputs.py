from ml.extract_series import densify, load
from ml.features import build_panel
from serving.inputs import build_snapshot, save


def main():
    panel = build_panel(densify(load()))
    snap = build_snapshot(panel)
    path = save(snap)
    print(f"wrote {path} with {len(snap['series'])} series, built from data through {snap['generated_from']}")
    for s in sorted(snap["series"], key=lambda s: s["name"]):
        print(f"  {s['name'][:26]:26} {s['date']}  price {s['price']:.0f}  volatility {s['scale']:.4f}")


if __name__ == "__main__":
    main()
