# Metric definitions

All prices come from the Agmarknet field Modal_Price (rupees per quintal by Agmarknet
convention; the API response does not state the unit, so this is not verified here).
A price of 0 is treated as missing.

## Report price (fct_daily_prices)
One row per day, market, commodity code, variety and grade. Identical copies of a record
count once. Different reports for the same key collapse to the median (for pairs, the mean).
n_reports, has_conflict, price_gap_pct and flag_large_gap record the disagreement.

## median_modal_price (fct_commodity_day)
Median across markets of each market's modal price, for one commodity code, variety and
grade on one day. p10, p25, p75 and p90 describe the spread across markets.

## n_markets and is_reliable
n_markets is the number of markets that reported. is_reliable is true when n_markets is at
least min_markets_for_metric (5).

## price_spread_ratio
(p75 - p25) / median across markets on one day. A cross-market dispersion measure, not
volatility over time.

## Reference series and is_modelable (dim_commodity_series)
For each commodity code, the variety and grade with the most reliable days. is_modelable is
true when that series has at least min_days_for_modeling (500) reliable days. This is the
scope for forecasting.

## Known limitations
- The source has no quantity or arrivals column, so there are no volume-weighted prices.
- Which markets report on a day shifts the median somewhat, so compare reliable days only.
- Multiple reports for one key have no timestamp, so we cannot tell which is later.
- The source changed market names, commodity spellings and district labels (Nov 2025, Aug to
  Sep 2026). The model maps these, but unmapped changes may remain.
- Nigella (codes 424 and 445) may be one product and is kept separate. Lowercase "kutki"
  rows have prices about 14 times the capitalised rows and are unexplained.
