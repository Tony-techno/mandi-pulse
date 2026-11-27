# data.gov.in Agmarknet API: verified findings (27 Nov 2026)

Resource: Variety-wise Daily Market Prices Data of Commodity
Resource ID: 35985678-0d79-46b4-9ed6-6f13308a1d24
Endpoint: https://api.data.gov.in/resource/<id>?api-key=...&format=json

## Gotchas
- The server hangs on Python's default User-Agent. Send a custom header
  (e.g. "curl/8.5.0"), then calls return in about 1 s.
- The older resource 9ef84268-d588-465a-a308-a864a43d0070 has no API. Don't use it.

## Schema (11 fields, all strings except Arrival_Date)
Arrival_Date (dd/MM/yyyy in records; filter accepts dd-MM-yyyy or dd/MM/yyyy),
Commodity, Commodity_Code, District, Grade, Market, Max_Price, Min_Price,
Modal_Price, State, Variety.
- No arrivals/quantity column.
- Prices are text and must be cast.

## Size and behaviour
- About 83M rows since 2006, updated 2026-11-25.
- Madhya Pradesh: about 7.2M rows; about 2,757 rows per day.
- All India: about 22,900 rows per day. Maharashtra: about 1,600 per day.
- Filters: filters[State], filters[Commodity], filters[Arrival_Date] (exact match).
- Deep paging works (offset 50000 OK). Page size 10000 works but is slow.
- Default order is not chronological: extract per day, not by paging history.

## Decision
Slice: Madhya Pradesh, all commodities, last 2 years, extracted per day.
