"""외장 SSD 연결이 끊긴 뒤 파일이 온전한지 확인한다(모든 parquet 파일의 내용을 실제로 읽어 본다)."""
from pathlib import Path
import pyarrow.parquet as pq
P = Path(__file__).resolve().parents[1]; n, bad = 0, []
for f in (P / "data").rglob("*.parquet"):
    n += 1
    try: pq.read_table(f)
    except Exception as e: bad.append((str(f.relative_to(P)), repr(e)[:80]))
print("읽은 파일", n, "손상", len(bad), bad[:10])
