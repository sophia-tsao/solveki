"""Measure real request latency on the staging backend and fail on a blown budget.

Run by .github/workflows/staging-deploy.yml right after it deploys staging, so
the first requests hit a brand-new instance. Budgets live in perf_budgets.json.

Each budget is checked against the server's own time (the Server-Timing header
from RequestLoggingMiddleware), so the network between GitHub and Cloud Run
doesn't count. The total time the client saw is reported too, for context. An
endpoint over budget is measured once more before it fails, so one slow
sample from a noisy neighbour doesn't fail the run.

Signs in as the perf account through auth/perf-login/ (X-Perf-Token header).
Standard library only, so the workflow needs no installs.

With --idle SECONDS it instead checks the slow case seen in production on
2026-12-22 (/auth/me/ 14.3 s, then /deck/ 12.8 s): it signs in and loads a
deck, sits idle long enough for Neon to suspend, then times a signed-in
/auth/me/ and /deck/ against the after_idle_* budgets. Run by
staging-idle-check.yml.

    API=https://... PERF_LOGIN_TOKEN=... python scripts/perf/perf_check.py
    API=https://... PERF_LOGIN_TOKEN=... python scripts/perf/perf_check.py --idle 420
"""
import datetime
import http.cookiejar
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = os.environ["API"].rstrip("/")
TOKEN = os.environ["PERF_LOGIN_TOKEN"]
BUDGETS = json.loads((Path(__file__).parent / "perf_budgets.json").read_text())
SAMPLES = BUDGETS.get("samples", 10)
TODAY = datetime.datetime.now(datetime.timezone.utc).date().isoformat()

_opener = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())
)


def request(method, path, headers=None):
    """Send one request; return (server_ms, total_ms). Fails on a non-2xx."""
    req = urllib.request.Request(API + path, method=method, headers=headers or {}, data=b"" if method == "POST" else None)
    start = time.perf_counter()
    try:
        with _opener.open(req, timeout=120) as resp:
            resp.read()
            timing = resp.headers.get("Server-Timing", "")
    except urllib.error.HTTPError as exc:
        sys.exit(f"::error::{method} {path} returned HTTP {exc.code}")
    total = (time.perf_counter() - start) * 1000
    match = re.search(r"app;dur=([\d.]+)", timing)
    if not match:
        sys.exit(f"::error::{method} {path} has no Server-Timing header; is the new code deployed?")
    # The db/connect split says where a slow request's time went.
    print(f"{method} {path}: {timing} (total {total:.0f} ms)", flush=True)
    return float(match.group(1)), total


def login():
    return request("POST", "/auth/perf-login/", {"X-Perf-Token": TOKEN})


def deck():
    return request("GET", f"/deck/?review=1&today={TODAY}")


def p95(values):
    values = sorted(values)
    return values[min(len(values) - 1, round(0.95 * (len(values) - 1)))]


def measure(name):
    """`SAMPLES` (server, total) pairs for endpoint `name`."""
    if name == "first_request":
        # Signed in, unlike a bare /auth/me/: it looks up the session and the
        # user, like the 14.3 s /auth/me/ on 2026-12-22.
        return [login()]
    if name == "first_deck_build":
        login()
        return [deck()]
    if name == "login":
        return [login() for _ in range(SAMPLES)]
    if name == "deck_build":
        # perf-login clears the account's decks, so each /deck/ builds anew.
        out = []
        for _ in range(SAMPLES):
            login()
            out.append(deck())
        return out
    if name == "deck_load":
        login()
        deck()
        return [deck() for _ in range(SAMPLES)]
    paths = {"auth_me": "/auth/me/", "dashboard": f"/dashboard/?today={TODAY}"}
    return [request("GET", paths[name]) for _ in range(SAMPLES)]


def check(rows, failures, name, samples):
    """Record endpoint `name`'s samples in `rows`; add to `failures` if over budget."""
    budget = BUDGETS["endpoints"][name]
    server = p95([s for s, _ in samples])
    total = p95([t for _, t in samples])
    ok = server <= budget["server_ms"]
    rows.append((name, len(samples), server, total, budget["server_ms"], ok))
    if not ok:
        failures.append(
            f"{name}: server p95 {server:.0f} ms > budget {budget['server_ms']} ms ({budget['why']})"
        )


def after_deploy():
    rows, failures = [], []
    # Order matters: the first two must run before anything warms the instance.
    order = ["first_request", "first_deck_build", "login", "deck_build", "deck_load", "auth_me", "dashboard"]
    for name in order:
        samples = measure(name)
        over = p95([s for s, _ in samples]) > BUDGETS["endpoints"][name]["server_ms"]
        if over and not name.startswith("first_"):
            samples = measure(name)  # one retry: is it real or a noisy sample?
        check(rows, failures, name, samples)
    return rows, failures


def after_idle(seconds):
    """Warm up, idle `seconds`, then time the first signed-in requests (no retries)."""
    rows, failures = [], []
    login()
    deck()
    print(f"Idling {seconds}s so Neon suspends...", flush=True)
    time.sleep(seconds)
    # Keep the session from before the idle: perf-login would clear the deck.
    check(rows, failures, "after_idle_auth_me", [request("GET", "/auth/me/")])
    check(rows, failures, "after_idle_deck_load", [deck()])
    return rows, failures


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--idle":
        title = "Staging performance after an idle spell"
        rows, failures = after_idle(int(sys.argv[2]))
    else:
        title = "Staging performance"
        rows, failures = after_deploy()

    table = [
        "| Check | Samples | Server p95 | Total p95 | Budget | |",
        "|---|---|---|---|---|---|",
        *(f"| {n} | {c} | {s:.0f} ms | {t:.0f} ms | {b} ms | {'✅' if ok else '❌'} |"
          for n, c, s, t, b, ok in rows),
    ]
    print("\n".join(table))
    summary = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary:
        with open(summary, "a", encoding="utf-8") as f:
            f.write(f"## {title}\n\n" + "\n".join(table) + "\n")
    for failure in failures:
        print(f"::error::{failure}")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
