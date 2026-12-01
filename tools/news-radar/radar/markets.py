"""Live market strip: stock indexes, gold and oil (global and Vietnam).

Sources (all free, no key; access tested 2026-10-21, terms of use UNVERIFIED for anything beyond personal use):
- Yahoo Finance chart API: Dow Jones, S&P 500, Nikkei 225, KOSPI, STI, gold and oil futures. Unofficial, so trust tier C.
- SSI iBoard (a Vietnamese broker's public price board): VN-Index, with VNDirect as a fallback. Tier B.
- PNJ (gold retailer) price API: SJC gold bars and PNJ gold rings in Vietnam. Tier B (the seller's own price).
Quotes can be delayed by the exchange or the source (often about 15 minutes); the page shows each quote's own time.
"""
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

from .net import FetchError, fetch

YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=1d&interval=5m"
YAHOO_PAGE = "https://finance.yahoo.com/quote/{sym}"
SSI = "https://iboard-query.ssi.com.vn/exchange-index/{sym}?hasHistory=true"
VND = "https://api-finfo.vndirect.com.vn/v4/vnmarket_prices?sort=date&q=code:{sym}&size=1"
PNJ = "https://edge-api.pnj.io/ecom-frontend/v1/get-gold-price?zone=00"


def _iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat(timespec="seconds") if ts else None


def _quote(spec, value, prev, at, spark=None, **extra):
    chg = None if value is None or prev in (None, 0) else value - prev
    return {"id": spec["id"], "name": spec["name"], "short": spec.get("short", spec["name"]), "group": spec["group"],
            "unit": spec.get("unit", ""), "decimals": spec.get("decimals", 2), "value": value, "prev": prev,
            "change": chg, "pct": (chg / prev * 100) if chg is not None else None, "at": at,
            "spark": [round(v, 4) for v in (spark or []) if v is not None][-80:], "status": "ok", "error": "", **extra}


def yahoo(spec):
    d = json.loads(fetch(YAHOO.format(sym=spec["symbol"].replace("^", "%5E").replace("=", "%3D")), timeout=15))
    r = (d.get("chart") or {}).get("result")
    if not r:
        raise FetchError(str((d.get("chart") or {}).get("error"))[:120])
    m, q = r[0]["meta"], (r[0].get("indicators", {}).get("quote") or [{}])[0]
    return _quote(spec, m.get("regularMarketPrice"), m.get("chartPreviousClose") or m.get("previousClose"),
                  _iso(m.get("regularMarketTime")), q.get("close"), source="Yahoo Finance (unofficial)", tier="C",
                  link=YAHOO_PAGE.format(sym=spec["symbol"]), tz=m.get("exchangeTimezoneName", ""))


def ssi(spec):
    try:
        d = json.loads(fetch(SSI.format(sym=spec["symbol"]), timeout=15))["data"]
        hist = [h.get("indexValue") for h in (d.get("history") or [])]
        return _quote(spec, d.get("indexValue"), d.get("prevIndexValue"), _iso((d.get("time") or 0) / 1000), hist,
                      source="SSI iBoard", tier="B", link="https://iboard.ssi.com.vn/", tz="Asia/Ho_Chi_Minh")
    except (FetchError, KeyError, ValueError, TypeError):
        row = json.loads(fetch(VND.format(sym=spec["symbol"]), timeout=15))["data"][0]
        at = datetime.fromisoformat(f'{row["date"]}T{row["time"]}+07:00').astimezone(timezone.utc).isoformat(timespec="seconds")
        return _quote(spec, row["close"], row["close"] - row["change"], at, source="VNDirect (fallback)", tier="B",
                      link="https://dstock.vndirect.com.vn/", tz="Asia/Ho_Chi_Minh")


def pnj(spec):
    """PNJ lists buy and sell prices in thousand VND per chỉ (unit inferred from the numbers; 1 lượng = 10 chỉ).
    The tile shows the sell price in million VND per lượng; there is no previous close, so no change is shown."""
    rows = {r["masp"]: r for r in json.loads(fetch(PNJ, timeout=15))["data"]}
    r = rows[spec["symbol"]]
    sell, buy = r["giaban"] / 100, r["giamua"] / 100  # thousand VND per chỉ -> million VND per lượng
    return _quote(spec, sell, None, datetime.now(timezone.utc).isoformat(timespec="seconds"), None,
                  buy=buy, source="PNJ (retailer price)", tier="B", link="https://www.pnj.com.vn/site/gia-vang",
                  tz="Asia/Ho_Chi_Minh", note=f"buy {buy:,.2f} · sell {sell:,.2f} million VND per lượng (unit inferred)")


PROVIDERS = {"yahoo": yahoo, "ssi": ssi, "pnj": pnj}


def one(spec):
    try:
        return PROVIDERS[spec["provider"]](spec)
    except Exception as e:  # one broken source must never break the strip
        q = _quote(spec, None, None, None)
        q.update(status="failed", error=f"{type(e).__name__}: {e}"[:160], source=spec["provider"], tier="", link="")
        return q


def fetch_quotes(specs):
    with ThreadPoolExecutor(max_workers=6) as pool:
        quotes = list(pool.map(one, specs))
    return {"fetched": datetime.now(timezone.utc).isoformat(timespec="seconds"), "quotes": quotes}


class Cache:
    """The live page asks every minute; sources are asked at most once per `ttl` seconds."""

    def __init__(self, specs, ttl=30):
        self.specs, self.ttl, self.at, self.data, self.lock = specs, ttl, 0.0, None, threading.Lock()

    def get(self):
        with self.lock:
            if self.data is None or time.time() - self.at > self.ttl:
                self.data, self.at = fetch_quotes(self.specs), time.time()
            return self.data
