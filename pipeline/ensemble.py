# -*- coding: utf-8 -*-
"""
ensemble.py —— 两个神经网络（全 1 月样本 MLP 与年尺度 MLP）的留一年评估、权重与 2027 预测
"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "results")
os.makedirs(OUT, exist_ok=True)

alljan = pd.read_csv(os.path.join(DATA, "features.csv"))
annual = pd.read_csv(os.path.join(DATA, "features_annual.csv"))
annual = annual[annual["year"] >= 2009].reset_index(drop=True)
annual_tr = annual[annual["year"] <= 2026].reset_index(drop=True)
rowA = json.load(open(os.path.join(DATA, "predict_2027.json"), encoding="utf-8"))
rowB = annual[annual["year"] == 2027].iloc[0]

FEAT_A = ["dec_T", "dec_U", "dec_P", "dec_Ff", "dec_Tmax", "dec_Tmin", "dec_range",
          "dec_Tstd", "nov_T", "dec_trend", "prev_jan15_T", "prev_jan15_U",
          "prev_jan_mean_T", "jan15_mean3", "oni_son", "ao_nov",
          "day_index", "day_sin", "day_cos"]
FEAT_B = ["dec_T", "dec_U", "dec_P", "nov_T", "dec_trend", "prev_jan_mean_T",
          "prev_jan15_T", "jan15_mean3", "year_trend", "oni_son", "ao_nov"]


class MLP:
    def __init__(self, sizes, seed=1, l2=1e-4, lr=0.005):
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

    def train(self, x, y, epochs, batch=64, seed=1):
        rng = np.random.default_rng(seed)
        n = len(x)
        for _ in range(epochs):
            idx = rng.permutation(n)
            for start in range(0, n, batch):
                ids = idx[start:start + batch]
                hs = self.fwd(x[ids])
                delta = (hs[-1] - y[ids]) / len(ids)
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


def prepare(df, feats):
    X = df[feats].values.astype(float)
    Y = df[["T1500", "U1500"]].values.astype(float)
    return X, Y


def fit_predict(X, Y, Xtest, sizes, epochs, seeds, batch, l2=1e-4, lr=0.005):
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-10] = 1.0
    Z = (X - mu) / sd
    ym = Y.mean(0); ys = Y.std(0)
    vals = []
    for seed in range(1, seeds + 1):
        net = MLP(sizes, seed=seed, l2=l2, lr=lr)
        net.train(Z, (Y - ym) / ys, epochs=epochs, batch=batch, seed=seed)
        vals.append(net.pred((Xtest - mu) / sd) * ys + ym)
    return np.mean(vals, axis=0), np.std(vals, axis=0)


def loyo(df, feats, sizes, epochs, seeds, batch, l2=1e-4):
    X, Y = prepare(df, feats)
    years = df["year"].values
    out = {}
    for yr in sorted(set(years)):
        tr = years != yr
        te = years == yr
        pred, sd = fit_predict(X[tr], Y[tr], X[te], sizes, epochs, seeds, batch, l2)
        # 找到该年的 1 月 15 日
        local = np.where(df["day"].values[te] == 15)[0]
        if len(local) == 0:
            continue
        out[int(yr)] = {"pred": pred[local[0]].tolist(), "actual": Y[te][local[0]].tolist()}
    return out


print("training Model A (all-Jan)...")
loyoA = loyo(alljan[alljan["year"] <= 2026], FEAT_A, [len(FEAT_A), 32, 16, 2], 300, 3, 64)
XA, YA = prepare(alljan[alljan["year"] <= 2026], FEAT_A)
rowAvec = np.array([[rowA[f] for f in FEAT_A]])
predA, sdA = fit_predict(XA, YA, rowAvec, [len(FEAT_A), 32, 16, 2], 300, 20, 64)

print("training Model B (annual)...")
loyoB = loyo(annual_tr, FEAT_B, [len(FEAT_B), 16, 2], 200, 3, 64, l2=1e-2)
XB, YB = prepare(annual_tr, FEAT_B)
rowBvec = np.array([[rowB[f] for f in FEAT_B]])
predB, sdB = fit_predict(XB, YB, rowBvec, [len(FEAT_B), 16, 2], 200, 20, 64, l2=1e-2)

common = sorted(set(loyoA) & set(loyoB))
print("LOYO common years", common)
for name, lo in [("A", loyoA), ("B", loyoB)]:
    eT = np.mean([abs(lo[y]["pred"][0] - lo[y]["actual"][0]) for y in common])
    eU = np.mean([abs(lo[y]["pred"][1] - lo[y]["actual"][1]) for y in common])
    print(f"model {name}: LOYO T={eT:.2f} U={eU:.2f}")

# 权重搜索
best = (1e9, None)
for w in np.linspace(0, 1, 21):
    eT = np.mean([abs(w * loyoA[y]["pred"][0] + (1 - w) * loyoB[y]["pred"][0] - loyoA[y]["actual"][0]) for y in common])
    if eT < best[0]:
        best = (eT, w)
print("best blend T", best)
bestU = (1e9, None)
for w in np.linspace(0, 1, 21):
    eU = np.mean([abs(w * loyoA[y]["pred"][1] + (1 - w) * loyoB[y]["pred"][1] - loyoA[y]["actual"][1]) for y in common])
    if eU < bestU[0]:
        bestU = (eU, w)
print("best blend U", bestU)
wT = best[1]; wU = bestU[1]
finalT = wT * predA[0, 0] + (1 - wT) * predB[0, 0]
finalU = wU * predA[0, 1] + (1 - wU) * predB[0, 1]
print("predA", np.round(predA[0], 2), "sd", np.round(sdA[0], 2))
print("predB", np.round(predB[0], 2), "sd", np.round(sdB[0], 2))
print("FINAL 2027", round(float(finalT), 2), round(float(finalU), 2), "wT", wT, "wU", wU)

res = {
    "loyoA": loyoA, "loyoB": loyoB, "common": common,
    "blend": {"wT": float(wT), "wU": float(wU), "maeT": float(best[0]), "maeU": float(bestU[0])},
    "predA": predA.tolist(), "sdA": sdA.tolist(), "predB": predB.tolist(), "sdB": sdB.tolist(),
    "final": {"T": float(finalT), "U": float(finalU)},
}
with open(os.path.join(OUT, "ensemble_result.json"), "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=1)
print("saved", os.path.join(OUT, "ensemble_result.json"))
