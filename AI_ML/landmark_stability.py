"""Đo độ rung (độ ổn định) của điểm mốc MediaPipe trên dữ liệu webcam đã thu.

Bổ sung cho sai số so với điểm click tay (AI_ML/landmark_annotator.py): đo độ
rung trên toàn bộ dữ liệu đã thu. Trong mỗi lượt người dùng giữ
một tư thế, điểm mốc đáng lẽ gần như đứng yên, nên phần dao động nhanh giữa hai mẫu
liên tiếp (cách nhau 0.2 giây) chủ yếu là nhiễu của bộ dò điểm mốc.

Chỉ số cho từng điểm (mũi, mắt, tai, vai):
- jitter_px: trung vị khoảng dịch chuyển giữa hai mẫu liên tiếp, theo pixel.
- jitter_rel: như trên nhưng chia cho độ rộng vai của khung đó (không phụ thuộc
  độ phân giải và khoảng cách tới camera). 0.01 nghĩa là rung 1% độ rộng vai.
- p95_rel: phân vị 95 của jitter_rel (các cú giật lớn).
- low_visibility: tỉ lệ mẫu có visibility < 0.5.

Mặc định chỉ dùng các lượt GOOD (ngồi yên nhất). Chạy:
    python -m AI_ML.landmark_stability                  # data/posture_landmarks_6/*.csv
    python -m AI_ML.landmark_stability --all-postures   # mọi tư thế
Kết quả ghi vào reports/landmark_stability.txt và .json.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, Sequence

import numpy as np
import pandas as pd

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001, S110
        pass

LANDMARKS = {
    "nose": 0,
    "left_eye": 2,
    "right_eye": 5,
    "left_ear": 7,
    "right_ear": 8,
    "left_shoulder": 11,
    "right_shoulder": 12,
}
VIS_THRESHOLD = 0.5
MAX_GAP_SECONDS = 1.0   # hai mẫu cách nhau lâu hơn (mất người giữa chừng) thì không tính


def _xy(df: pd.DataFrame, idx: int) -> np.ndarray:
    return np.stack([df[f"lm{idx}_x"].to_numpy(float) * df["frame_w"].to_numpy(float),
                     df[f"lm{idx}_y"].to_numpy(float) * df["frame_h"].to_numpy(float)], axis=1)


def session_jitter(df: pd.DataFrame) -> Dict[str, Dict[str, np.ndarray]]:
    """Khoảng dịch chuyển giữa các mẫu liên tiếp của một lượt, cho từng điểm.

    df: các dòng của một lượt, cột giống webcam_collector (timestamp, frame_w, frame_h, lm*_x/y/v).
    Trả về {tên điểm: {"px": mảng pixel, "rel": mảng theo độ rộng vai}}; chỉ tính cặp mẫu
    mà cả hai đều có visibility >= 0.5 ở điểm đó.
    """
    df = df.sort_values("timestamp")
    t = df["timestamp"].to_numpy(float)
    ok_gap = np.diff(t) <= MAX_GAP_SECONDS
    sw = np.linalg.norm(_xy(df, 11) - _xy(df, 12), axis=1)
    sw_pair = (sw[1:] + sw[:-1]) / 2
    out = {}
    for name, idx in LANDMARKS.items():
        xy = _xy(df, idx)
        vis = df[f"lm{idx}_v"].to_numpy(float) >= VIS_THRESHOLD
        keep = ok_gap & vis[1:] & vis[:-1] & (sw_pair > 1e-3)
        step = np.linalg.norm(np.diff(xy, axis=0), axis=1)
        out[name] = {"px": step[keep], "rel": step[keep] / sw_pair[keep]}
    return out


def _summary(px: np.ndarray, rel: np.ndarray) -> Dict[str, float]:
    if len(px) == 0:
        return {"pairs": 0, "jitter_px": None, "jitter_rel": None, "p95_rel": None}
    return {"pairs": int(len(px)), "jitter_px": round(float(np.median(px)), 3),
            "jitter_rel": round(float(np.median(rel)), 5),
            "p95_rel": round(float(np.percentile(rel, 95)), 5)}


def measure(df: pd.DataFrame, postures: Sequence[str] | None = ("GOOD",)) -> Dict:
    """Độ rung theo từng điểm, tổng và theo điều kiện ánh sáng."""
    if postures is not None:
        df = df[df["posture"].isin(postures)]
    if df.empty:
        raise ValueError("không có mẫu nào để đo")
    if "lighting" not in df:
        df = df.assign(lighting="?")
    pooled = {n: {"px": [], "rel": []} for n in LANDMARKS}
    by_light: Dict[str, Dict[str, Dict[str, list]]] = {}
    for (_, _, light), g in df.groupby(["file", "session_id", "lighting"]):
        jit = session_jitter(g)
        bucket = by_light.setdefault(light, {n: {"px": [], "rel": []} for n in LANDMARKS})
        for n, v in jit.items():
            for k in ("px", "rel"):
                pooled[n][k].append(v[k])
                bucket[n][k].append(v[k])

    def finish(d):
        return {n: _summary(np.concatenate(v["px"]) if v["px"] else np.array([]),
                            np.concatenate(v["rel"]) if v["rel"] else np.array([]))
                for n, v in d.items()}

    low_vis = {n: round(float(np.mean(df[f"lm{i}_v"].to_numpy(float) < VIS_THRESHOLD)), 4)
               for n, i in LANDMARKS.items()}
    result = finish(pooled)
    for n in result:
        result[n]["low_visibility"] = low_vis[n]
    return {
        "postures": list(postures) if postures is not None else "all",
        "n_samples": int(len(df)),
        "n_sessions": int(df.groupby(["file", "session_id"]).ngroups),
        "persons": int(df["person"].nunique()) if "person" in df else None,
        "landmarks": result,
        "by_lighting": {light: finish(d) for light, d in sorted(by_light.items())},
    }


def to_text(res: Dict) -> str:
    lines = [
        "Độ rung điểm mốc MediaPipe (sai số so với điểm click tay: reports/landmark_error.txt)",
        f"Tư thế: {res['postures']}; {res['n_samples']} mẫu, {res['n_sessions']} lượt, "
        f"{res['persons']} người; mẫu cách nhau 0.2 giây",
        "jitter = trung vị dịch chuyển giữa 2 mẫu liên tiếp; rel = chia cho độ rộng vai",
        "",
        f"{'Điểm':<16}{'jitter_px':>10}{'jitter_rel':>12}{'p95_rel':>10}{'vis<0.5':>10}",
    ]
    for n, v in res["landmarks"].items():
        if v["pairs"] == 0:
            lines.append(f"{n:<16}{'-':>10}{'-':>12}{'-':>10}{v['low_visibility']:>10.1%}")
            continue
        lines.append(f"{n:<16}{v['jitter_px']:>10.2f}{v['jitter_rel']:>12.4f}"
                     f"{v['p95_rel']:>10.4f}{v['low_visibility']:>10.1%}")
    lines += ["", "Theo ánh sáng (jitter_rel trung vị):"]
    names = list(LANDMARKS)
    lines.append(f"{'Ánh sáng':<12}" + "".join(f"{n[:12]:>15}" for n in names))
    for light, d in res["by_lighting"].items():
        cells = [f"{d[n]['jitter_rel']:.4f}" if d[n]["pairs"] else "-" for n in names]
        lines.append(f"{light:<12}" + "".join(f"{c:>15}" for c in cells))
    return "\n".join(lines) + "\n"


def run(csv_paths: Sequence[str | Path], report_stem: str | Path = "reports/landmark_stability",
        postures: Sequence[str] | None = ("GOOD",)) -> Dict:
    frames = [pd.read_csv(p).copy().assign(file=Path(p).stem) for p in csv_paths]
    if not frames:
        raise SystemExit("Không có file CSV")
    res = measure(pd.concat(frames, ignore_index=True), postures)
    stem = Path(report_stem)
    stem.parent.mkdir(parents=True, exist_ok=True)
    stem.with_suffix(".json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    text = to_text(res)
    stem.with_suffix(".txt").write_text(text, encoding="utf-8")
    print(text)
    print(f"[✓] Đã ghi {stem}.txt / .json")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--data", type=Path, default=Path("data/posture_landmarks_6"))
    ap.add_argument("--report", type=Path, default=Path("reports/landmark_stability"))
    ap.add_argument("--all-postures", action="store_true", help="đo mọi tư thế thay vì chỉ GOOD")
    a = ap.parse_args()
    run(sorted(a.data.glob("*.csv")), a.report, None if a.all_postures else ("GOOD",))
