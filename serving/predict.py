import numpy as np


def predict(model, price, scale, horizon):
    """10/50/90 price range: price times exp(volatility times the fitted standardized quantiles)."""
    z = np.array(model["horizons"][str(horizon)]["z"])
    return np.asarray(price, float)[..., None] * np.exp(np.asarray(scale, float)[..., None] * z)
