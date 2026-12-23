# -*- coding: utf-8 -*-
"""short_lead_residual.py —— 持续性残差 MLP：用前 7 天信息学习“相对前一天的改变量”。"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
df = pd.read_csv(os.path.join(DATA, "features.csv"))
jan = df[df["day"] >= 2].copy()
series = {}
for y, g in jan.groupby("year"):
    series[int(y)] = {int(d): (float(t), float(u)) for d, t, u in zip(g["day"], g["T1500"], g["U1500"]) if not np.isnan(t)}


def make(years, days=range(10, 32)):
    X, Y, C, meta = [], [], [], []
    for y in years:
        s = series.get(y, {})
        for d in days:
            if all((d - k) in s for k in range(1, 8)) and d in s:
                X.append([v for k in range(1, 8) for v in s[d - k]])
                cur = s[d - 1]
                tgt = s[d]
                Y.append([tgt[0] - cur[0], tgt[1] - cur[1]])
                # 用原来的第 7 天窗口输入，预测增量时通常乘以 0 附近的收缩
                C.append(cur)
                meta.append((y, d))
    return np.array(X, float), np.array(Y, float), np.array(C, float), meta


class MLP:
    def __init__(self, sizes, seed=1, l2=1e-3, lr=0.005):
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

    def train(self, x, y, epochs, batch=64, seed=1):
        rng = np.random.default_rng(seed); n = len(x)
        for _ in range(epochs):
            idx = rng.permutation(n)
            for st in range(0, n, batch):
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


def fit_predict(Xtr, Ytr, Xte, Cte, seeds=3, epochs=300, hidden=32, l2=1e-3):
    mu = Xtr.mean(0); sd = Xtr.std(0); sd[sd < 1e-9] = 1
    Z = (Xtr - mu) / sd
    ym = Ytr.mean(0); ys = Ytr.std(0)
    vals = []
    for seed in range(1, seeds + 1):
        net = MLP([Xtr.shape[1], hidden, 16, 2], seed=seed, l2=l2, lr=0.005)
        net.train(Z, (Ytr - ym) / ys, epochs=epochs, seed=seed)
        vals.append(net.pred((Xte - mu) / sd) * ys + ym)
    return np.mean(vals, axis=0), np.std(vals, axis=0)


years_all = sorted(series)
rows = []
for y in years_all:
    tr_years = [v for v in years_all if v != y]
    Xtr, Ytr, Ctr, _ = make(tr_years)
    Xte, Yte, Cte, _ = make([y], days=[15])
    if len(Xte) == 0:
        continue
    res, sd = fit_predict(Xtr, Ytr, Xte, Cte, seeds=3, epochs=300)
    pred = Cte[0] + res[0]
    rows.append((y, pred[0], pred[1], Yte[0][0] + Cte[0][0], Yte[0][1] + Cte[0][1], sd[0]))
    print("year", y, "pred", np.round(pred, 2), "actual", np.round(Yte[0] + Cte[0], 2))
print("LOYO residual Jan15 MAE T", round(float(np.mean([abs(r[1] - r[3]) for r in rows])), 2),
      "U", round(float(np.mean([abs(r[2] - r[4]) for r in rows])), 2))

tr_years = [y for y in years_all if y != 2026]
Xtr, Ytr, Ctr, _ = make(tr_years)
Xte, Yte, Cte, _ = make([2026], days=[15])
res26, sd26 = fit_predict(Xtr, Ytr, Xte, Cte, seeds=10, epochs=400)
pred26 = Cte[0] + res26[0]
print("2026 residual pred", pred26, "actual", Yte[0] + Cte[0], "sd", sd26[0])
with open(os.path.join(DATA, "short_lead_residual_result.json"), "w", encoding="utf-8") as f:
    json.dump({
        "loyo": [{"year": r[0], "predT": r[1], "predU": r[2], "actualT": r[3], "actualU": r[4]} for r in rows],
        "pred2026": {"T": float(pred26[0]), "U": float(pred26[1]), "sdT": float(sd26[0][0]), "sdU": float(sd26[0][1])},
        "actual2026": {"T": float(Yte[0][0] + Cte[0][0]), "U": float(Yte[0][1] + Cte[0][1])}
    }, f, ensure_ascii=False, indent=1)
