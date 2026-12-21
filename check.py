import json, os, re, sys, time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import requests
from bs4 import BeautifulSoup

URL = "https://egy.voxcinemas.com/movies/avengers-doomsday-infinity-vision"
CINEMAS = ["City Centre Alexandria", "City Centre Almaza", "Mall of Egypt"]
FORMATS = ["MAX", "IMAX", "4DX", "GOLD", "Standard"]
TIME = re.compile(r"^\d{1,2}:\d{2}\s*[ap]m$", re.I)
STATE = Path("seen.json")

def fetch(date=None):
    r = requests.get(URL, params={"d": date} if date else None,
                     headers={"User-Agent": "Mozilla/5.0"}, timeout=30)
    r.raise_for_status()
    return BeautifulSoup(r.text, "html.parser")

def parse(soup, date):
    start = next((h for h in soup.find_all("h2") if "Showtimes" in h.get_text()), None)
    found, cinema, fmt = set(), None, None
    if not start:
        return found
    for s in start.find_all_next(string=True):
        t = s.strip()
        if t == "Now Showing":
            break
        if t in CINEMAS:
            cinema, fmt = t, None
        elif t in FORMATS:
            fmt = t
        elif cinema and TIME.match(t):
            found.add(f"{date} | {cinema} | {fmt} | {t}")
    return found

def notify(title, body):
    requests.post("https://ntfy.sh/", timeout=30, json={
        "topic": os.environ["NTFY_TOPIC"], "title": title,
        "message": body[:3500], "click": URL, "priority": 4,
    }).raise_for_status()

def main():
    today = datetime.now(ZoneInfo("Africa/Cairo")).strftime("%Y%m%d")
    first = fetch()
    dates = {today}
    for a in first.find_all("a", href=True):
        m = re.search(r"[?&]d=(\d{8})", a["href"])
        if m:
            dates.add(m.group(1))
    current = parse(first, today)
    for d in sorted(dates - {today}):
        time.sleep(2)
        current |= parse(fetch(d), d)
    if not current:
        sys.exit("No showtimes found: the page may have changed or blocked the request.")

    current = {x for x in current if "| Mall of Egypt |" in x}
    seen = set(json.loads(STATE.read_text())) if STATE.exists() else set()
    new = sorted(current - seen)
    if new:
        lines = [f"{x[6:8]}/{x[4:6]}{x[8:]}" for x in new]
        notify(f"حفلات Doomsday جديدة: {len(new)}", "\n".join(lines))
    STATE.write_text(json.dumps(sorted(x for x in seen | current if x[:8] >= today)))
    print(f"{len(current)} showtimes, {len(new)} new")

if __name__ == "__main__":
    main()
