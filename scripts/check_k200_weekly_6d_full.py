"""코스피200 6일 전 매도 점검을 2020-03부터 전 기간으로 다시 돌리고, 등가격이 없는 주의 원인을 함께 출력한다."""
from pathlib import Path
import pandas as pd
H = Path(__file__).resolve().parent
s = (H / "check_k200_weekly_6d.py").read_text(encoding="utf-8")
assert s.count("2023-01-05") == 1 and s.count("k200_weekly_entry_coverage_6d.csv") == 1
s = s.replace("2023-01-05", "2020-03-05").replace("k200_weekly_entry_coverage_6d.csv", "k200_weekly_entry_coverage_6d_full.csv")
exec(compile(s, "k200_6d_full", "exec"))
print("--- 만기일이 목요일이 아닌 주"); x = d[pd.to_datetime(d.만기일).dt.dayofweek != 3] if "만기일" in d else d.head(0); print(x.to_string())
print("열:", list(d.columns))
y = pd.to_datetime(d.iloc[:, 0]); z = d[(y >= "2020-03-05") & (y <= "2025-12-25")]
print("2020-03~2025-12 주:", len(z), "등가격 있음:", int(z["등가격행사가"].notna().sum()) if "등가격행사가" in z else "?")
bad = z[(z["콜"] == 0) | (z["풋"] == 0)]; print("콜 또는 풋 거래 0:", len(bad)); print(bad.to_string())
