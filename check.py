"""Checks review.txt before it is published. Usage: python3 check.py [the review before it]"""
import datetime, re, sys
KEYS = ["inflation", "lira", "trust", "politics", "economy", "eu", "law", "security"]
FACTS = {"rate": 10, "inflation": 8}   # the official figures, and how far each may move between 2 reviews
def read(path):
    t = open(path, encoding="utf-8").read(); lines = t.split("\n"); bad = []; s = {}
    if len(t) > 20000: bad.append("the file is too long")
    if lines[0].strip() != "market-lab-review 1": bad.append("line 1 must be: market-lab-review 1")
    at = next((l[3:].strip() for l in lines if l.startswith("at ")), ""); when = None
    try: when = datetime.datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc)
    except ValueError: bad.append("no valid line: at 2026-12-15T18:45:00Z")
    summary = next((l[8:] for l in lines if l.startswith("summary ")), "")
    if not 20 <= len(summary) <= 400: bad.append(f"the summary has {len(summary)} characters, 20 to 400 are allowed")
    for l in lines:
        c = [x.strip() for x in l.split("|")]
        if c[0] == "fact":
            if len(c) != 3 or c[1] not in FACTS or not re.fullmatch(r"\d{1,3}(\.\d{1,2})?", c[2]) or not 1 <= float(c[2]) <= 150: bad.append("a fact line must look like: fact | rate | 36"); continue
            s["fact " + c[1]] = float(c[2]); continue
        if c[0] not in KEYS: continue
        if len(c) != 5: bad.append(f"{c[0]}: 5 parts are needed, with no | inside the text"); continue
        if not all(re.fullmatch(r"[+-]?\d{1,3}", x) and abs(int(x)) <= 100 for x in c[1:3]): bad.append(f"{c[0]}: scores must be whole numbers from -100 to 100"); continue
        if not 10 <= len(c[3]) <= 300: bad.append(f"{c[0]}: the reason has {len(c[3])} characters, 10 to 300 are allowed")
        if c[4] and not re.fullmatch(r"https://\S{5,390}", c[4]): bad.append(f"{c[0]}: the source must be empty or 1 https address")
        s[c[0]] = (int(c[1]), int(c[2]), c[4])
    bad += [f"{k} is missing" for k in KEYS if k not in s and not any(b.startswith(k) for b in bad)]
    return when, s, bad
when, s, bad = read("review.txt")
if when and when > datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=30): bad.append("the time lies in the future")
if len(sys.argv) > 1:
    w0, old, _ = read(sys.argv[1])
    if when and w0 and when <= w0: bad.append("the time must be later than in the review before")
    for f, most in FACTS.items():
        if "fact " + f in s and "fact " + f in old and abs(s["fact " + f] - old["fact " + f]) > most: bad.append(f"{f}: {old['fact ' + f]} to {s['fact ' + f]} is more than {most} points")
    for k in KEYS:
        if k in s and k in old:
            for i, name in enumerate(["stocks", "lira"]):
                if abs(s[k][i] - old[k][i]) > 15: bad.append(f"{k}, {name}: {old[k][i]} to {s[k][i]} is more than 15 points")
            if s[k][:2] != old[k][:2] and not s[k][2]: bad.append(f"{k} moved, so it needs a source")
print("\n".join(bad) if bad else "OK"); sys.exit(1 if bad else 0)
