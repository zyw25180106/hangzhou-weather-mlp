# -*- coding: utf-8 -*-
"""
build_model_data.py —— 构造“用 12 月状态预测 1 月逐日 15:00 气温/湿度”的数据集
输出：data/features.csv、data/predict_2027.json
"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARSED = os.path.join(ROOT, "raw", "ru8_parsed.csv")
ONI = os.path.join(ROOT, "raw", "oni.txt")
AO = os.path.join(ROOT, "raw", "ao.txt")
OUT = os.path.join(ROOT, "data")
os.makedirs(OUT, exist_ok=True)

df = pd.read_csv(PARSED, parse_dates=["timestamp"])
df["date"] = df["timestamp"].dt.date
df["hour"] = df["timestamp"].dt.hour
df = df.sort_values("timestamp").reset_index(drop=True)


def read_oni():
    out = {}
    for line in open(ONI, encoding="utf-8").read().splitlines()[1:]:
        p = line.split()
        if len(p) >= 4:
            try:
                out[(p[0], int(p[1]))] = float(p[3])
            except ValueError:
                pass
    return out


def read_ao():
    out = {}
    for line in open(AO, encoding="utf-8").read().splitlines():
        p = line.split()
        if len(p) >= 3:
            try:
                out[(int(p[0]), int(p[1]))] = float(p[2])
            except ValueError:
                pass
    return out


ONI_MAP = read_oni()
AO_MAP = read_ao()


def day_frame(d):
    return df[df["date"] == d]


def value_at(d, hour):
    x = day_frame(d)
    x = x[x["hour"] == hour]
    if len(x) == 0:
        return None
    return x.iloc[0]


def target_1500(d):
    """返回目标日 15:00 的 (T, U)，优先 15 点，其次 14/17，再 14/20 插值。"""
    r15 = value_at(d, 15)
    if r15 is not None and not pd.isna(r15["T"]):
        return float(r15["T"]), (None if pd.isna(r15["U"]) else float(r15["U"]))
    r14 = value_at(d, 14)
    if r14 is None or pd.isna(r14["T"]):
        return None
    for h in (17, 20):
        rh = value_at(d, h)
        if rh is not None and not pd.isna(rh["T"]):
            span = h - 14
            t = r14["T"] + (rh["T"] - r14["T"]) / span
            u = None
            if not pd.isna(r14["U"]) and not pd.isna(rh["U"]):
                u = r14["U"] + (rh["U"] - r14["U"]) / span
            return float(t), (None if u is None else float(u))
    return None


def period_stats(start, end):
    sub = df[(df["date"] >= start) & (df["date"] <= end)]
    if sub.empty:
        return None
    daily = sub.groupby("date").agg(
        T=("T", "mean"), U=("U", "mean"), P=("P_hpa", "mean"), Ff=("Ff", "mean"),
        RRR=("RRR", "sum"), n=("T", "count"), Tmax=("T", "max"), Tmin=("T", "min")
    )
    daily = daily[daily["n"] >= 4]
    if len(daily) < 5:
        return None
    return {
        "T": float(daily["T"].mean()),
        "U": float(daily["U"].mean()),
        "P": float(daily["P"].mean()),
        "Ff": float(daily["Ff"].mean()),
        "Tmax": float(daily["Tmax"].mean()),
        "Tmin": float(daily["Tmin"].mean()),
        "range": float((daily["Tmax"] - daily["Tmin"]).mean()),
        "Tstd": float(daily["T"].std()),
        "precip": float(daily["RRR"].sum()),
        "raindays": float((daily["RRR"] > 0.1).sum()),
    }


def jan_mean(year, start_day=2, end_day=31):
    vals = []
    for day in range(start_day, end_day + 1):
        d = date(year, 1, day)
        r = target_1500(d)
        if r and r[0] is not None:
            vals.append(r[0])
    return float(np.mean(vals)) if vals else None


from datetime import date

# 预计算每年 1 月 15 日 15:00 与 1 月均温
jan15 = {}
janmean = {}
for y in range(2005, 2027):
    r = target_1500(date(y, 1, 15))
    if r:
        jan15[y] = r
    janmean[y] = jan_mean(y)

print("Jan15 available years:", sorted(jan15))

FEATURES = [
    "dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin", "dec_range",
    "dec_Tstd", "dec_precip", "dec_raindays", "nov_T", "dec_trend",
    "prev_jan15_T", "prev_jan15_U", "prev_jan_mean_T", "jan15_mean3",
    "oni_son", "ao_nov", "year_trend", "day_index", "day_sin", "day_cos",
]


def make_rows(year, days, missing_target_ok=False):
    dec = period_stats(date(year - 1, 12, 1), date(year - 1, 12, 20))
    nov = period_stats(date(year - 1, 11, 22), date(year - 1, 11, 30))
    dec_first = period_stats(date(year - 1, 12, 1), date(year - 1, 12, 7))
    dec_last = period_stats(date(year - 1, 12, 14), date(year - 1, 12, 20))
    if not dec or not nov or not dec_first or not dec_last:
        return []
    prev15 = jan15.get(year - 1)
    prev_mean = janmean.get(year - 1)
    mean3 = [jan15[y][0] for y in (year - 1, year - 2, year - 3) if y in jan15]
    mean3 = float(np.mean(mean3)) if len(mean3) == 3 else np.nan
    base = {
        "dec_T": dec["T"], "dec_U": dec["U"], "dec_P": dec["P"], "dec_Ff": dec["Ff"],
        "dec_Tmax": dec["Tmax"], "dec_Tmin": dec["Tmin"], "dec_range": dec["range"],
        "dec_Tstd": dec["Tstd"], "dec_precip": dec["precip"], "dec_raindays": dec["raindays"],
        "nov_T": nov["T"], "dec_trend": dec_last["T"] - dec_first["T"],
        "prev_jan15_T": prev15[0] if prev15 else np.nan,
        "prev_jan15_U": prev15[1] if prev15 and prev15[1] is not None else np.nan,
        "prev_jan_mean_T": prev_mean if prev_mean is not None else np.nan,
        "jan15_mean3": mean3,
        "oni_son": ONI_MAP.get(("SON", year - 1), np.nan),
        "ao_nov": AO_MAP.get((year - 1, 11), np.nan),
        "year_trend": (year - 2010) / 10.0,
    }
    rows = []
    for day in days:
        target = target_1500(date(year, 1, day))
        if target is None and not missing_target_ok:
            continue
        doy = date(year, 1, day).timetuple().tm_yday
        row = dict(base)
        row.update({
            "year": year, "day": day,
            "day_index": day,
            "day_sin": float(np.sin(2 * np.pi * doy / 365.25)),
            "day_cos": float(np.cos(2 * np.pi * doy / 365.25)),
        })
        if target:
            row["T1500"] = target[0]
            row["U1500"] = target[1]
        else:
            row["T1500"] = np.nan
            row["U1500"] = np.nan
        rows.append(row)
    return rows


# 先看各年可用性
for y in range(2007, 2027):
    rows = make_rows(y, range(2, 32))
    if rows:
        print(y, "samples", len(rows), "decT", round(rows[0]["dec_T"], 2),
              "prev15", None if np.isnan(rows[0]["prev_jan15_T"]) else round(rows[0]["prev_jan15_T"], 2),
              "ONI", rows[0]["oni_son"])

# 用于建模的年份：1 月和 12 月都有 8 次/天观测（14/17 点可用）的年份
# 2011、2014-2026；先检查 Jan15 是否可用
selected = []
for y in range(2007, 2027):
    if y not in jan15:
        continue
    # 检查 1 月 14/17 是否有数据（15 点插值质量）
    if value_at(date(y, 1, 14), 14) is None or value_at(date(y, 1, 17), 17) is None:
        continue
    selected.append(y)
print("selected years:", selected)

rows = []
for y in selected:
    rows.extend(make_rows(y, range(2, 32)))
data = pd.DataFrame(rows)
data = data[data["T1500"].notna()]
print("dataset", data.shape, "years", sorted(data["year"].unique()))
print(data[["year", "dec_T", "prev_jan15_T", "oni_son", "T1500", "U1500"]].groupby("year").first().to_string())

# 2027 预测样本：Dec 2026，1 月 15 日
pred_rows = make_rows(2027, [15], missing_target_ok=True)
print("predict row", pred_rows)
if pred_rows:
    with open(os.path.join(OUT, "predict_2027.json"), "w", encoding="utf-8") as f:
        json.dump(pred_rows[0], f, ensure_ascii=False, indent=1)

os.makedirs(OUT, exist_ok=True)
data.to_csv(os.path.join(OUT, "features.csv"), index=False)
print("saved", os.path.join(OUT, "features.csv"), data.shape)

# 年尺度：每年只取 1 月 15 日，用于“逐年年份”的小样本模型（含 2007-2026 全部年份）
annual = []
for y in range(2007, 2027):
    annual.extend(make_rows(y, [15]))
annual.append(pred_rows[0] if pred_rows else {})
ann = pd.DataFrame(annual)
ann.to_csv(os.path.join(OUT, "features_annual.csv"), index=False)
print("saved annual", ann.shape)
print(ann[["year", "T1500", "U1500", "dec_T", "prev_jan15_T", "oni_son", "ao_nov", "year_trend"]].tail(8).to_string(index=False))
