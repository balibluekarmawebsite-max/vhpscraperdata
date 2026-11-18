"""
inspect_login.py — dump VHP's LOGIN form fields, PII-safe (read-only).

VHP changed its login form in v8.7.115.114 (a separate '@hotelcode' dropdown next to
the Username box). When auto-login stops working after a version bump, run this with
the window sitting on the login page and send me everything it prints — it shows how
the NEW form is laid out (each field's data-cy / name / placeholder / type) so the
auto-login can target the right Username / Password / CAPTCHA boxes.

It NEVER types, clicks, clears or navigates — it only reads — so it won't disturb a
CAPTCHA you're part-way through typing.

    python inspect_login.py             # all three windows (bkds, bkdu, bkv)
    python inspect_login.py --code bkv  # just one

Values are MASKED: only the hotel code (public, starts with '@') is shown; the
username and password show a character count only.
"""
import argparse
import sys

import config
import vhp
from browser import kill_stale_chromedrivers, make_driver_attached
from runlock import RunLock


def _describe(exc):
    first = (str(exc).strip().splitlines() or [""])[0]
    return "{}: {}".format(type(exc).__name__, first or "(no details)")


def _desc_field(el):
    if el is None:
        return "NONE (not found)"
    try:
        return "data-cy={!r} name={!r} placeholder={!r} type={!r}".format(
            el.get_attribute("data-cy"), el.get_attribute("name"),
            el.get_attribute("placeholder"), el.get_attribute("type"))
    except Exception as exc:  # noqa: BLE001
        return "(unreadable: {})".format(_describe(exc))


def _dump_one(prop):
    print("\n===== {} (port {}) =====".format(prop["code"].upper(), prop["debug_port"]))
    try:
        driver = make_driver_attached(prop["debug_port"], config.DOWNLOADS_DIR)
    except Exception as exc:  # noqa: BLE001
        print("  cannot attach (is open-{}.bat running?): {}".format(
            prop["code"], _describe(exc)))
        return
    try:
        print("  URL: {}".format(driver.current_url))
    except Exception:  # noqa: BLE001
        print("  URL: (unreadable)")

    rows = vhp.dump_login_fields(driver)
    if not rows:
        print("  (no visible form controls — is the window on the login page?)")
    else:
        print("  visible form controls:")
        for r in rows:
            bits = []
            for k in ("tag", "type", "data_cy", "name", "id", "placeholder", "aria",
                      "autocomplete", "role", "readonly", "value", "text", "cls"):
                v = r.get(k)
                if v not in (None, "", False):
                    bits.append("{}={!r}".format(k, v))
            print("   - " + "  ".join(bits))

    # Show exactly what the auto-login field-finder would pick on this form, so we can
    # confirm it targets the Username box (not the '@hotelcode' dropdown or CAPTCHA).
    try:
        print("  -> auto-login would use:")
        print("       username: {}".format(_desc_field(vhp._find_username_field(driver))))
        print("       password: {}".format(_desc_field(vhp._first_visible(driver, vhp._PASS_SELECTORS))))
        print("       captcha : {}".format(_desc_field(vhp._captcha_input(driver))))
        hc = vhp._hotelcode_field(driver)
        print("       hotel-code field present: {}".format("yes" if hc is not None else "no"))
    except Exception as exc:  # noqa: BLE001
        print("  (field-finder check failed: {})".format(_describe(exc)))


def main(argv):
    ap = argparse.ArgumentParser(description="Dump VHP login form fields (PII-safe, read-only)")
    ap.add_argument("--code", help="just one property (bkds/bkdu/bkv); default: all three")
    args = ap.parse_args(argv)

    props = config.PROPERTIES
    if args.code:
        props = [p for p in config.PROPERTIES if p["code"].lower() == args.code.lower()]
        if not props:
            print("no property {!r} (use bkds/bkdu/bkv)".format(args.code))
            return 2

    lock = RunLock(config.RUN_LOCK_PATH)
    if not lock.acquire(wait=120):
        print("another VHP run is using Chrome right now — try again in a minute")
        return 1
    try:
        kill_stale_chromedrivers()
        for prop in props:
            _dump_one(prop)
    finally:
        lock.release()
    print("\nSend me everything above. I'll use the field attributes to lock the "
          "auto-login onto the right boxes for the new VHP version.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
