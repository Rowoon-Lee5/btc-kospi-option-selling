"""데리빗 비트코인 옵션 체결 전체 수집 (공개 API, 하루 1파일).
- 오래된 날부터 받는다: 서버가 최근 2년치만 제공하므로 오래된 날이 먼저 사라질 수 있다.
- 이미 받은 날은 건너뛴다(이어받기). 요청 제한(429)이 나오면 즉시 멈추고 STOP 파일을 남긴다. 우회하지 않는다.
- 원본 값은 바꾸지 않는다. 체결 번호(trade_id)로 중복만 제거한다."""
import datetime as dt, json, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]; OUT = ROOT / "data/raw/deribit_trades"; STOP = ROOT / "logs/STOP_trades.txt"
URL = "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time?"
START, END = dt.date(2024, 11, 21), dt.date(2026, 12, 29)      # 끝나지 않은 날은 받지 않는다
PAUSE = 0.35


def stop(msg):
    STOP.write_text(f"{dt.datetime.now()} {msg}\n", encoding="utf-8"); print("STOP", msg, flush=True); sys.exit(2)


def get(**k):
    for wait in (5, 20, 60, None):
        try:
            with urllib.request.urlopen(URL + urllib.parse.urlencode(k), timeout=40) as r:
                j = json.load(r)
            time.sleep(PAUSE); return j["result"]
        except urllib.error.HTTPError as e:
            body = e.read()[:200]
            if e.code in (403, 429) or b"too_many" in body: stop(f"HTTP {e.code} {body}")
            err = f"HTTP {e.code} {body}"
        except Exception as e:
            err = repr(e)
        print("retry", err, flush=True)
        if wait is None: stop(err)
        time.sleep(wait)


if STOP.exists(): print("STOP 파일이 있음. 사람이 확인한 뒤 지우고 다시 실행:", STOP); sys.exit(2)
d = START
while d <= END:
    f = OUT / f"{d:%Y%m%d}.parquet"
    if not f.exists():
        s = int(dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc).timestamp() * 1000); e = s + 86_400_000 - 1
        cur, got, n = s, {}, 0
        while True:
            r = get(currency="BTC", kind="option", start_timestamp=cur, end_timestamp=e, count=1000, sorting="asc"); n += 1
            for x in r["trades"]: got[x["trade_id"]] = x
            if not r["has_more"] or not r["trades"]: break
            nx = r["trades"][-1]["timestamp"]
            if nx <= cur: stop(f"{d} 같은 시각 체결이 1000건을 넘어 넘길 수 없음 {cur}")
            cur = nx
        df = pd.DataFrame(list(got.values()))
        if df.empty:
            print(d, "EMPTY(파일 만들지 않음)", flush=True)
        else:
            t = f.with_suffix(".tmp"); df.sort_values(["timestamp", "trade_id"]).to_parquet(t, index=False); t.replace(f)
            print(d, "rows", len(df), "req", n, flush=True)
    d += dt.timedelta(days=1)
print("DONE", len(list(OUT.glob("*.parquet"))), "files", flush=True)
