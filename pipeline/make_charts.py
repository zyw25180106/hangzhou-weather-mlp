# -*- coding: utf-8 -*-
"""make_charts.py —— 生成训练曲线、LOYO 预测图和模型 MAE 对比图。"""
import json
import os
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "docs", "figures")
os.makedirs(FIG, exist_ok=True)
os.makedirs(RES, exist_ok=True)

FONT = "C:/Windows/Fonts/msyh.ttc"
if not os.path.exists(FONT):
    FONT = "C:/Windows/Fonts/arial.ttf"


def font(size):
    return ImageFont.truetype(FONT, size)


def axes(draw, box, xr, yr, xlabel, ylabel, xticks, yticks, fmt="{:.1f}"):
    l, t, r, b = box
    draw.rectangle(box, outline="#cbd5e1", width=2)
    for v in xticks:
        x = l + (v - xr[0]) / (xr[1] - xr[0]) * (r - l)
        draw.line([(x, t), (x, b)], fill="#f1f5f9")
        draw.text((x, b + 8), str(v), fill="#64748b", font=font(18), anchor="mt")
    for v in yticks:
        y = b - (v - yr[0]) / (yr[1] - yr[0]) * (b - t)
        draw.line([(l, y), (r, y)], fill="#f1f5f9")
        draw.text((l - 10, y), fmt.format(v), fill="#64748b", font=font(18), anchor="rm")
    draw.text(((l + r) / 2, b + 42), xlabel, fill="#334155", font=font(22), anchor="mt")
    draw.text((l, t - 12), ylabel, fill="#334155", font=font(18), anchor="lb")


# ---------------- 1) 训练曲线 ----------------
df = pd.read_csv(os.path.join(DATA, "features.csv"))
FEATS = ["dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin", "dec_range",
         "dec_Tstd", "nov_T", "dec_trend", "prev_jan15_T", "prev_jan15_U", "prev_jan_mean_T",
         "jan15_mean3", "oni_son", "ao_nov", "day_index", "day_sin", "day_cos"]
train_mask = df["year"] <= 2022
val_mask = df["year"] >= 2023
X = df[FEATS].values.astype(float)
Y = df[["T1500", "U1500"]].values.astype(float)
Xtr, Xva = X[train_mask], X[val_mask]
Ytr, Yva = Y[train_mask], Y[val_mask]
mu, sd = Xtr.mean(0), Xtr.std(0); sd[sd < 1e-9] = 1
Ztr = (Xtr - mu) / sd; Zva = (Xva - mu) / sd
ym, ys = Ytr.mean(0), Ytr.std(0)
Ytrs = (Ytr - ym) / ys


class MLP:
    def __init__(self, sizes, seed=1, l2=1e-4, lr=0.005):
        rng = np.random.default_rng(seed)
        self.W = [rng.normal(0, np.sqrt(2.0 / (a + b)), (a, b)) for a, b in zip(sizes[:-1], sizes[1:])]
        self.b = [np.zeros(b) for b in sizes[1:]]
        self.l2, self.lr = l2, lr
        self.mW = [np.zeros_like(w) for w in self.W]; self.vW = [np.zeros_like(w) for w in self.W]
        self.mb = [np.zeros_like(x) for x in self.b]; self.vb = [np.zeros_like(x) for x in self.b]
        self.t = 0

    def fwd(self, x):
        hs = [x]
        for i in range(len(self.W)):
            z = hs[-1] @ self.W[i] + self.b[i]
            hs.append(np.tanh(z) if i < len(self.W) - 1 else z)
        return hs

    def train_epoch(self, x, y, batch=64, rng=None):
        idx = rng.permutation(len(x))
        for st in range(0, len(x), batch):
            ids = idx[st:st + batch]
            hs = self.fwd(x[ids]); delta = (hs[-1] - y[ids]) / len(ids)
            for i in range(len(self.W) - 1, -1, -1):
                dW = hs[i].T @ delta + self.l2 * self.W[i]; db = delta.sum(0)
                if i > 0: delta = (delta @ self.W[i].T) * (1 - hs[i] ** 2)
                self.t += 1
                for arr, grad, m, v in ((self.W[i], dW, self.mW[i], self.vW[i]),
                                        (self.b[i], db, self.mb[i], self.vb[i])):
                    m[:] = 0.9 * m + 0.1 * grad; v[:] = 0.999 * v + 0.001 * grad * grad
                    mh = m / (1 - 0.9 ** self.t); vh = v / (1 - 0.999 ** self.t)
                    arr -= self.lr * mh / (np.sqrt(vh) + 1e-8)

    def pred(self, x):
        return self.fwd(x)[-1]


net = MLP([len(FEATS), 32, 16, 2], seed=1, l2=1e-4, lr=0.01)
rng = np.random.default_rng(1)
hist = []
for ep in range(1, 301):
    net.train_epoch(Ztr, Ytrs, 64, rng)
    if ep % 5 == 0:
        ptr = net.pred(Ztr) * ys + ym
        pva = net.pred(Zva) * ys + ym
        hist.append((ep,
                     float(np.mean((ptr[:, 0] - Ytr[:, 0]) ** 2)),
                     float(np.mean((pva[:, 0] - Yva[:, 0]) ** 2)),
                     float(np.mean((ptr[:, 1] - Ytr[:, 1]) ** 2)),
                     float(np.mean((pva[:, 1] - Yva[:, 1]) ** 2))))
pd.DataFrame(hist, columns=["epoch", "train_mse_T", "val_mse_T", "train_mse_U", "val_mse_U"]).to_csv(
    os.path.join(RES, "training_history.csv"), index=False)

W, H = 1250, 640
im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
box = (200, 70, 1175, 520)
axes(d, box, (0, 300), (0, 80), "训练轮数 epoch", "MSE（℃²）", [0, 50, 100, 150, 200, 250, 300],
     [0, 20, 40, 60, 80])
l, t, r, b = box


def xy(ep, val):
    return (l + ep / 300 * (r - l), b - val / 80 * (b - t))


for col, color, name in [(1, "#0f766e", "训练集 MSE"), (2, "#e11d48", "验证集 MSE")]:
    pts = [xy(row[0], row[col]) for row in hist]
    d.line(pts, fill=color, width=4)
d.text((l + 20, t + 10), "训练集", fill="#0f766e", font=font(22))
d.text((l + 130, t + 10), "验证集", fill="#e11d48", font=font(22))
d.text((l + 220, t + 10), "（2023–2026 年留出）", fill="#64748b", font=font(18))
d.text((W / 2, 18), "MLP 训练曲线：气温 MSE", fill="#0f172a", font=font(28), anchor="mt")
im.save(os.path.join(FIG, "training_curve.png"))

# ---------------- 2) LOYO 预测 vs 实测 ----------------
ens = json.load(open(os.path.join(RES, "ensemble_result.json"), encoding="utf-8"))
wT = ens["blend"]["wT"]
years = ens["common"]
actual = [ens["loyoA"][str(y)]["actual"][0] for y in years]
pred = [wT * ens["loyoA"][str(y)]["pred"][0] + (1 - wT) * ens["loyoB"][str(y)]["pred"][0] for y in years]
im = Image.new("RGB", (1250, 640), "white"); d = ImageDraw.Draw(im)
box = (200, 70, 1175, 520)
axes(d, box, (2010, 2027), (-2, 22), "年份", "气温（℃）",
     [2011, 2013, 2015, 2017, 2019, 2021, 2023, 2025], [0, 5, 10, 15, 20], "{:.0f}")
l, t, r, b = box


def xyp(y, v):
    return (l + (y - 2010) / 17 * (r - l), b - (v + 2) / 24 * (b - t))


d.line([xyp(y, v) for y, v in zip(years, actual)], fill="#2563eb", width=3)
for y, v in zip(years, actual):
    x, yy = xyp(y, v); d.ellipse((x - 5, yy - 5, x + 5, yy + 5), fill="#2563eb")
d.line([xyp(y, v) for y, v in zip(years, pred)], fill="#e11d48", width=3)
for y, v in zip(years, pred):
    x, yy = xyp(y, v); d.ellipse((x - 5, yy - 5, x + 5, yy + 5), fill="#e11d48")
d.text((l + 20, t + 10), "实测", fill="#2563eb", font=font(22))
d.text((l + 100, t + 10), "留一年预测", fill="#e11d48", font=font(22))
d.text((W / 2, 18), "留一年（LOYO）验证：1 月 15 日 15:00 气温", fill="#0f172a", font=font(28), anchor="mt")
im.save(os.path.join(FIG, "loyo_predictions.png"))

# ---------------- 3) MAE 对比 ----------------
short = json.load(open(os.path.join(DATA, "short_lead_result.json"), encoding="utf-8"))
labels = ["气候平均", "持续性", "长时效 MLP", "短时效 MLP"]
values = [4.03, 5.91, ens["blend"]["maeT"], 3.05]
im = Image.new("RGB", (1000, 560), "white"); d = ImageDraw.Draw(im)
d.text((500, 20), "各方法在 1 月 15 日的 MAE（气温，℃）", fill="#0f172a", font=font(28), anchor="mt")
left, top, bottom = 240, 100, 480
maxv = 7
for i, (lab, v) in enumerate(zip(labels, values)):
    y = top + i * 95
    d.text((left - 15, y + 20), lab, fill="#334155", font=font(22), anchor="rm")
    d.rectangle([left, y, left + 600, y + 40], fill="#f1f5f9")
    d.rectangle([left, y, left + 600 * v / maxv, y + 40], fill="#4338ca" if lab != "持续性" else "#94a3b8")
    d.text((left + 600 * v / maxv + 10, y + 20), f"{v:.2f}", fill="#0f172a", font=font(22), anchor="lm")
im.save(os.path.join(FIG, "model_mae.png"))
print("charts saved", os.listdir(FIG))
