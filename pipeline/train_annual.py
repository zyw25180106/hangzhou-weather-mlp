# -*- coding: utf-8 -*-
"""train_annual.py —— 年尺度（每年 1 月 15 日 15:00）异常模型：Ridge 与 MLP 对照。"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
df = pd.read_csv(os.path.join(DATA, "features_annual.csv"))
df = df[df["year"] >= 2009].reset_index(drop=True)
# 2007/2008 的 jan15_mean3 缺失，已排除
train = df[df["year"] <= 2026].copy()
X2027 = df[df["year"] == 2027].iloc[0].to_dict()

SETS = {
    "A": ["dec_T", "prev_jan_mean_T", "year_trend", "oni_son", "ao_nov", "prev_jan15_T"],
    "B": ["dec_T", "dec_U", "dec_P", "nov_T", "dec_trend", "prev_jan_mean_T",
          "prev_jan15_T", "jan15_mean3", "year_trend", "oni_son", "ao_nov"],
    "C": ["dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin", "dec_range",
          "dec_Tstd", "nov_T", "dec_trend", "prev_jan15_T", "prev_jan15_U",
          "prev_jan_mean_T", "jan15_mean3", "year_trend", "oni_son", "ao_nov"],
}


def std(X):
    mu = X.mean(0)
    sd = X.std(0)
    sd[sd < 1e-9] = 1.0
    return mu, sd


def ridge_fit(X, y, alpha):
    mu, sd = std(X)
    Z = (X - mu) / sd
    Z1 = np.column_stack([np.ones(len(Z)), Z])
    A = Z1.T @ Z1 + alpha * np.eye(Z1.shape[1])
    A[0, 0] -= alpha
    w = np.linalg.solve(A, Z1.T @ y)
    return w, mu, sd


def ridge_pred(w, mu, sd, X):
    Z = (X - mu) / sd
    Z1 = np.column_stack([np.ones(len(Z)), Z])
    return Z1 @ w


class MLP:
    def __init__(self, sizes, seed=1, l2=1e-2, lr=0.005):
        self.sizes, self.l2, self.lr = sizes, l2, lr
        rng = np.random.default_rng(seed)
        self.W = [rng.normal(0, np.sqrt(2.0 / (a + b)), (a, b)) for a, b in zip(sizes[:-1], sizes[1:])]
        self.b = [np.zeros(b) for b in sizes[1:]]
        self.mW = [np.zeros_like(w) for w in self.W]
        self.vW = [np.zeros_like(w) for w in self.W]
        self.mb = [np.zeros_like(x) for x in self.b]
        self.vb = [np.zeros_like(x) for x in self.b]
        self.t = 0

    def fwd(self, x):
        hs = [x]
        for i in range(len(self.W)):
            z = hs[-1] @ self.W[i] + self.b[i]
            hs.append(np.tanh(z) if i < len(self.W) - 1 else z)
        return hs

    def train(self, x, y, epochs=300):
        n = len(x)
        for _ in range(epochs):
            hs = self.fwd(x)
            delta = (hs[-1] - y) / n
            for i in range(len(self.W) - 1, -1, -1):
                dW = hs[i].T @ delta + self.l2 * self.W[i]
                db = delta.sum(0)
                if i > 0:
                    delta = (delta @ self.W[i].T) * (1 - hs[i] ** 2)
                self.t += 1
                for arr, grad, m, v in ((self.W[i], dW, self.mW[i], self.vW[i]),
                                        (self.b[i], db, self.mb[i], self.vb[i])):
                    m[:] = 0.9 * m + 0.1 * grad
                    v[:] = 0.999 * v + 0.001 * grad * grad
                    mh = m / (1 - 0.9 ** self.t)
                    vh = v / (1 - 0.999 ** self.t)
                    arr -= self.lr * mh / (np.sqrt(vh) + 1e-8)

    def pred(self, x):
        return self.fwd(x)[-1]


years = train["year"].values
yT = train["T1500"].values
yU = train["U1500"].values
Y = np.column_stack([yT, yU])

print("annual training rows", len(train), "years", years.min(), years.max(), "2027?", X2027["year"])

# 基线
print("clim T MAE", round(float(np.mean([abs(yT[i] - np.delete(yT, i).mean()) for i in range(len(yT))])), 2))
print("clim U MAE", round(float(np.mean([abs(yU[i] - np.delete(yU, i).mean()) for i in range(len(yU))])), 2))

for name, feats in SETS.items():
    X = train[feats].values.astype(float)
    print(f"\n=== set {name} ({len(feats)} features) ===")
    for alpha in [0.3, 1, 3, 10, 30]:
        predsT, predsU = [], []
        for i in range(len(train)):
            tr = np.arange(len(train)) != i
            mu, sd = std(X[tr])
            # ridge
            for j, y in enumerate([yT, yU]):
                w, mu, sd = ridge_fit(X[tr], y[tr], alpha)
                p = ridge_pred(w, mu, sd, X[i:i + 1])[0]
                (predsT if j == 0 else predsU).append(p)
        eT = np.mean(np.abs(np.array(predsT) - yT))
        eU = np.mean(np.abs(np.array(predsU) - yU))
        print(f"  ridge alpha={alpha:>5}  LOYO T={eT:.2f} U={eU:.2f}")
    # MLP
    for hidden in [8, 16]:
        for l2 in [1e-3, 1e-2]:
            for epochs in [200]:
                predsT, predsU = [], []
                for i in range(len(train)):
                    tr = np.arange(len(train)) != i
                    mu, sd = std(X[tr])
                    Xtr = (X[tr] - mu) / sd
                    vals = []
                    for seed in range(1, 4):
                        net = MLP([X.shape[1], hidden, 2], seed=seed, l2=l2, lr=0.005)
                        net.train(Xtr, Y[tr], epochs=epochs)
                        vals.append(net.pred((X[i:i + 1] - mu) / sd)[0])
                    pr = np.mean(vals, axis=0)
                    predsT.append(pr[0]); predsU.append(pr[1])
                eT = np.mean(np.abs(np.array(predsT) - yT))
                eU = np.mean(np.abs(np.array(predsU) - yU))
                if eT < 4.0:
                    print(f"  mlp h={hidden} l2={l2} ep={epochs}: T={eT:.2f} U={eU:.2f}")
print("done")
