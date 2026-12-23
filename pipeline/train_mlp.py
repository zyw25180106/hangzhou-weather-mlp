# -*- coding: utf-8 -*-
"""
train_mlp.py —— 用 12 月状态预测次年 1 月 15:00 气温/湿度的 NumPy MLP
- 按年份留一（LOYO）评估
- 与气候平均、持续性、最近质心式基线比较
- 训练最终模型并输出 2027-01-15 预测
"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")

df = pd.read_csv(os.path.join(DATA, "features.csv"))
pred2027 = json.load(open(os.path.join(DATA, "predict_2027.json"), encoding="utf-8"))

SETS = {
    "min": ["dec_T", "dec_U", "prev_jan15_T", "oni_son", "year_trend",
            "day_index", "day_sin", "day_cos"],
    "small": ["dec_T", "dec_U", "dec_P", "nov_T", "dec_trend",
              "prev_jan15_T", "prev_jan15_U", "oni_son", "ao_nov", "year_trend",
              "day_index", "day_sin", "day_cos"],
    "full": ["dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin",
             "dec_range", "dec_Tstd", "nov_T", "dec_trend", "prev_jan15_T",
             "prev_jan15_U", "prev_jan_mean_T", "jan15_mean3", "oni_son", "ao_nov",
             "year_trend", "day_index", "day_sin", "day_cos"],
    "full_notrend": ["dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin",
                     "dec_range", "dec_Tstd", "nov_T", "dec_trend", "prev_jan15_T",
                     "prev_jan15_U", "prev_jan_mean_T", "jan15_mean3", "oni_son", "ao_nov",
                     "day_index", "day_sin", "day_cos"],
}

FEATURES = SETS["small"]


def standardize(train, other):
    mu = train.mean(0)
    sd = train.std(0)
    sd[sd < 1e-8] = 1.0
    return (train - mu) / sd, (other - mu) / sd, mu, sd


class MLP:
    def __init__(self, sizes, seed=1, l2=1e-4, lr=0.01):
        self.sizes = sizes
        self.l2 = l2
        self.lr = lr
        rng = np.random.default_rng(seed)
        self.W = []
        self.b = []
        for a, b in zip(sizes[:-1], sizes[1:]):
            self.W.append(rng.normal(0, np.sqrt(2.0 / (a + b)), (a, b)))
            self.b.append(np.zeros(b))
        self.mW = [np.zeros_like(w) for w in self.W]
        self.vW = [np.zeros_like(w) for w in self.W]
        self.mb = [np.zeros_like(x) for x in self.b]
        self.vb = [np.zeros_like(x) for x in self.b]
        self.t = 0

    def forward(self, x):
        hs = [x]
        for i in range(len(self.W)):
            z = hs[-1] @ self.W[i] + self.b[i]
            h = np.tanh(z) if i < len(self.W) - 1 else z
            hs.append(h)
        return hs

    def train(self, x, y, epochs=800, batch=64, seed=1):
        rng = np.random.default_rng(seed)
        n = len(x)
        history = []
        for ep in range(epochs):
            idx = rng.permutation(n)
            for start in range(0, n, batch):
                ids = idx[start:start + batch]
                xb, yb = x[ids], y[ids]
                hs = self.forward(xb)
                pred = hs[-1]
                delta = (pred - yb) / len(ids)
                for i in range(len(self.W) - 1, -1, -1):
                    dW = hs[i].T @ delta + self.l2 * self.W[i]
                    db = delta.sum(0)
                    if i > 0:
                        delta = (delta @ self.W[i].T) * (1.0 - hs[i] ** 2)
                    self.t += 1
                    for arr, grad, m, v in ((self.W[i], dW, self.mW[i], self.vW[i]),
                                            (self.b[i], db, self.mb[i], self.vb[i])):
                        m[:] = 0.9 * m + 0.1 * grad
                        v[:] = 0.999 * v + 0.001 * grad * grad
                        mh = m / (1 - 0.9 ** self.t)
                        vh = v / (1 - 0.999 ** self.t)
                        arr -= self.lr * mh / (np.sqrt(vh) + 1e-8)
            if ep % 50 == 0 or ep == epochs - 1:
                pred = self.forward(x)[-1]
                history.append((ep, float(np.mean((pred - y) ** 2))))
        return history

    def predict(self, x):
        return self.forward(x)[-1]


features = FEATURES
X = df[features].values.astype(float)
yT = df["T1500"].values.astype(float)
yU = df["U1500"].values.astype(float)
years = df["year"].values
Y = np.column_stack([yT, yU])

# 均值/尺度在训练年内部计算；这里先做一次全局标准化用于最终模型
print("rows", len(df), "years", sorted(set(years)), "features", len(features))

# ---------------- 基线 ----------------
print("\nLOYO 基线（1 月 15 日，15:00）")
base = []
for yr in sorted(set(years)):
    te = years == yr
    tr = ~te
    if (df.loc[te, "day"] == 15).sum() == 0:
        continue
    idx15 = np.where(te & (df["day"].values == 15))[0]
    climT = yT[tr].mean()
    climU = yU[tr].mean()
    persT = df.loc[te & (df["day"] == 15), "prev_jan15_T"].values[0]
    persU = df.loc[te & (df["day"] == 15), "prev_jan15_U"].values[0]
    m3T = df.loc[te & (df["day"] == 15), "jan15_mean3"].values[0]
    base.append((yr, yT[idx15[0]], yU[idx15[0]], climT, climU, persT, persU, m3T))
for row in base:
    print(" ", row[0], "actual", round(row[1], 2), "clim", round(row[3], 2),
          "pers", round(row[5], 2), "m3", round(row[7], 2))

for name, col in [("气候平均", 3), ("持续性", 5), ("前3年均值", 7)]:
    eT = np.mean([abs(r[1] - r[col]) for r in base])
    print(f"{name} MAE(T) = {eT:.2f}")
print("气候平均 MAE(U) =", round(float(np.mean([abs(r[2] - r[4]) for r in base])), 2))

# ---------------- MLP LOYO ----------------
from itertools import product

configs = []
for setname in ["min", "small", "full", "full_notrend"]:
    configs.append(setname)

results = {}
for setname in configs:
    features = SETS[setname]
    X = df[features].values.astype(float)
    for epochs in [300, 600, 1000]:
        preds = []
        for yr in sorted(set(years)):
            te = years == yr
            tr = ~te
            Xtr, Xte, mu, sd = standardize(X[tr], X[te])
            Ytr, Yte, ymu, ysd = standardize(Y[tr], Y[te])
            # 训练集包含全部 1 月样本；测试预测 1 月 15 日
            vals = []
            for seed in [1]:
                net = MLP([Xtr.shape[1], 32, 16, 2], seed=seed, l2=1e-4, lr=0.01)
                net.train(Xtr, Ytr, epochs=epochs, batch=64, seed=seed)
                vals.append(net.predict(Xte) * ysd + ymu)
            pr = np.mean(vals, axis=0)
            te_idx = np.where(te)[0]
            local = np.where(df["day"].values[te_idx] == 15)[0]
            preds.append((yr, pr[local][0], Y[te_idx[local][0]]))
        eT = np.mean([abs(p[1][0] - p[2][0]) for p in preds])
        eU = np.mean([abs(p[1][1] - p[2][1]) for p in preds])
        results[(setname, epochs)] = (eT, eU, preds)
        print(f"{setname:12s} epochs={epochs:4d}  LOYO Jan15 MAE  T={eT:.2f}  U={eU:.2f}")

best_key = min(results, key=lambda k: results[k][0] + results[k][1] / 100)
print("best", best_key, results[best_key][:2])
print("best per-year predictions:")
for p in results[best_key][2]:
    print(" ", p[0], "pred", np.round(p[1], 2), "actual", np.round(p[2], 2))

# 保存详细结果
out = {
    "features": feature_names if False else None,
}
