"""
config.py — the ONE place you edit for day-to-day setup.

Everything the scraper needs to know about *your* VHP + dashboard lives here:
which properties to log into, which reports to pull, and where to upload them.

Nothing in the other files should need editing for normal operation.
"""
import os
import socket

# Hostname for the JOBS "worker" id, computed defensively: a hostname lookup must
# never break `import config` (which the scheduled run also does).
try:
    _HOSTNAME = socket.gethostname()
except Exception:  # noqa: BLE001
    _HOSTNAME = ""

# Absolute path of this project folder. Everything else is derived from it so
# the project works no matter where it's checked out (C:\vhp-scraper, etc.).
BASE = os.path.dirname(os.path.abspath(__file__))

PROFILES_DIR = os.path.join(BASE, "profiles")
DOWNLOADS_DIR = os.path.join(BASE, "downloads")
LOGS_DIR = os.path.join(BASE, "logs")

# Path to ChromeDriver 109. On Windows this is chromedriver.exe sitting next to
# the code. We point Selenium at it explicitly so Selenium Manager never
# auto-downloads a newer (Win7-incompatible) driver. See README section "Driver".
CHROMEDRIVER_PATH = os.path.join(
    BASE, "chromedriver.exe" if os.name == "nt" else "chromedriver"
)

# Chrome executable — used to RE-LAUNCH a property's window if the scraper finds it
# CLOSED (self-heal after a PC restart / crash). Empty = auto-detect the usual
# install paths; override with the CHROME_PATH env var if Chrome lives elsewhere.
CHROME_PATH = os.environ.get("CHROME_PATH", "")
# Launch flags for an auto-reopened window. KEEP IN SYNC with open-*.bat (memory
# trim + keep-awake). The per-property --remote-debugging-port and --user-data-dir
# are added by browser.launch_chrome(); the login URL is the property's home_url.
CHROME_LAUNCH_FLAGS = [
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-background-timer-throttling",
    "--disable-backgrounding-occluded-windows",
    "--disable-renderer-backgrounding",
    "--disable-features=CalculateNativeWinOcclusion",
]


# ---------------------------------------------------------------------------
# DASHBOARD TOKEN (resolved once, used by UPLOAD + JOBS below)
# ---------------------------------------------------------------------------
def _clean_secret(val):
    """Tidy a pasted secret so a small editing slip doesn't silently break auth
    (the usual cause of HTTP 401 'invalid token'): take the first real line, drop a
    leading 'export '/'KEY=' assignment and surrounding quotes. A real token's own
    base64 '=' padding is at the END, and we only strip a leading NAME= whose name
    looks like a token var, so this never eats part of the token."""
    if not val:
        return val
    for line in val.splitlines():  # first non-empty, non-comment line
        line = line.strip()
        if line and not line.startswith("#"):
            val = line
            break
    if val.lower().startswith("export "):
        val = val[len("export "):].strip()
    import re as _re
    m = _re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$", val)
    if m and any(k in m.group(1).upper() for k in ("TOKEN", "KEY", "SECRET", "API")):
        val = m.group(2).strip()
    if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
        val = val[1:-1].strip()
    return val


def _read_secret_file(*names):
    """Read a one-line secret from the first existing git-ignored file in BASE.
    This is the RELIABLE source for scheduled runs: Windows Task Scheduler does
    not always inherit a setx'd user environment variable, so the daily/weekly
    tasks can end up with an empty token even when your interactive session has
    it. A file next to the code is read the same way by every run.

    Read as utf-8-sig so a BOM that Notepad may add on save is stripped (a BOM
    silently corrupts the token -> 401), then _clean_secret() tidies quotes/prefix."""
    for name in names:
        p = os.path.join(BASE, name)
        try:
            if os.path.isfile(p):
                with open(p, "r", encoding="utf-8-sig") as fh:
                    val = _clean_secret(fh.read().strip())
                if val:
                    return val
        except Exception:  # noqa: BLE001
            pass
    return ""


# The dashboard API token. The FILE is the source of truth (precedence 1) so that
# updating import_token.txt always takes effect — otherwise a stale IMPORT_API_TOKEN
# environment variable left over from an old `setx` would silently override your
# updated file and cause HTTP 401 on interactive runs (the scheduled task doesn't
# inherit that env var, so the two would disagree). Order of precedence:
#   1. import_token.txt / .import_token in C:\vhp-scraper (one line, no quotes)
#   2. IMPORT_API_TOKEN environment variable (fallback if the file is missing)
# The file is git-ignored, so the secret is never committed.
IMPORT_API_TOKEN = (_read_secret_file("import_token.txt", ".import_token")
                    or os.environ.get("IMPORT_API_TOKEN", ""))

# ---------------------------------------------------------------------------
# PROPERTIES
# ---------------------------------------------------------------------------
# One entry per property. Each `profile` folder isolates that property's login
# (like having 3 separate Chrome profiles), so BKDS / BKDU / BKV never clash.
#
# TODO: paste the real VHP home URL for each property into `home_url`.
#
# NOTE: If VHP is actually ONE login with a property picker (not three separate
# accounts), see README section "Login model" — you'd use a single profile and
# a "select property" step instead of three profiles.
PROPERTIES = [
    # All 3 properties use the SAME login page (https://e1-vhp.com/login) with
    # DIFFERENT accounts. Each property's own Chrome profile holds its saved
    # session, so the 3 logins never clash.
    # `debug_port` = the remote-control port each property's Chrome window is
    # opened on (by open-<code>.bat). The scraper attaches to that port and
    # drives the window you already logged into. One port per property.
    {
        "code": "bkds",
        "name": "Blue Karma Dijiwa Seminyak",
        "profile": os.path.join(PROFILES_DIR, "bkds"),
        "home_url": "https://e1-vhp.com/login",
        "debug_port": 9222,
    },
    {
        "code": "bkdu",
        "name": "Blue Karma Dijiwa Ubud",
        "profile": os.path.join(PROFILES_DIR, "bkdu"),
        "home_url": "https://e1-vhp.com/login",
        "debug_port": 9223,
    },
    {
        "code": "bkv",
        "name": "Blue Karma Village",
        "profile": os.path.join(PROFILES_DIR, "bkv"),
        "home_url": "https://e1-vhp.com/login",
        "debug_port": 9224,
    },
]

# ---------------------------------------------------------------------------
# REPORTS
# ---------------------------------------------------------------------------
# Defined ONCE and reused for every property (same VHP UI across properties).
# Every report is pulled the same way (handled in vhp.py):
#   open the URL -> set the period -> click SEARCH -> Print -> "Print CSV"
#   -> the CSV downloads -> we rename + upload it.
#
# Fields:
#   name     : report slug. Matches the VHP page URL AND the CSV filename VHP
#              produces, and is used in our saved filename + upload tag.
#   cadence  : "daily", "weekly", "monthly", or "both" — which run picks it up.
#   url      : deep-link to the report page.
#   period   : how to set the date filter before searching (handled in vhp.py):
#                "last_7_days"   -> the 7 days ending today (today-6 .. today)
#                "current_month" -> 1st of this month .. today
#                {"days_back": N, "include_today": bool}
#                                -> trailing N-day window; include_today False
#                                   ends on yesterday (today-N .. today-1)
#                None            -> leave VHP's default, just press SEARCH
#   period_required (optional): True = if the date range can't be set AND
#                verified, SKIP the report instead of uploading a wrong-period
#                CSV. Leave OFF until set_period is confirmed for that report.
REPORTS = [
    {
        "name": "yearly-forecast-of-room-occupancy",
        # WEEKLY (Fridays, via `main.py weekly`): the full calendar-year occupancy
        # view feeds the dashboard IMPORT (section B). The DAILY forward pickup is a
        # SEPARATE report below (yearly-forecast-pickup). So this no longer runs daily.
        "cadence": "weekly",
        "url": "https://e1-vhp.com/fr/report/yearly-forecast-of-room-occupancy",
        # Dashboard import: section B (monthly ACTUALS only; never budget/LY).
        "section": "B",
        "source": "vhp:yearly-forecast",
        # The report shows 12 months FROM its start month (an Element-UI month
        # picker). "calendar_year" sets the start to JANUARY of the current year,
        # so the export is always a clean Jan..Dec of this year — closed months
        # are actuals, the current month updates daily, later months are forecast.
        # (VHP's own default starts at the CURRENT month, which would put next
        # year's forecast into Jan..Sep — so we set January explicitly.)
        "period": "calendar_year",
        # Gate ON: if the January start can't be set AND verified, SKIP rather
        # than upload the wrong (current-month-start) export.
        "period_required": True,
        # Filter settings applied before SEARCH (best-effort; see vhp.configure_report):
        "checkboxes": {"Show Revenue": True},
        # Exact VHP option labels to turn OFF in the Segment Code list.
        "segment_untick": ["COMPLIMENT", "HOUSE USE"],
        # NOTE: the daily /api/daily/pickup feed is handled by the SEPARATE
        # current-month report below (yearly-forecast-pickup, cadence "daily"). This
        # weekly January-start pull deliberately does NOT copy itself to
        # /api/daily/pickup — doing so would overwrite the correct current-month
        # pickup on Fridays (both default snapshotDate to yesterday -> same slot).
    },
    {
        "name": "reservation-by-creation-date",
        "cadence": "weekly",
        "url": "https://e1-vhp.com/fr/reservation-by-creation-date",
        # Weekly run is scheduled for FRIDAY. This selects last Friday .. this
        # Thursday — the 7 full days ending the day before the run (yesterday).
        # (days_back=7, include_today=False -> today-7 .. today-1.)
        "period": {"days_back": 7, "include_today": False},
        # Dashboard import: section C (full replace of that week's segment rows).
        "section": "C",
        "source": "vhp:reservation-by-creation-date",
        # Verified working (V-Calendar date picker). Gate ON: if the date range
        # can't be set AND verified, SKIP this report rather than upload a CSV
        # with VHP's default (wrong) window.
        "period_required": True,
    },
    {
        # Cancellation report (cancelled-reservation-guest) — daily.
        # Date control = the SAME V-Calendar range picker as the reservation
        # report (data-cy="field-date", "From - Until"). It posts the RAW CSV to a
        # dedicated endpoint (property + file); the dashboard parses + de-dups it
        # (idempotent -> re-posting a day is safe), so we never filter rows here.
        # The date-type radio is forced to "Cancel Date" (select_radio) and the
        # window is yesterday-only (period), both gated by period_required so a
        # wrong-window CSV is skipped rather than posted.
        #
        # To include EVERY cancellation regardless of guarantee type, change
        # "Reservation Status" in `dropdowns` below from "Guaranteed" to "All" (the
        # endpoint is idempotent, so a day can be re-pulled afterwards).
        "name": "cancelled-reservation-guest",
        "cadence": "daily",
        "url": "https://e1-vhp.com/fr/report/cancelled-reservation-guest",
        "section": "D",        # for logging only — this report uses its own endpoint
        "source": "vhp:cancelled-reservation-guest",
        # Custom upload endpoint (NOT /api/import): post the raw CSV + property.
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/daily/cancellation",
            "require_ok": False,   # idempotent endpoint; accept any 2xx
            # AUTH: by default this sends the SAME bearer token as /api/import
            # (import_token.txt / IMPORT_API_TOKEN). If this endpoint uses a
            # DIFFERENT token (a 401 "invalid token" means it does), put that token
            # in a git-ignored file and name it here — e.g.
            #   "token_file": "cancellation_token.txt",
            # or point at an env var with  "token_env": "CANCELLATION_API_TOKEN".
        },
        # Filter the date range by CANCEL DATE (not Check-in Date) — selected
        # before the range is set. (The radio's aria-label on the page.)
        "select_radio": "Cancel Date",
        # Pin the left-panel filters to match the agreed report (so the daily scrape
        # is deterministic and can't drift if someone changes a filter in that
        # window). Best-effort: if a control can't be set, it logs it and carries on
        # (these values are also VHP's defaults). Change "Guaranteed" -> "All" above
        # to include non-guaranteed cancellations.
        "dropdowns": {
            "Reservation Status": "Guaranteed",
            "Guest Profile Type": "All",
            "Room Type": "All",
        },
        "checkboxes": {"Include Reactive Reservation": False},
        # Daily window: YESTERDAY only, by cancel date. The 6am run pulls the
        # previous (complete) day's cancellations — e.g. run on 19 Oct -> cancel
        # date 18/10..18/10. (days_back=1, include_today=False -> today-1..today-1.)
        "period": {"days_back": 1, "include_today": False},
        "period_required": True,   # skip rather than post a wrong-window CSV
    },
    {
        # FORWARD PICKUP — a SEPARATE daily pull of the SAME VHP report as
        # yearly-forecast-of-room-occupancy, but with the month selector on the
        # CURRENT month (current year) so the export is a rolling 12-month FORWARD
        # view from this month (e.g. run in Oct 2026 -> 10/2026 = Oct 2026 .. Sep
        # 2027). This captures near-term occupancy that actually has bookings
        # (Oct/Nov/Dec show real Room Occupied), plus forward visibility into next
        # year. It is distinct from the current-year Jan-start pull (which also feeds
        # /api/import section B); this one posts ONLY to /api/daily/pickup.
        # (An earlier version used NEXT year (10/2027) but that window is all future
        # and came back empty — the dashboard needs this month of the CURRENT year.)
        "name": "yearly-forecast-pickup",
        "cadence": "daily",
        "url": "https://e1-vhp.com/fr/report/yearly-forecast-of-room-occupancy",
        "section": "D",        # logging only — uses its own /api/daily/pickup endpoint
        "source": "vhp:yearly-forecast-pickup",
        # Only endpoint: /api/daily/pickup (property + snapshotDate=today + the CSV).
        # Same bearer token as /api/import.
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/daily/pickup",
            # No snapshotDate — the dashboard defaults an absent one to YESTERDAY.
            "require_ok": False,   # idempotent daily snapshot; accept any 2xx
        },
        # Month selector = THIS month, current year (dynamic). Run in Oct 2026 ->
        # 10/2026; Nov 2026 -> 11/2026; and so on.
        "period": "current_month_this_year",
        "period_required": True,   # skip rather than post a wrong-window CSV
        "checkboxes": {"Show Revenue": True},
        "segment_untick": ["COMPLIMENT", "HOUSE USE"],
    },
]

# ---------------------------------------------------------------------------
# DAILY JSON FEEDS — derived reports that POST aggregated JSON (not a raw CSV)
# ---------------------------------------------------------------------------
# These two are NOT in REPORTS above because they don't follow the CSV-upload
# path: the scraper reads the page's CSV export, aggregates it, and POSTs a small
# JSON body (daily_reports.py + daily_json.py). Kept here so the daily run and the
# standalone tester (run_daily_json.py) share one definition without disturbing
# the proven CSV reports. Column names are the live BKV export headers.
DAILY_JSON_REPORTS = [
    {
        # RESERVATION -> POST /api/daily/reservation
        #   arrivals[]: distinct rooms arriving yesterday / today / tomorrow
        #   pickups[] : those arrivals grouped by (raw) agent -> roomNights + reservations
        # One pull: Arrival Date range = yesterday..tomorrow, then split by date.
        "name": "reservation-daily",
        "kind": "json_reservation",
        "cadence": "daily",
        "url": "https://e1-vhp.com/fr/reservation",
        "period": {"from_days": -1, "to_days": 1},   # yesterday .. tomorrow
        "period_required": True,   # skip rather than send a wrong-window payload
        # NOTE: the "Reservation Status" view is NOT set here — daily_reports
        # pulls TWICE ("Reservation" for today+tomorrow, "In House Guest" for
        # yesterday's already-arrived guests) and merges, because no single view
        # spans all three days. Each pull sets + verifies the view itself.
        "section": "D",            # logging only — uses its own JSON endpoint
        "source": "vhp:reservation-daily",
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/daily/reservation",
            "require_ok": False,   # idempotent daily snapshot; accept any 2xx
            # If this endpoint uses a DIFFERENT bearer token than /api/import, add
            #   "token_file": "reservation_token.txt",  (git-ignored) or
            #   "token_env": "RESERVATION_API_TOKEN".
        },
        "columns": {   # /fr/reservation columns, used for ARRIVALS (distinct rooms)
            "agent": "Reservation Name",
            "rsvno": "Rsv No",
            "room": "Room Number",
            "arrival": "Arrival",
            "departure": "Departure",
            "nights": "Nights",
        },
        # PICKUPS come from a DIFFERENT page: 'Reservation By Creation Date',
        # filtered to bookings CREATED yesterday, grouped by agent, RN = Night ×
        # Room Quantity, excluding Cancelled / No-show (per dashboard §13). The
        # /fr/reservation arrival view can't give this (a booking created yesterday
        # can arrive any future date).
        "pickups_source": {
            "url": "https://e1-vhp.com/fr/reservation-by-creation-date",
            "columns": {
                "agent": "Reservation Name",
                "night": "Night",
                "qty": "Room Quantity",
                "resid": "Reservation Number",
                "status": "Status",
            },
            "exclude_statuses": ["cancel", "no show", "no-show"],
        },
    },
    {
        # ROOM DEPARTURE -> POST /api/daily/departure
        #   departures[]: distinct rooms departing yesterday / today / tomorrow
        # The Expected-Departure view is anchored on a single "To Date" that shows
        # guests in-house AS OF that date (Arrival <= ToDate, Departure > ToDate), so
        # rooms departing on D come from the pull with To Date = D-1 (filtered to
        # Depature == D). That's one pull per target date (3 per run).
        "name": "room-departure-daily",
        "kind": "json_departure",
        "cadence": "daily",
        "url": "https://e1-vhp.com/to/telephone-operator",
        "section": "D",
        "source": "vhp:room-departure-daily",
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/daily/departure",
            "require_ok": False,
        },
        # The Display view is set PER-PULL by daily_reports (Expected Departure for
        # today+tomorrow, Departed for yesterday), because the To Date picker only
        # allows today/future, so yesterday's checkouts must come from 'Departed'.
        "to_date_label": "To Date",
        "columns": {
            "agent": "Reservation Name",
            "room": "Room Number",
            "arrival": "Arrival",
            "departure": "Depature",   # NOTE: VHP's column header is misspelled
            "rsvno": "Reservation Number",
        },
    },
]


def daily_json_report(name):
    """Look up a DAILY_JSON_REPORTS entry by name (reservation-daily /
    room-departure-daily), or None."""
    return next((r for r in DAILY_JSON_REPORTS if r["name"] == name), None)


# ---------------------------------------------------------------------------
# MONTHLY JSON feeds — NOT run by main.py daily/weekly. Pulled once a month by
# run_account_production.py (and optionally a run-monthly.bat scheduled task on
# the 1st, reporting the previous completed month).
# ---------------------------------------------------------------------------
MONTHLY_JSON_REPORTS = [
    {
        # ACCOUNT PRODUCTION (YTD) -> POST /api/sales/account-production (Sales Highlight).
        # VHP 'Forecast Room Production' with Display = Guest Type groups per account
        # (agent/channel). We set the Date range to YTD: {year}-01-01 .. last day of
        # the report month (e.g. Oct 2026 -> 2026-01-01..2026-10-31), read each account
        # row's Room (= room nights) + Room Revenue, and POST the per-account totals.
        "name": "forecast-room-production",
        "kind": "json_account_production",
        "cadence": "monthly",
        "url": "https://e1-vhp.com/fr/report/forecast-room-production",
        "section": "D",            # logging only — uses its own /api/sales endpoint
        "source": "vhp:forecast-room-production",
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/sales/account-production",
            "require_ok": False,   # idempotent (re-send replaces the month); accept any 2xx
            # Default token = the shared IMPORT_API_TOKEN. If /api/sales uses a
            # SEPARATE token (SALES_API_TOKEN), uncomment ONE of:
            #   "token_env": "SALES_API_TOKEN",
            #   "token_file": "sales_token.txt",   # git-ignored
        },
        # Group per account. Best-effort (VHP already defaults to Guest Type); if it
        # can't be set we still read the Guest Type column.
        "dropdowns": {"Display Options": "Guest Type"},
        # The Date range (YTD) is set at run time from the report month; gate ON so a
        # wrong/failed range SKIPS rather than posting a wrong-window total.
        "period_required": True,
        "columns": {"account": "Guest Type", "room_nights": "Room", "revenue": "Room Revenue"},
    },
    {
        # ROOM TYPES (monthly, actuals) -> POST /api/sales/room-types (Rooms Analytics).
        # VHP 'Forecast Room by Room Type'. Unlike account-production this is the REPORT
        # MONTH ITSELF (not YTD): Date range = {month}-01 .. last day of that month
        # (e.g. June 2026 -> 2026-06-01..2026-06-30). We read the per-room-type totals
        # (the report's 'Room Type Summary'), NET of Compliment/House Use.
        "name": "forecast-room-by-room-type",
        "kind": "json_room_types",
        "cadence": "monthly",
        "url": "https://e1-vhp.com/fr/report/forecast-room-by-room-type",
        "section": "D",            # logging only — uses its own /api/sales endpoint
        "source": "vhp:forecast-room-by-room-type",
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/sales/room-types",
            "require_ok": False,   # idempotent (re-send replaces the month)
            # Default token = IMPORT_API_TOKEN. For a separate SALES_API_TOKEN add
            #   "token_env": "SALES_API_TOKEN",  or  "token_file": "sales_token.txt".
        },
        # Tick 'Exclude Compliment/House Use' so room nights + revenue are NET.
        "checkboxes": {"Exclude Compliment/House Use": True},
        # Date range (the report month) set at run time; gate ON to skip a bad window.
        "period_required": True,
        "columns": {"room_type": "Room Type", "room_nights": "Room Night", "revenue": "Room Revenue"},
    },
    {
        # GUESTS (monthly) -> POST /api/sales/guests (raw CSV; the dashboard parses it).
        # VHP 'Arrival Guest'. Pulled for TWO scopes per month, each as its own POST:
        #   MTD -> Date range = {month}-01 .. last day of that month
        #   YTD -> Date range = {year}-01-01 .. last day of that month
        # The whole CSV is posted AS-IS (no column map). It contains GUEST NAMES
        # (PII): it is read + POSTed to the dashboard, never committed or printed in
        # full (the dry-run shows only a byte count + the header row).
        "name": "arrival-guest",
        "kind": "json_guests",
        "cadence": "monthly",
        "url": "https://e1-vhp.com/fr/report/arrival-guest",
        "section": "D",            # logging only — uses its own /api/sales endpoint
        "source": "vhp:arrival-guest",
        "upload": {
            "url": "https://dashboard.bluekarmasecrets.com/api/sales/guests",
            "require_ok": False,   # idempotent (re-send replaces); accept any 2xx
            # Default token = IMPORT_API_TOKEN. For a separate SALES_API_TOKEN add
            #   "token_env": "SALES_API_TOKEN",  or  "token_file": "sales_token.txt".
        },
        # Tick 'Display Room Rate' so the CSV includes the rate column before export.
        "checkboxes": {"Display Room Rate": True},
        # MTD only for now. A single 10-month YTD query is too heavy for VHP / this PC
        # to load even in 5 min, so we don't scrape it. YTD is better derived on the
        # dashboard by summing the monthly MTD posts it already receives; if a VHP YTD
        # CSV is truly needed, pull it in monthly CHUNKS and concatenate (add "YTD"
        # back here + handle it in run_guests). See the note to the dashboard agent.
        "scopes": ["MTD"],
        "period_required": True,   # skip a scope whose date range can't be set
        # Give the (still monthly) guest query room to return + export.
        "search_timeout": 300,
        "download_timeout": 300,
    },
]


def monthly_json_report(name):
    """Look up a MONTHLY_JSON_REPORTS entry by name (e.g. forecast-room-production)."""
    return next((r for r in MONTHLY_JSON_REPORTS if r["name"] == name), None)

# ---------------------------------------------------------------------------
# UPLOAD
# ---------------------------------------------------------------------------
# The scraper POSTs each downloaded file to the dashboard, which runs its
# existing CSV/XLSX column mapping and writes to Postgres.
#
# TODO: confirm the exact endpoint path + form field name from the dashboard
# repo. If the endpoint needs auth, put the bearer token in the VHP_UPLOAD_TOKEN
# environment variable (preferred) or paste it into `token` below.
# Dashboard import API (see VHP_INTEGRATION.md). The scraper POSTs each file to
# /api/import with property + section + week_ending; the dashboard's AI extracts
# it. Put the shared secret in the IMPORT_API_TOKEN environment variable — never
# commit it. (uploader.py sends field name "file" and hard-codes the contract.)
UPLOAD = {
    "url": "https://dashboard.bluekarmasecrets.com/api/import",
    "token": IMPORT_API_TOKEN,
    "timeout": 180,
    "retry_backoffs": [2, 4, 8, 16],  # seconds; retried only on network / 429 / 5xx
}

# ---------------------------------------------------------------------------
# JOBS — on-demand scraping requested from the dashboard (optional feature)
# ---------------------------------------------------------------------------
# When enabled, poller.py runs continuously on this PC and asks the dashboard
# for queued scrape requests (the dashboard can't reach IN to this office PC, so
# the PC reaches OUT and polls). For each job it scrapes the requested period and
# uploads the result through the same /api/import endpoint, then reports the job
# done/failed. See VHP_JOBS_INTEGRATION.md for the full contract (and the
# dashboard-side endpoints your dashboard agent builds).
#
# Set "enabled": False to turn the whole feature off (the scheduled daily/weekly
# runs are unaffected — they don't use any of this).
JOBS = {
    "enabled": True,
    # Scraper -> dashboard endpoints (built on the dashboard per the spec):
    #   claim_url  : POST -> hands back the oldest queued job (or none), atomically
    #   result_url : POST -> records a job's outcome ({id} is replaced per job)
    "claim_url": "https://dashboard.bluekarmasecrets.com/api/jobs/claim",
    "result_url": "https://dashboard.bluekarmasecrets.com/api/jobs/{id}/result",
    # Reuse the upload token by default (same shared secret). Set a separate
    # VHP_JOBS_TOKEN env var if you'd rather the queue use its own token.
    "token": os.environ.get("VHP_JOBS_TOKEN", "") or IMPORT_API_TOKEN,
    # A name for THIS PC in the dashboard's job records (who claimed the job).
    "worker": os.environ.get("VHP_WORKER_ID", "") or _HOSTNAME or "vhp-pc",
    "poll_interval": 120,   # seconds to wait between polls when the queue is empty
    "timeout": 60,          # HTTP timeout (seconds) for claim/result calls
    "retry_backoffs": [2, 4, 8, 16],  # retry claim/result on network / 429 / 5xx
}

# Lock file that serialises Chrome access so an on-demand job (poller.py) and the
# scheduled run (main.py) never overlap and kill each other's chromedriver.
RUN_LOCK_PATH = os.path.join(BASE, "vhp-run.lock")

# "A pull/re-pull is in progress" flag. The poller (poller.py) raises this the
# moment it claims a dashboard job and keeps it fresh until its queue drains; the
# keep-alive (keepalive.py) checks it FIRST and skips its hard-refresh so it never
# navigates a VHP window mid-pull. The run lock already stops the two from driving
# Chrome at the SAME instant, but a BURST of re-pull jobs releases and re-takes the
# lock between feeds — this flag keeps the refresh fully stood down for the whole
# burst, and lets it resume the moment the poller goes idle. Freshness-based: a flag
# older than PULL_ACTIVE_STALE means the poller died without clearing it, so the
# keep-alive resumes on its own (a dead poller isn't pulling anything).
PULL_ACTIVE_PATH = os.path.join(BASE, "vhp-pull-active.flag")
PULL_ACTIVE_STALE = 20 * 60   # seconds a pull flag stays "active" without a refresh

# Export file extension VHP's "Print CSV" produces (used when renaming).
EXPORT_EXT = "csv"

# How long to wait (seconds) for a download to finish before giving up.
DOWNLOAD_TIMEOUT = 120

# Page the keep-alive touches every couple of minutes to keep the VHP session warm.
# Use the LIGHT home page (not the heavy yearly-forecast report) so the frequent
# hard-refresh doesn't pile up browser memory. Any authenticated VHP URL works; the
# keep-alive just confirms it isn't bounced to /login.
KEEPALIVE_URL = "https://e1-vhp.com/"

# The keep-alive refreshes the 3 windows ONE AT A TIME; this is the pause (seconds)
# between them so no two windows are reloading — and holding peak memory — at the
# same moment. That overlap is what OOM-crashes the low-RAM office PC ("Aw, Snap!
# Out of Memory"). Each window is ALSO parked on about:blank before its refresh to
# free the previous page's memory first. Raise this if the crash still happens; set
# it to 0 to refresh back-to-back (not recommended on the office PC).
KEEPALIVE_STAGGER_SECONDS = 8.0

# ---------------------------------------------------------------------------
# PACING / MEMORY RELIEF
# ---------------------------------------------------------------------------
# VHP's heavy reports (the yearly occupancy matrix especially) can crash Chrome
# with "Aw, Snap! Out of Memory" when they render back-to-back in a long-lived
# window. These pauses slow the run DOWN so the renderer has time to release
# memory between reports, and the filter clicks don't burst-render. All values are
# in SECONDS; raise any of them if the crash still happens. Set a delay to 0 to
# turn just that pause off. (The run has plenty of spare time at 6am, so slow is
# fine.)
PACING = {
    "between_reports":      8.0,   # pause after each report before the next one
    "between_properties":  20.0,   # pause between properties (BKDS -> BKDU -> BKV)
    "filter_step":          0.8,   # extra pause between individual filter clicks
    "park_between_reports": True,  # park the tab on about:blank between reports to
                                   #   FREE the heavy grid's memory before the next
    "park_settle":          2.5,   # settle time after parking on about:blank
    # --- AFTER SEARCH, BEFORE DOWNLOAD -----------------------------------------
    # After a filtered SEARCH the old (e.g. GROSS) grid stays on screen until the
    # filtered XHR re-renders it NET. Exporting too early grabs the stale grid (the
    # screen then shows the right numbers but the CSV is wrong). These make the
    # export WAIT until the on-screen data has finished updating.
    "after_search":         3.0,   # min wait after SEARCH before trusting the grid
    "data_stable":          3.0,   # require the grid UNCHANGED this long (re-render done)
    "before_export":        2.5,   # final pause after it settles, before Print -> CSV
}


def pace(key, default=0.0):
    """A configurable delay (seconds) from PACING (see the PACING comment above).
    Missing key / bad value -> `default`. Used by the run loop and the scraper to
    slow things down for memory relief."""
    try:
        return float((PACING or {}).get(key, default))
    except (TypeError, ValueError):
        return default

# Folders to watch for a finished download. We prefer our own downloads/ dir,
# but Chrome (attached to an existing window) can land files in the user's
# default Downloads after a page navigation — so watch both.
DOWNLOAD_WATCH = [
    DOWNLOADS_DIR,
    os.path.join(os.path.expanduser("~"), "Downloads"),
]

# Optional failure alerting. Leave webhook empty to disable Slack alerts.
ALERTS = {
    "slack_webhook": os.environ.get("VHP_SLACK_WEBHOOK", ""),
}

# ---------------------------------------------------------------------------
# CREDENTIALS
# ---------------------------------------------------------------------------
# Per-property VHP logins. Create credentials.py (copy credentials.example.py)
# and fill it in — it is git-ignored, so passwords never get committed.
# Environment variables VHP_<CODE>_USER / VHP_<CODE>_PASS override the file.
try:
    from credentials import CREDENTIALS as _CREDS
except Exception:  # file not created yet
    _CREDS = {}


def report_by_section(section):
    """Return the REPORTS entry whose dashboard section matches (e.g. 'B' or 'C'),
    or None. Used by poller.py to map an on-demand job's section to the report
    definition it should scrape. Case-insensitive."""
    want = (section or "").strip().upper()
    for r in REPORTS:
        if (r.get("section") or "").strip().upper() == want:
            return r
    return None


def report_by_name(name):
    """Return the REPORTS entry with this exact `name`, or None. Needed where a
    section letter is ambiguous (several reports share section 'D') — e.g. the
    section-D daily re-pull maps a feed to a specific report by name."""
    return next((r for r in REPORTS if r.get("name") == name), None)


def get_credentials(code):
    """Return (username, password) for a property code, or None if unset."""
    entry = _CREDS.get(code, {})
    user = entry.get("username") or os.environ.get("VHP_{}_USER".format(code.upper()), "")
    pwd = entry.get("password") or os.environ.get("VHP_{}_PASS".format(code.upper()), "")
    if user and pwd:
        return user, pwd
    return None


# ---------------------------------------------------------------------------
# AUTO-CAPTCHA LOGIN (opt-in; the user accepted the account lock-out risk)
# ---------------------------------------------------------------------------
# After a VHP timeout the bot can OCR the numeric login CAPTCHA and sign in by
# itself, instead of only alerting a human. This is deliberately HIGH-PRECISION /
# LOW-RECALL and heavily safeguarded, because repeated FAILED logins are exactly
# what would lock the VHP account:
#   * it only submits when several image preprocessings AGREE on the digits;
#   * it makes ONE submit per detected logout and waits AUTO_CAPTCHA_COOLDOWN_SEC
#     between real submits (per property);
#   * it SHUTS ITSELF OFF after AUTO_CAPTCHA_MAX_FAILURES failed logins in a row
#     and stays off until a human logs in successfully (which re-arms it);
#   * it never touches the login form while a human is typing (CAPTCHA box
#     non-empty), and never runs if pytesseract/Tesseract aren't installed.
# Turn it OFF instantly WITHOUT editing code: create the file logs/.no_auto_captcha
# (see AUTO_CAPTCHA_KILL_FILE), or set the env var VHP_NO_AUTO_CAPTCHA=1.
AUTO_CAPTCHA_ENABLED = True
AUTO_CAPTCHA_COOLDOWN_SEC = 300     # min seconds between two real submits
AUTO_CAPTCHA_MAX_FAILURES = 2       # consecutive failed logins -> auto-off
# Also auto-login when a keep-alive tick FINDS VHP already sitting on the login page
# (not only when the bot itself bounced there) — for an unattended scraper PC. The
# auto-login still backs off the instant the CAPTCHA box has text (a human typing),
# so it won't fight a real manual login. Set False to only wait for a human there.
AUTO_LOGIN_ON_OPEN_LOGIN = True
CAPTCHA_MIN_LEN = 4                 # plausible CAPTCHA length range (digits)
CAPTCHA_MAX_LEN = 8
CAPTCHA_LEN = 6                     # EXACT expected length (VHP = 6 digits); 0 = use
                                    # the MIN/MAX range only. Exact length cuts false reads.
CAPTCHA_MIN_VOTES = 3              # how many preprocessings must agree to auto-submit
                                    # (higher = safer/rarer; lower = more attempts)
# Trained-CNN reader (captcha_cnn.npz). The CNN gives a confidence (lowest per-digit
# softmax prob); the bot SUBMITS only at/above this, else it refreshes the CAPTCHA
# (no login attempt). Raise toward 0.99 to submit less often but even more safely.
CAPTCHA_CNN_MIN_CONF = 0.99   # held-out: 100% correct among >=0.99 reads (safest).
                              # Lower toward 0.97 to submit more often (~97% correct).
CAPTCHA_SOLVE_TRIES = 10      # on a logout, read up to N CAPTCHAs (refreshing the
                              # image between — NO submit) until one is confident,
                              # then submit that one. ~30% are confident per read, so
                              # 10 tries ~= 97% chance of an auto-login without a human.
AUTO_CAPTCHA_KILL_FILE = os.path.join(LOGS_DIR, ".no_auto_captcha")


def auto_captcha_enabled():
    """Master switch for auto-CAPTCHA login, checked at RUNTIME so the kill-file /
    env var take effect immediately (no restart needed)."""
    if os.environ.get("VHP_NO_AUTO_CAPTCHA"):
        return False
    try:
        if os.path.exists(AUTO_CAPTCHA_KILL_FILE):
            return False
    except OSError:
        pass
    return bool(AUTO_CAPTCHA_ENABLED)
