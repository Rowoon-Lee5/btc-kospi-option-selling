"""2차 분석용 이더리움 자료 수집(데리빗 공개 API): 만기 지난 옵션 목록, 무기한 선물, 자금조달, 정산 가격, 주간 옵션 시간별 시세, 금·토 매도 시간대 체결.
이어받기 가능. 요청 제한(403/429)이면 STOP 파일을 남기고 멈춘다. 손익은 계산하지 않는다."""
import datetime as dt, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import pandas as pd
P = Path(__file__).resolve().parents[1]; M = P / "data/raw/eth_market"; C = P / "data/raw/eth_option_candles_weekly"; T = P / "data/raw/eth_trades_entry"; STOP = P / "logs/STOP_eth.txt"
for d in (M, C, T): d.mkdir(parents=True, exist_ok=True)
W, HI = "https://www.deribit.com/api/v2/public/", "https://history.deribit.com/api/v2/public/"; H = 3_600_000; HR = pd.Timedelta(hours=1); ms = lambda t: int(pd.Timestamp(t).timestamp() * 1000); utc = lambda s: pd.to_datetime(s, unit="ms", utc=True); END = ms("2026-12-30T00:00Z")
def stop(m): STOP.write_text(f"{dt.datetime.now()} {m}", encoding="utf-8"); print("STOP", m, flush=True); sys.exit(2)
def get(m, base=W, **k):
    for w in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(base + m + "?" + urllib.parse.urlencode(k), timeout=60) as r: j = json.load(r)
            time.sleep(.35); return j["result"]
        except urllib.error.HTTPError as e:
            b = e.read()[:200]; print("HTTP", e.code, b, flush=True)
            if e.code in (403, 429) or b"too_many" in b or w is None: stop(f"HTTP {e.code} {b}")
        except Exception as e:
            print("retry", repr(e), flush=True)
            if w is None: stop(repr(e))
        time.sleep(w)
if STOP.exists(): print("STOP 파일이 있음"); sys.exit(2)
def need(n): return not (M / f"{n}.parquet").exists()
def save(n, d, key): d = d.drop_duplicates(key).sort_values(key); d.to_parquet(M / f"{n}.parquet", index=False); print(n, len(d), d[key].iloc[0], d[key].iloc[-1], flush=True)
if need("instruments_expired"):
    best = None
    for base in (HI, W):
        r = get("get_instruments", base, currency="ETH", kind="option", expired="true", include_old="true"); d = pd.DataFrame(r); print(base, len(d), utc(d.expiration_timestamp.min()), utc(d.expiration_timestamp.max()), flush=True)
        if best is None or d.expiration_timestamp.min() < best.expiration_timestamp.min() or len(d) > len(best): best = d
    keep = ["instrument_name", "strike", "option_type", "expiration_timestamp", "creation_timestamp"]; save("instruments_expired", best[keep], "instrument_name")
if need("perp_1h"):
    R = []; s = ms("2019-03-01T00:00Z")
    while s < END:
        r = get("get_tradingview_chart_data", instrument_name="ETH-PERPETUAL", start_timestamp=s, end_timestamp=min(s + 2160 * H, END), resolution=60); s += 2160 * H
        if r.get("ticks"): R.append(pd.DataFrame({k: r[k] for k in ("ticks", "open", "high", "low", "close", "volume")}))
    save("perp_1h", pd.concat(R).rename(columns={"ticks": "timestamp"}), "timestamp")
if need("funding_1h"):
    R = []; s = ms("2019-06-01T00:00Z")
    while s < END: R += get("get_funding_rate_history", instrument_name="ETH-PERPETUAL", start_timestamp=s, end_timestamp=min(s + 600 * H, END)); s += 600 * H
    save("funding_1h", pd.DataFrame(R), "timestamp")
if need("delivery"):
    R = []
    while True:
        r = get("get_delivery_prices", index_name="eth_usd", offset=len(R), count=500); R += r["data"]
        if not r["data"] or len(R) >= r["records_total"]: break
    save("delivery", pd.DataFrame(R), "date")
d = pd.read_parquet(M / "instruments_expired.parquet"); d["exp"], d["cre"] = utc(d.expiration_timestamp), utc(d.creation_timestamp); q = pd.read_parquet(M / "perp_1h.parquet"); q.index = utc(q.timestamp)
for m in pd.date_range("2020-03-06", "2026-12-25", freq="W-FRI"):
    e = m.tz_localize("UTC") + 8 * HR; f = C / f"{m:%Y%m%d}.parquet"
    if f.exists(): continue
    nm = set()
    for n in (7, 6):
        t = e - n * 24 * HR; x = d[(d.exp == e) & (d.cre <= t)]; c = x.groupby("strike").option_type.nunique(); ks = sorted(c[c == 2].index, key=lambda k: abs(k - q.open[t]))[:3]; nm |= set(x[x.strike.isin(ks)].instrument_name)
    a = []
    for i in sorted(nm):
        r = get("get_tradingview_chart_data", instrument_name=i, start_timestamp=ms(e - 9 * 24 * HR), end_timestamp=ms(e), resolution=60)
        if r.get("ticks"): z = pd.DataFrame({k: r[k] for k in ("ticks", "open", "high", "low", "close", "volume")}); g = d[d.instrument_name == i].iloc[0]; z["name"], z["K"], z["cp"] = i, g.strike, g.option_type; a.append(z)
    if a: pd.concat(a).to_parquet(f, index=False)
    print(f"{m:%Y%m%d}", "옵션", len(a), "/", len(nm), flush=True)
for day in pd.date_range("2024-11-22", "2026-12-26", freq="D"):
    if day.dayofweek not in (4, 5): continue
    f = T / f"{day:%Y%m%d}.parquet"
    if f.exists(): continue
    s, e = ms(day.tz_localize("UTC") + 7 * HR), ms(day.tz_localize("UTC") + 9 * HR) - 1; got = {}
    while True:
        r = get("get_last_trades_by_currency_and_time", HI, currency="ETH", kind="option", start_timestamp=s, end_timestamp=e, count=1000, sorting="asc")
        for x in r["trades"]: got[x["trade_id"]] = x
        if not r["has_more"] or not r["trades"] or r["trades"][-1]["timestamp"] <= s: break
        s = r["trades"][-1]["timestamp"]
    if got: pd.DataFrame(list(got.values())).to_parquet(f, index=False)
    print("체결", f"{day:%Y%m%d}", len(got), flush=True)
print("DONE", flush=True)
