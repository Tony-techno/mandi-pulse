import json
import os
from datetime import date, timedelta
from pathlib import Path

from fastapi import FastAPI, HTTPException

from serving.predict import predict

HORIZONS = (7, 14)
UNIT_NOTE = "Prices are assumed to be rupees per quintal; the source does not state a unit."
DISCLAIMER = "A statistical range from past price changes. It is not a recommendation to buy or sell."


def load_state(model_path, inputs_path):
    try:
        model = json.loads(Path(model_path).read_text())
        snapshot = json.loads(Path(inputs_path).read_text())
    except FileNotFoundError as e:
        raise RuntimeError(f"missing state file {e.filename}; run serving.export_champion and serving.refresh_inputs") from e
    return model, snapshot


def create_app(model_path=None, inputs_path=None, today=None, stale_after_days=None):
    model, snapshot = load_state(
        model_path or os.getenv("MODEL_PATH", "serving/state/model.json"),
        inputs_path or os.getenv("INPUTS_PATH", "serving/state/latest_inputs.json"),
    )
    stale_after = int(stale_after_days if stale_after_days is not None else os.getenv("STALE_AFTER_DAYS", "3"))
    by_code = {s["code"]: s for s in snapshot["series"]}
    reg = model.get("registry", {})
    app = FastAPI(title="Mandi Pulse forecaster", version="1.0")

    def today_():
        return today or date.today()

    @app.get("/health")
    def health():
        return {"status": "ok", "model_name": reg.get("name"), "model_version": reg.get("version"),
                "model_alias": reg.get("alias"), "fitted_as_of": model["asof"],
                "inputs_generated_from": snapshot["generated_from"], "n_series": len(by_code)}

    @app.get("/series")
    def series():
        rows = sorted(by_code.values(), key=lambda s: s["name"])
        return [{"code": s["code"], "name": s["name"], "tier": s["tier"], "price_date": s["date"]} for s in rows]

    @app.get("/forecast/{code}")
    def forecast(code: str):
        s = by_code.get(code)
        if s is None:
            raise HTTPException(status_code=404, detail=f"unknown series code '{code}'; see /series")
        price_date = date.fromisoformat(s["date"])
        age = (today_() - price_date).days
        stale = age > stale_after
        out = []
        for h in HORIZONS:
            p10, p50, p90 = (round(float(v), 2) for v in predict(model, s["price"], s["scale"], h))
            out.append({"horizon_days": h, "forecast_for": (price_date + timedelta(days=h)).isoformat(),
                        "p10": p10, "p50": p50, "p90": p90})
        notes = [UNIT_NOTE]
        if stale:
            notes.append(f"The latest price is {age} days old, so forecast dates count from {s['date']}, not from today.")
        if s["tier"] == "volatile":
            notes.append("This series moves a lot from day to day, so its range is wide.")
        return {"code": s["code"], "name": s["name"], "tier": s["tier"], "price_date": s["date"],
                "price": s["price"], "age_days": age, "stale": stale, "model_version": reg.get("version"),
                "fitted_as_of": model["asof"], "forecasts": out, "notes": notes, "disclaimer": DISCLAIMER}

    return app
