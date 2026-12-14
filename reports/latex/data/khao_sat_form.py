"""Tính thống kê mô tả từ khao_sat_form.csv (chép từ Google Form "Khảo sát trải nghiệm người dùng
ứng dụng PostureAI", 10 câu trả lời ngày 2026-12-13). Chạy: python reports/latex/data/khao_sat_form.py"""
import csv
import statistics as st
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
D = Path(__file__).parent
rows = list(csv.DictReader((D / "khao_sat_form.csv").open(encoding="utf-8-sig")))
qs = [k for k in rows[0] if k[0] in "AB" and k[1:].isdigit()]
flat = {r["ma"] for r in rows if len({r[q] for q in qs}) == 1}  # chọn cùng một mức cho cả 16 câu
out = [f"n = {len(rows)}; phiếu chọn cùng một mức ở cả 16 câu: {', '.join(sorted(flat))}",
       "câu | TB | trung vị | số chọn 4-5 | số chọn 1-2 | TB bỏ phiếu một mức | 4-5 bỏ phiếu một mức"]
for q in qs:
    a = [int(r[q]) for r in rows]
    b = [int(r[q]) for r in rows if r["ma"] not in flat]
    out.append(f"{q:<3} | {st.mean(a):.2f} | {st.median(a):g} | {sum(x >= 4 for x in a)}/{len(a)} | "
               f"{sum(x <= 2 for x in a)}/{len(a)} | {st.mean(b):.2f} | {sum(x >= 4 for x in b)}/{len(b)}")
for name, sel in (("tất cả", rows), ("bỏ phiếu một mức", [r for r in rows if r["ma"] not in flat])):
    out.append(f"Tiếp tục dùng ({name}): " + ", ".join(
        f"{v} {sum(r['tiep_tuc'] == v for r in sel)}" for v in ("Có", "Có thể", "Không")))
(D / "khao_sat_form.txt").write_text("\n".join(out) + "\n", encoding="utf-8")
print("\n".join(out))
