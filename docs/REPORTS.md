# VHP Reports — URLs & Filters (reference)

Every report the scraper pulls, its VHP URL, and the exact filters set before the
export. Source of truth: `config.py` (`REPORTS`, `DAILY_JSON_REPORTS`,
`MONTHLY_JSON_REPORTS`). If you change a filter here, change it in `config.py` — this
file just documents it.

Notes that apply to all reports:

- **Same URL, all 3 properties.** The URLs below are identical for BKDS, BKDU and
  BKV — the logged-in Chrome window (ports 9222 / 9223 / 9224) decides which hotel's
  data you get, not the URL.
- **`period_required: True`** means: if the date/month window can't be set **and
  verified**, the report is **skipped** rather than uploading VHP's wrong default
  window.
- **Segment / checkbox / dropdown filters** are applied best-effort before SEARCH
  (`vhp.configure_report`); most match VHP's own defaults, so pinning them just stops
  drift if someone changes a filter in that window by hand.

---

## 1. CSV reports — `REPORTS` (run by `main.py`, daily / weekly)

### 1.1 `yearly-forecast-of-room-occupancy` — **weekly (Fri)**
- **URL:** `https://e1-vhp.com/fr/report/yearly-forecast-of-room-occupancy`
- **Dashboard:** section **B** → `/api/import` (monthly actuals)
- **Period:** `calendar_year` — month selector set to **January of the current year**, so the export is a clean Jan..Dec of this year.
- **Checkbox:** `Show Revenue` = **ON**
- **Segment Code — untick:** `COMPLIMENT`, `HOUSE USE` (so numbers are net)
- `period_required: True`

### 1.2 `reservation-by-creation-date` — **weekly (Fri)**
- **URL:** `https://e1-vhp.com/fr/reservation-by-creation-date`
- **Dashboard:** section **C** → `/api/import` (full replace of that week's segment rows)
- **Period:** last **Friday .. Thursday** — the 7 full days ending yesterday (`days_back=7, include_today=False` → today−7 .. today−1)
- **Date control:** V-Calendar "From – Until" range picker
- `period_required: True`

### 1.3 `cancelled-reservation-guest` — **daily**
- **URL:** `https://e1-vhp.com/fr/report/cancelled-reservation-guest`
- **Dashboard:** `/api/daily/cancellation` (raw CSV; idempotent — re-pulling a day is safe)
- **Date radio:** `Cancel Date` (not Check-in Date)
- **Dropdowns:** `Reservation Status` = **Guaranteed** · `Guest Profile Type` = **All** · `Room Type` = **All**
- **Checkbox:** `Include Reactive Reservation` = **OFF**
- **Period:** **yesterday only** (`days_back=1, include_today=False` → today−1 .. today−1)
- `period_required: True`
- *To include every cancellation (not just guaranteed): change `Reservation Status` → `All` in `config.py`.*

### 1.4 `yearly-forecast-pickup` — **daily**
*(Same VHP report as 1.1, but the current month instead of January.)*
- **URL:** `https://e1-vhp.com/fr/report/yearly-forecast-of-room-occupancy`
- **Dashboard:** `/api/daily/pickup` (snapshotDate defaults to yesterday)
- **Period:** `current_month_this_year` — month selector = **this month, this year** (rolling 12-month forward view, e.g. run in Oct 2026 → Oct 2026 .. Sep 2027)
- **Checkbox:** `Show Revenue` = **ON**
- **Segment Code — untick:** `COMPLIMENT`, `HOUSE USE`
- `period_required: True`

---

## 2. Daily JSON feeds — `DAILY_JSON_REPORTS` (run by `daily_reports.py`)

These read the page's CSV, aggregate it, and POST a small JSON body (not a raw CSV).

### 2.1 `reservation-daily` — **daily** (`json_reservation`)
- **URL:** `https://e1-vhp.com/fr/reservation`
- **Dashboard:** `/api/daily/reservation`
- **Period:** **yesterday .. tomorrow** (`from_days=-1, to_days=1`), Arrival Date range
- **Views (set per-pull, then merged):**
  - `Reservation` view → today + tomorrow
  - `In House Guest` view → yesterday (guests who already arrived)
- **Pickups come from a second page:** `https://e1-vhp.com/fr/reservation-by-creation-date`
  - bookings **created yesterday**, grouped by agent, **excluding** Cancelled / No-show
- **Columns read:** Reservation Name, Rsv No, Room Number, Arrival, Departure, Nights

### 2.2 `room-departure-daily` — **daily** (`json_departure`)
- **URL:** `https://e1-vhp.com/to/telephone-operator`
- **Dashboard:** `/api/daily/departure`
- **Date control:** single `To Date` picker
- **Views (set per-pull):**
  - `Expected Departure`, To Date = **tomorrow** → covers today + tomorrow
  - `Departed` (date range) → yesterday's already-checked-out rooms
- **Columns read:** Reservation Name, Room Number, Arrival, `Depature` *(VHP header is misspelled)*, Reservation Number

---

## 3. Monthly JSON feeds — `MONTHLY_JSON_REPORTS` (run by `run_monthly.py`, 1st of month)

Report the **previous completed month** by default.

### 3.1 `forecast-room-production` — **monthly** (`json_account_production`, **YTD**)
- **URL:** `https://e1-vhp.com/fr/report/forecast-room-production`
- **Dashboard:** `/api/sales/account-production` (Sales Highlight)
- **Dropdown:** `Display Options` = **Guest Type** (groups per account / channel)
- **Period (YTD):** `{year}-01-01 .. last day of the report month` (e.g. Oct 2026 → 2026-01-01 .. 2026-10-31)
- **Columns read:** account = `Guest Type`, room nights = `Room`, revenue = `Room Revenue`
- `period_required: True`

### 3.2 `forecast-room-by-room-type` — **monthly** (`json_room_types`, report month)
- **URL:** `https://e1-vhp.com/fr/report/forecast-room-by-room-type`
- **Dashboard:** `/api/sales/room-types` (Rooms Analytics)
- **Checkbox:** `Exclude Compliment/House Use` = **ON** (net room nights + revenue)
- **Period (the report month itself):** `{month}-01 .. last day of that month` (e.g. June 2026 → 2026-06-01 .. 2026-06-30)
- **Columns read:** `Room Type`, `Room Night`, `Room Revenue` (from the "Room Type Summary")
- `period_required: True`

### 3.3 `arrival-guest` — **monthly** (`json_guests`, raw CSV — **PII**)
- **URL:** `https://e1-vhp.com/fr/report/arrival-guest`
- **Dashboard:** `/api/sales/guests` (whole CSV posted as-is; the dashboard parses it)
- **Checkbox:** `Display Room Rate` = **ON** (so the rate column is in the CSV)
- **Scope:** **MTD only** — `{month}-01 .. last day of that month`
  - *(YTD is derived on the dashboard by summing monthly MTD posts — a single 10-month VHP query is too heavy for the PC.)*
- **Timeouts:** search 300s · download 300s (the guest query is heavy)
- **Contains guest names (PII):** posted to the dashboard, never committed or printed in full.
- `period_required: True`

---

## Appendix — non-report URLs

| Purpose | URL |
| --- | --- |
| Login | `https://e1-vhp.com/login?hotelcode=<code>` |
| Home / keep-alive touch | `https://e1-vhp.com/` (`config.KEEPALIVE_URL`) |
| Dashboard CSV import (sections B & C) | `https://dashboard.bluekarmasecrets.com/api/import` |
| Dashboard job claim / result (re-pull queue) | `.../api/jobs/claim` · `.../api/jobs/{id}/result` |

## Summary table

| # | Report | URL path | Cadence | Dashboard endpoint | Key filters |
| --- | --- | --- | --- | --- | --- |
| 1.1 | yearly-forecast-of-room-occupancy | `/fr/report/yearly-forecast-of-room-occupancy` | weekly | `/api/import` (B) | Jan-start year · Show Revenue · untick Compliment/House Use |
| 1.2 | reservation-by-creation-date | `/fr/reservation-by-creation-date` | weekly | `/api/import` (C) | Fri..Thu range |
| 1.3 | cancelled-reservation-guest | `/fr/report/cancelled-reservation-guest` | daily | `/api/daily/cancellation` | Cancel Date · Guaranteed · yesterday |
| 1.4 | yearly-forecast-pickup | `/fr/report/yearly-forecast-of-room-occupancy` | daily | `/api/daily/pickup` | current month · Show Revenue · untick Compliment/House Use |
| 2.1 | reservation-daily | `/fr/reservation` (+ `/fr/reservation-by-creation-date`) | daily | `/api/daily/reservation` | yesterday..tomorrow · Reservation + In House Guest views |
| 2.2 | room-departure-daily | `/to/telephone-operator` | daily | `/api/daily/departure` | Expected Departure + Departed views |
| 3.1 | forecast-room-production | `/fr/report/forecast-room-production` | monthly | `/api/sales/account-production` | Guest Type · YTD |
| 3.2 | forecast-room-by-room-type | `/fr/report/forecast-room-by-room-type` | monthly | `/api/sales/room-types` | Exclude Compliment/House Use · report month |
| 3.3 | arrival-guest | `/fr/report/arrival-guest` | monthly | `/api/sales/guests` | Display Room Rate · MTD |
