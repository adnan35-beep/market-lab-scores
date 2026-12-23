"""Checks trader.txt before it is published. Usage: python3 check_trader.py [the file before it]"""
import datetime as dt, re, sys
COIN = ["BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "XAU", "XAG", "CL", "NAS100", "SPX500", "NVDA"]
def read(path):
    t = open(path, encoding="utf-8").read(); l = t.rstrip("\n").split("\n"); bad = []; c = {}; when = None
    if l[0].strip() != "market-lab-trader 1": bad.append("line 1 must be: market-lab-trader 1")
    at = next((x[3:].strip() for x in l if x.startswith("at ")), "")
    try: when = dt.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
    except ValueError: bad.append("no valid line: at 2026-12-23T18:30:00Z")
    s = next((x[8:].strip() for x in l if x.startswith("summary ")), "")
    if not 20 <= len(s) <= 400: bad.append(f"the summary has {len(s)} characters, 20 to 400 are allowed")
    for x in l:
        if not x.startswith("call "): continue
        p = [y.strip() for y in x.split("|")]
        if len(p) != 6: bad.append("a call has 6 parts, call | BTC | 56 | 5 | reason | source, with no | inside the text: " + x[:60]); continue
        k = p[1]
        if k not in COIN or k in c: bad.append(f"{k}: not one of the 12 markets, or there twice"); continue
        if not re.fullmatch(r"\d\d", p[2]) or not 30 <= int(p[2]) <= 70: bad.append(f"{k}: the odds that it stands higher must be a whole number from 30 to 70"); continue
        if not re.fullmatch(r"\d{1,2}", p[3]) or not 1 <= int(p[3]) <= 14: bad.append(f"{k}: the days must be 1 to 14"); continue
        if not 10 <= len(p[4]) <= 300: bad.append(f"{k}: the reason has {len(p[4])} characters, 10 to 300 are allowed")
        if p[5] and not re.fullmatch(r"https://\S{5,390}", p[5]): bad.append(f"{k}: the source must be empty or 1 https address")
        if abs(int(p[2]) - 50) > 5 and not p[5]: bad.append(f"{k}: odds beyond 45 to 55 need a source")
        c[k] = (int(p[2]), int(p[3]))
    bad += [f"{k} is missing" for k in COIN if k not in c and not any(b.startswith(k + ":") for b in bad)]
    return when, bad
when, bad = read("trader.txt"); now = dt.datetime.now(dt.timezone.utc)
if when and not now - dt.timedelta(hours=2) < when < now + dt.timedelta(minutes=5): bad.append("the time must be the present one")
if len(sys.argv) > 1:
    old, _ = read(sys.argv[1])
    if when and old and when <= old: bad.append("the time must be later than in the file before")
print("\n".join(bad) if bad else "OK"); sys.exit(1 if bad else 0)
