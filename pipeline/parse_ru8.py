# -*- coding: utf-8 -*-
"""
parse_ru8.py —— 解析 ru8.rp5.ru 归档页（30 天/页）为 CSV

输出：raw/ru8_parsed.csv
列：timestamp,T,U,P_mmhg,P_hpa,Ff,RRR
- timestamp 为杭州当地时间
- T 取 t_0（摄氏度）；U 为相对湿度（%）
- P 为海平面气压（mmHg），P_hpa 为换算后的 hPa
- RRR：No precipitation -> 0；Trace -> 0.1
"""
import glob
import os
import re
import csv
from datetime import datetime

import lxml.html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "raw", "ru8")
OUT = os.path.join(ROOT, "raw", "ru8_parsed.csv")

MONTHS = {m: i + 1 for i, m in enumerate(
    ["January", "February", "March", "April", "May", "June",
     "July", "August", "September", "October", "November", "December"])}
NUM = re.compile(r"-?\d+(?:\.\d+)?")


def first_num(text):
    m = NUM.search(text or "")
    return float(m.group(0)) if m else None


def parse_file(path):
    root = lxml.html.parse(path).getroot()
    try:
        table = root.get_element_by_id("archiveTable")
    except KeyError:
        print("no table", path)
        return []
    rows = table.xpath(".//tr")
    out = []
    year = month = day = None
    for tr in rows:
        tds = tr.xpath("./td")
        if not tds:
            continue
        classes = [td.get("class", "") for td in tds]
        if any(c.startswith("cl_hd") for c in classes):
            continue
        offset = 0
        if classes[0].startswith("cl_dt"):
            txt = tds[0].text_content().replace("\xa0", " ")
            m = re.search(r"(?:(\d{4})\s*)?([A-Za-z]+)\s+(\d{1,2})", txt)
            if not m:
                continue
            if m.group(1):
                year = int(m.group(1))
            month = MONTHS.get(m.group(2), month)
            day = int(m.group(3))
            offset = 1
            if year is None or month is None:
                continue
        # 这一行是否有小时列
        if not classes[offset].startswith("cl_hr"):
            continue
        hour = first_num(tds[offset].text_content())
        if hour is None:
            continue
        data = tds[offset + 1:]
        if len(data) < 7:
            continue
        T = first_num(data[0].text_content())
        Po = first_num(data[1].text_content())
        P = first_num(data[2].text_content())
        U = first_num(data[4].text_content())
        dd_text = data[5].text_content()
        ff_text = data[6].text_content() if len(data) > 6 else ""
        m_sp = re.search(r"\(([\d.]+)\s*m/s\)", ff_text)
        if m_sp:
            Ff = float(m_sp.group(1))
        elif "Calm" in ff_text:
            Ff = 0.0
        else:
            Ff = None
        # 降水
        RRR = None
        for td in data:
            cls = td.get("class", "")
            if "cl" in cls and ("pr_0" in td.text_content() or "No precipitation" in td.text_content()
                                or "Trace" in td.text_content()):
                txt = td.text_content()
                if "No precipitation" in txt:
                    RRR = 0.0
                elif "Trace" in txt:
                    RRR = 0.1
                else:
                    RRR = first_num(txt)
                break
        if T is None and U is None:
            continue
        out.append({
            "timestamp": f"{year:04d}-{month:02d}-{day:02d} {int(hour):02d}:00",
            "T": T, "U": U, "P_mmhg": P,
            "P_hpa": round(P * 1.33322, 2) if P is not None else None,
            "Ff": Ff, "RRR": RRR,
        })
    return out


def main():
    files = sorted(glob.glob(os.path.join(SRC, "archive_*.html")))
    rows = []
    for f in files:
        r = parse_file(f)
        print(os.path.basename(f), len(r))
        rows.extend(r)
    # 去重（同一 timestamp 保留第一次）
    seen = {}
    for r in rows:
        seen[r["timestamp"]] = r
    rows = sorted(seen.values(), key=lambda x: x["timestamp"])
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["timestamp", "T", "U", "P_mmhg", "P_hpa", "Ff", "RRR"])
        w.writeheader()
        w.writerows(rows)
    print("rows", len(rows), "range", rows[0]["timestamp"], rows[-1]["timestamp"])
    print("out", OUT)


if __name__ == "__main__":
    main()
