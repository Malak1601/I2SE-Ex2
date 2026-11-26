"""Load test: a whole class checking in at the same moment.

    .venv/bin/python scripts/load_test_checkin.py --base http://localhost:5000 --pin YOUR_PIN

Part 1 (rotating QR): N simulated phones, released at the same instant, each scans the QR,
gets the name list, and checks in a different student, while the lecturer's page keeps
asking for the live counter. Reports successes, errors and response times.

Part 2 (one-time QR): N phones scan the SAME one-time code at the same instant.
Exactly one must get in.

Each simulated phone has its own cookies, like a real phone. Use a test database: the script
creates two lectures and checks students in.
"""
import argparse
import http.cookiejar
import json
import re
import statistics
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


class Browser:
    """A tiny browser: its own cookies, no automatic redirects."""

    class _NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *args, **kwargs):
            return None

    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()), self._NoRedirect)

    def request(self, path: str, data: dict | None = None) -> tuple[int, str, dict]:
        body = urllib.parse.urlencode(data).encode() if data is not None else None
        url = path if path.startswith("http") else self.base + path
        try:
            with self.opener.open(urllib.request.Request(url, data=body), timeout=60) as r:
                return r.status, r.read().decode("utf-8", "replace"), dict(r.headers)
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace"), dict(e.headers)


def start_lecture(lecturer: Browser, mode: str) -> int:
    status, _, headers = lecturer.request("/lecturer/sessions", {"title": f"Load test ({mode})", "mode": mode})
    assert status == 302, f"could not start a lecture (HTTP {status}): wrong PIN?"
    return int(re.search(r"/sessions/(\d+)", headers["Location"]).group(1))


def checkin_url(lecturer: Browser, session_id: int) -> str:
    return json.loads(lecturer.request(f"/lecturer/sessions/{session_id}/status")[1])["checkin_url"]


def percentile(values: list[float], p: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def part1_whole_class(base: str, lecturer: Browser, phones: int) -> dict:
    sid = start_lecture(lecturer, "projector")
    url = checkin_url(lecturer, sid)
    barrier = threading.Barrier(phones)
    results = [None] * phones
    stop = threading.Event()
    poll_times = []

    def lecturer_page():                         # the projector page polls every second
        while not stop.is_set():
            t = time.perf_counter()
            lecturer.request(f"/lecturer/sessions/{sid}/status")
            poll_times.append(time.perf_counter() - t)
            time.sleep(1)

    def phone(i: int):
        browser = Browser(base)
        barrier.wait()                           # everyone scans at the same instant
        t0 = time.perf_counter()
        status, page, _ = browser.request(url)
        t1 = time.perf_counter()
        ids = re.findall(r'<option value="(\d+)"', page)
        if status != 200 or len(ids) <= i:
            results[i] = ("scan failed", status, t1 - t0, 0.0)
            return
        status, page, _ = browser.request(f"/checkin/{sid}", {"student_id": ids[i]})
        t2 = time.perf_counter()
        ok = status == 200 and "checked in" in page
        results[i] = ("ok" if ok else f"check-in HTTP {status}", status, t1 - t0, t2 - t1)

    poller = threading.Thread(target=lecturer_page)
    poller.start()
    threads = [threading.Thread(target=phone, args=(i,)) for i in range(phones)]
    start = time.perf_counter()
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    total = time.perf_counter() - start
    time.sleep(1.2)
    stop.set()
    poller.join()

    counter = json.loads(lecturer.request(f"/lecturer/sessions/{sid}/status")[1])["present"]
    outcomes = {}
    for r in results:
        outcomes[r[0]] = outcomes.get(r[0], 0) + 1
    scan, submit = [r[2] for r in results], [r[3] for r in results if r[0] == "ok"]
    return {"phones": phones, "outcomes": outcomes, "lecturer_counter": counter,
            "all_done_seconds": round(total, 2),
            "scan_ms": {"median": round(1000 * statistics.median(scan)), "p95": round(1000 * percentile(scan, 95)),
                        "max": round(1000 * max(scan))},
            "check_in_ms": {"median": round(1000 * statistics.median(submit)) if submit else None,
                            "p95": round(1000 * percentile(submit, 95)) if submit else None,
                            "max": round(1000 * max(submit)) if submit else None},
            "lecturer_page_ms_max": round(1000 * max(poll_times)) if poll_times else None}


def part2_same_one_time_code(base: str, lecturer: Browser, phones: int) -> dict:
    sid = start_lecture(lecturer, "door")
    url = checkin_url(lecturer, sid)
    barrier = threading.Barrier(phones)
    codes = [None] * phones

    def phone(i: int):
        browser = Browser(base)
        barrier.wait()
        codes[i] = browser.request(url)[0]

    threads = [threading.Thread(target=phone, args=(i,)) for i in range(phones)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return {"phones": phones, "got_in": codes.count(200), "refused": codes.count(403),
            "other": len(codes) - codes.count(200) - codes.count(403)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:5000")
    parser.add_argument("--pin", required=True)
    parser.add_argument("--phones", type=int, default=100)
    args = parser.parse_args()

    lecturer = Browser(args.base)
    status, _, _ = lecturer.request("/lecturer/login", {"pin": args.pin})
    assert status == 302, "login failed: check --pin"
    print("Part 1: whole class, rotating QR")
    print(json.dumps(part1_whole_class(args.base, lecturer, args.phones), indent=1))
    print("Part 2: everyone scans the same one-time QR code")
    print(json.dumps(part2_same_one_time_code(args.base, lecturer, args.phones), indent=1))


if __name__ == "__main__":
    main()
