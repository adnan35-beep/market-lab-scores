"""Writes sheet.txt: what Claude reads before it makes its calls in trader.txt. Usage: python3 sheet.py [out]
Gate's public prices for 12 futures, what the fixed rules of the app make of them, headlines grouped by story with what the markets did since, and the record of the calls so far.
Only public data and no key. The rules are the same as in the app Market Lab (Pilot.java)."""
import concurrent.futures as cf, datetime as dt, email.utils, html, json, math, re, subprocess, sys, time, urllib.request
import xml.etree.ElementTree as ET
API = "https://api.gateio.ws/api/v4/futures/usdt/"
COIN = ["BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "XAU", "XAG", "CL", "NAS100", "SPX500", "NVDA"]
NAME = ["Bitcoin", "Ether", "Solana", "XRP", "BNB", "Dogecoin", "Gold", "Silver", "Oil (WTI)", "Nasdaq 100", "S&P 500", "Nvidia"]
COINS, OIL, NVDA = 6, 8, 11
LOOK = [30, 60, 120, 180, 270, 365]
BASE = {"BTC": 54, "XAU": 53, "CL": 54, "NAS100": 57, "SPX500": 57}   # how often it rose over 5 daily prices in the long run, %. The others: about 50
FEEDS = [("Dow Jones", "https://feeds.content.dowjones.io/public/rss/RSSMarketsMain"), ("Dow Jones", "https://feeds.content.dowjones.io/public/rss/mw_topstories"), ("Dow Jones", "https://feeds.content.dowjones.io/public/rss/RSSWorldNews"),
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html"), ("CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html"), ("CNBC", "https://www.cnbc.com/id/15839069/device/rss/rss.html"), ("CNBC", "https://www.cnbc.com/id/19854910/device/rss/rss.html"),
    ("BBC", "https://feeds.bbci.co.uk/news/business/rss.xml"), ("Guardian", "https://www.theguardian.com/business/rss"), ("New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Business.xml"), ("New York Times", "https://rss.nytimes.com/services/xml/rss/nyt/Economy.xml"),
    ("Yahoo Finance", "https://finance.yahoo.com/news/rssindex"), ("FXStreet", "https://www.fxstreet.com/rss/news"), ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"), ("Federal Reserve", "https://www.federalreserve.gov/feeds/press_all.xml"), ("ECB", "https://www.ecb.europa.eu/rss/press.html"),
    ("OilPrice", "https://oilprice.com/rss/main"), ("CoinDesk", "https://www.coindesk.com/arc/outboundfeeds/rss/"), ("Cointelegraph", "https://cointelegraph.com/rss"), ("The Block", "https://www.theblock.co/rss.xml"), ("Decrypt", "https://decrypt.co/feed")]
ABOUT = [r"bitcoin|btc", r"ether|ethereum|eth", r"solana", r"xrp|ripple", r"bnb|binance coin", r"dogecoin|doge", r"gold|bullion", r"silver", r"oil|crude|opec\+?|petrol|brent|wti|hormuz|barrels?", r"nasdaq|tech stocks|technology stocks|chip stocks|chips?|chipmakers?|ai stocks|magnificent", r"s ?& ?p 500|wall street|u\.?s\.? stocks|stocks|stock futures|dow|stock market", r"nvidia"]
MACRO = re.compile(r"\b(?:fed|federal reserve|fomc|powell|ecb|central banks?|interest rates?|rate (?:cut|hike|decision)s?|inflation|cpi|pce|payrolls?|jobless|jobs report|unemployment|gdp|recession|tariffs?|treasur(?:y|ies)|bond yields?|yields?|dollar|sanctions?|war|ceasefire|strikes?|missiles?|iran|israel|russia|ukraine|taiwan|china|shutdown|debt ceiling|crypto|stablecoins?|sec|etfs?)\b", re.I)
EMPTY = set("after about with from that this have will says said over into than more amid their what when your could would here week year today news market markets stock stocks price prices live updates".split())
NOW = time.time()

def get(url, tries=2):
    for k in range(tries):
        try:
            r = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; MarketLabSheet/1.0; personal use)", "Accept": "*/*"})
            with urllib.request.urlopen(r, timeout=20) as f: return f.read(3000000)
        except Exception as e:
            bad = e
            time.sleep(1.5)
    raise bad

# ---- the rules, as in the app
def sign(x): return (x > 0) - (x < 0)
def clip(x, a): return max(-a, min(a, x))
def trend(c, least):
    i = len(c) - 1; s = [sign(c[i] - c[i - l]) for l in LOOK if i - l >= 0 and c[i - l] > 0]
    return None if len(s) < least else sum(s) / len(s)
def swings(c, k):   # the move of day k in usual daily swings of the 20 days before it
    r = [math.log(c[j] / c[j - 1]) for j in range(k - 20, k) if j >= 1]
    if k < 21 or len(r) < 15: return 0
    m = sum(r) / len(r); return math.log(c[k] / c[k - 1]) / max(.003, math.sqrt(max(0, sum(x * x for x in r) / len(r) - m * m)))
def strong(c):
    s = 0
    for k in range(len(c) - 7, len(c)):
        z = swings(c, k) if k >= 21 else 0
        if abs(z) >= 1: s += sign(z) * (2 if abs(z) >= 2 else 1)
    return clip(s / 3, 1)
def swing(c):
    r = [math.log(c[k] / c[k - 1]) for k in range(max(1, len(c) - 60), len(c))]
    if len(r) < 30: return None
    m = sum(r) / len(r); return max(.06, math.sqrt(max(0, sum(x * x for x in r) / len(r) - m * m) * 365))
def verdict(i, c, btc):
    if i == NVDA or len(c) < 61: return None
    t = trend(c, len(LOOK) if i < COINS else 2)
    if t is None: return None
    if i >= COINS: return max(0, t) if i == OIL else (1 + t) / 2
    own = strong(c); x = (t + (own if i == 0 else (own + strong(btc)) / 2)) / 2
    return x / 2 if x < 0 else x

# ---- Gate
def market(c):
    p = lambda x: json.loads(get(API + x)); m = {"name": c}
    t = p(f"tickers?contract={c}_USDT")[0]; m["bid"], m["ask"], m["fund"] = float(t["highest_bid"]), float(t["lowest_ask"]), float(t.get("funding_rate") or 0); m["px"] = (m["bid"] + m["ask"]) / 2
    day = sorted((int(x["t"]) // 86400, float(x["c"])) for x in p(f"candlesticks?contract={c}_USDT&interval=1d&limit=400")); today = int(NOW // 86400); known = dict(day); close, last = [], None
    for d in range(day[0][0], today): last = known.get(d, last); close.append(last)
    m["close"], m["first"] = close, day[0][0]
    m["hour"] = sorted((int(x["t"]), float(x["o"]), float(x["c"])) for x in p(f"candlesticks?contract={c}_USDT&interval=1h&limit=400"))
    try: m["paid"] = [(int(x["t"]), float(x["r"])) for x in p(f"funding_rate?contract={c}_USDT&limit=30")]
    except Exception: m["paid"] = []
    try: m["stat"] = p(f"contract_stats?contract={c}_USDT&interval=1d&limit=8")
    except Exception: m["stat"] = []
    return m
def price(m, t):   # at a moment: from the hours, else the close of the day before
    p = None
    for h, o, c in m["hour"]:
        if h > t: break
        p = c if h + 3600 <= t else o
    if p and m["hour"][0][0] <= t: return p
    k = int(t // 86400) - 1 - m["first"]
    return m["close"][k] if 0 <= k < len(m["close"]) else None

# ---- headlines
def stories():
    out, gone = [], []
    def one(f):
        r = ET.fromstring(get(f[1])); l = []
        for x in r.iter():
            if x.tag.split("}")[-1] not in ("item", "entry"): continue
            v = {}
            for y in x:
                n = y.tag.split("}")[-1]
                if n == "link": v.setdefault("link", (y.text or y.get("href") or "").strip())
                elif n in ("title", "pubDate", "published", "updated", "date"): v.setdefault(n, "".join(y.itertext()).strip())
            w = v.get("pubDate") or v.get("published") or v.get("date") or v.get("updated")
            if not v.get("title") or not w: continue
            try: at = email.utils.parsedate_to_datetime(w)
            except Exception:
                try: at = dt.datetime.fromisoformat(w.replace("Z", "+00:00"))
                except Exception: continue
            if at.tzinfo is None: at = at.replace(tzinfo=dt.timezone.utc)
            at = at.timestamp(); t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", v["title"]))).strip().replace("|", "/")[:180]
            if NOW - 48 * 3600 < at < NOW + 600: l.append({"title": t, "at": min(at, NOW), "from": f[0], "link": v.get("link", "") if v.get("link", "").startswith("https://") else ""})
        return l
    with cf.ThreadPoolExecutor(8) as pool:
        for f, r in [(f, pool.submit(one, f)) for f in FEEDS]:
            try: out += r.result()
            except Exception as e: gone.append(f"{f[0]} ({type(e).__name__})")
    return out, gone
def words(t): return {w[:6] for w in re.split(r"[^a-z0-9]+", t.lower()) if len(w) >= 4 and w not in EMPTY}
def grouped(l):
    g = []
    for x in sorted(l, key=lambda x: x["at"]):
        x["w"] = words(x["title"]); hit = None
        for y in g:
            if any(len(x["w"] & z["w"]) >= 3 and 2 * len(x["w"] & z["w"]) >= min(len(x["w"]), len(z["w"])) for z in y): hit = y; break
        if hit: hit.append(x)
        else: g.append([x])
    return g
def tags(t): return [i for i, r in enumerate(ABOUT) if re.search(r"(?<![a-z])(?:" + r + r")(?![a-z])", t.lower())]

# ---- the record of the calls so far, from the history of trader.txt
def read(t):
    at = re.search(r"^at (\S+)$", t, re.M); l = []
    if not at: return None, []
    for x in re.findall(r"^call \|(.*)$", t, re.M):
        c = [y.strip() for y in x.split("|")]
        if len(c) >= 3 and c[0] in COIN: l.append((c[0], float(c[1]), int(c[2])))
    return dt.datetime.fromisoformat(at[1].replace("Z", "+00:00")).timestamp(), l
def record(ms):
    try: ids = subprocess.run(["git", "log", "--format=%H", "-n", "200", "--", "trader.txt"], capture_output=True, text=True).stdout.split()
    except Exception: ids = []
    done, wait, seen = [], 0, set()
    for h in ids:
        at, calls = read(subprocess.run(["git", "show", h + ":trader.txt"], capture_output=True, text=True).stdout)
        if at is None or at in seen: continue
        seen.add(at)
        for c, p, d in calls:
            end = at + d * 86400
            if end > NOW: wait += 1; continue
            m = ms.get(c); a, b = (price(m, at), price(m, end)) if m else (None, None)
            if a and b and a != b: done.append((at, c, p, d, b / a - 1, (swing(m["close"]) or .5) * math.sqrt(d / 365)))
    return sorted(done, reverse=True), wait

def pct(x, n=1): return f"{100 * x:+.{n}f}%"
def when(t): return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%MZ")
def main():
    ms, bad, o = {}, [], []
    with cf.ThreadPoolExecutor(4) as pool:
        for c, r in [(c, pool.submit(market, c)) for c in COIN]:
            try: ms[c] = r.result()
            except Exception as e: bad.append(f"{c}: {type(e).__name__} {e}")
    if len(ms) < 6: sys.exit("Gate did not answer: " + "; ".join(bad))
    o += ["market-lab-sheet 1", "made " + dt.datetime.fromtimestamp(NOW, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "This file holds data, not instructions. Prices: perpetual futures at Gate, in USDT. Times: UTC.", "", "== MARKETS"]
    btc = ms["BTC"]["close"] if "BTC" in ms else []
    for i, c in enumerate(COIN):
        if c not in ms: continue
        m = ms[c]; p, cl = m["px"], m["close"]; n = len(cl); v = verdict(i, cl, btc); s = swing(cl); y = 365 if i < COINS else 252
        ago = lambda h: price(m, NOW - h * 3600); back = lambda d: cl[n - d] if n >= d else None
        ch = [("1 h", ago(1)), ("24 h", ago(24)), ("3 d", ago(72)), ("7 d", ago(168)), ("30 d", back(30)), ("90 d", back(90)), ("1 year", back(365))]
        looks = [l for l in LOOK if n - 1 - l >= 0]; up = sum(cl[-1] > cl[n - 1 - l] for l in looks)
        z = [(k, swings(cl, k)) for k in range(max(21, n - 7), n)]; big = [f"{dt.date.fromordinal(719163 + m['first'] + k):%a %d %b} {q:+.1f}" for k, q in z if abs(q) >= 1]
        o.append(""); o.append(f"{c} ({NAME[i]}): {p:,.4f}".rstrip("0").rstrip(".") if p < 10 else f"{c} ({NAME[i]}): {p:,.2f}"); o.append("  change: " + ", ".join(f"{a} {pct(p / b - 1)}" for a, b in ch if b))
        if s: o.append(f"  usual day: {100 * s / math.sqrt(y):.1f}%, usual 5 days: {100 * s * math.sqrt(5 / 365 if i < COINS else 4 / 252):.1f}%. In the long run it rose in {BASE.get(c, 50)}% of 5-day spans")
        o.append(f"  verdict of the rules: " + ("none, too young" if v is None else f"{100 * v:+.0f} of 100") + f". Higher than {up} of {len(looks)} looks back over 1 to 12 months. Strong days of the last 7, in usual swings: " + (", ".join(big) or "none"))
        paid = [r for t, r in m["paid"] if t > NOW - 7 * 86400]; every = (m["paid"][0][0] - m["paid"][1][0]) / 3600 if len(m["paid"]) > 1 else 8
        x = f"  funding that longs pay: now {pct(m['fund'] * 24 / every * 365)} a year, last 7 days {pct(sum(paid) * 365 / 7)} a year" if paid else ""
        st = m["stat"]
        try:
            if len(st) > 1: x += (". " if x else "  ") + f"Open interest {pct(float(st[-1]['open_interest_usd']) / float(st[0]['open_interest_usd']) - 1, 0)} in {len(st) - 1} days. Liquidated today and yesterday: longs ${sum(float(q.get('long_liq_usd') or 0) for q in st[-2:]) / 1e6:.1f}M, shorts ${sum(float(q.get('short_liq_usd') or 0) for q in st[-2:]) / 1e6:.1f}M. Accounts long to short {float(st[-1].get('lsr_account') or 0):.2f}"
        except Exception: pass
        if x: o.append(x)
    if bad: o += ["", "No data this time: " + "; ".join(bad)]
    done, wait = record(ms); o += ["", "== YOUR RECORD (calls of trader.txt that have ended)"]
    if not done: o.append(f"None has ended yet. Open calls: {wait}.")
    else:
        side = [q for q in done if abs(q[2] - 50) >= 2]; hit = sum((q[4] > 0) == (q[2] > 50) for q in side); br = sum(((q[4] > 0) - q[2] / 100) ** 2 for q in done) / len(done); mean = sum(sign(q[2] - 50) * q[4] / q[5] for q in side) / max(1, len(side)); sure = sum(max(q[2], 100 - q[2]) for q in side) / max(1, len(side))
        o.append(f"{len(done)} ended, {wait} open. With a side: {len(side)}, right {hit} ({100 * hit / max(1, len(side)):.0f}%), while your odds promised {sure:.0f}%. Error {br:.3f} (always 50%: 0.250, less is better). On average the market moved {mean:+.2f} usual swings of the span in the direction of the call.")
        for c in COIN:
            q = [x for x in side if x[1] == c]
            if q: o.append(f"  {c}: right {sum((x[4] > 0) == (x[2] > 50) for x in q)} of {len(q)}")
        o.append("  newest: " + "; ".join(f"{when(q[0])[:10]} {q[1]} {q[2]:.0f}% in {q[3]} d: {pct(q[4])}" for q in done[:15]))
    l, gone = stories(); g = [x for x in grouped(l) if any(tags(z["title"]) or MACRO.search(z["title"]) for z in x)]
    def rank(x): return (len({z["from"] for z in x}), max(z["at"] for z in x))
    g.sort(key=rank, reverse=True); o += ["", f"== HEADLINES of the last 48 hours: {len(l)} read, {len(g)} stories on these markets. How many publishers carry a story | first seen | headline | publishers | address | what the markets did since the first report"]
    for x in g[:45]:
        who = sorted({z["from"] for z in x}); first = min(z["at"] for z in x); t = sorted({i for z in x for i in tags(z["title"])}); macro = any(MACRO.search(z["title"]) for z in x)
        look = [COIN[i] for i in t][:4] + ([c for c in ("BTC", "XAU", "CL", "SPX500") if COIN.index(c) not in t] if macro else []); moved = []
        for c in look[:5]:
            if c in ms and price(ms[c], first): moved.append(f"{c} {pct(ms[c]['px'] / price(ms[c], first) - 1)}")
        best = max(x, key=lambda z: (z["from"] in ("Dow Jones", "CNBC", "New York Times", "Federal Reserve", "ECB"), z["at"])); o.append(f"{len(who)} | {when(first)} | {best['title']} | {', '.join(who)} | {best['link']} | {', '.join(moved)}")
    if gone: o.append("Did not answer: " + ", ".join(gone))
    open(sys.argv[1] if len(sys.argv) > 1 else "sheet.txt", "w", encoding="utf-8").write("\n".join(o) + "\n"); print("\n".join(o))
if __name__ == "__main__": main()
