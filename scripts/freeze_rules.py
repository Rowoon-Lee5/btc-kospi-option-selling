"""체결 비용 기본값을 정해진 방법으로 구하고 규칙을 고정한다. 이미 고정돼 있으면 아무것도 바꾸지 않는다.
사용: python freeze_rules.py <매주 불리한 폭 평균 %> <매월 불리한 폭 평균 %>   (check_trades_full.py 출력, 불리하면 양수)"""
import hashlib, json, math, sys
from pathlib import Path
D = Path(__file__).resolve().parents[1] / "docs"
if (D / "rules_v1.sha256").exists(): sys.exit("이미 고정됨")
base = [max(1.5, math.ceil(round(float(a), 4) / .5) * .5) / 100 for a in sys.argv[1:3]]
def row(opt, cap, st, perp, s, ko, kf, kt): return dict(btc_opt=opt, btc_cap=cap, btc_set=st, btc_perp=perp, slip_week=s[0], slip_month=s[1], k_opt=ko, k_fut=kf, k_ticks=kt)
C = {"measured_pct": [float(a) for a in sys.argv[1:3]], "zero": row(0, 1, 0, 0, (0, 0), 0, 0, 0), "low": row(.0003, .125, .00015, .00035, (0, 0), .0009, .000018, 0),
     "base": row(.0003, .125, .00015, .0005, base, .0015, .00002, .5), "high": row(.0004, .20, .0002, .00075, [2 * b for b in base], .0020, .00005, 1)}
(D / "costs_v1.json").write_text(json.dumps(C, indent=1, ensure_ascii=False), encoding="utf-8"); (D / "rules_v1.md").write_bytes((D / "rules_draft.md").read_bytes())
h = [hashlib.sha256((D / f).read_bytes()).hexdigest() for f in ("rules_v1.md", "costs_v1.json")]; (D / "rules_v1.sha256").write_text("\n".join(h)); print("고정", base, h)
