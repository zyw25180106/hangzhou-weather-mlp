# -*- coding: utf-8 -*-
"""short_lead.py —— 用前 7 天 15:00 的 T/U 预测下一天 15:00（课程网站的 2026-01-15 回测）"""
import os
import numpy as np
import pandas as pd
import json

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
df = pd.read_csv(os.path.join(DATA, "features.csv"))
# 只取 1 月、每天 15:00 的目标
jan = df[df["day"] >= 2].copy()
series = {}
for y, g in jan.groupby("year"):
    series[int(y)] = {int(d): (float(t), float(u)) for d, t, u in zip(g["day"], g["T1500"], g["U1500"]) if not np.isnan(t)}

FEAT_NAMES = [f"{kind}_{k}" for k in range(1, 8) for kind in ("T", "U")]


def make_windows(years, days=range(10, 32)):
    X, Y, meta = [], [], []
    for y in years:
        s = series.get(y, {})
        for d in days:
            if all((d - k) in s for k in range(1, 8)) and d in s:
                q = []
                for k in range(1, 8):
                    q.extend(s[d - k])
                X.append(q)
                Y.append(s[d])
                meta.append((y, d))
    return np.array(X, float), np.array(Y, float), meta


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


def fit_predict(Xtr, Ytr, Xte, seeds=5, epochs=400, hidden=32, l2=1e-4):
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
print("years", years_all)
# LOYO 评估 Jan 15（每个目标年都用其他年训练；2026 也加入）
rows = []
for y in years_all:
    if y == 2011:
        continue
    tr_years = [v for v in years_all if v != y]
    Xtr, Ytr, _ = make_windows(tr_years)
    Xte, Yte, meta = make_windows([y], days=[15])
    if len(Xte) == 0:
        continue
    pr, sd = fit_predict(Xtr, Ytr, Xte, seeds=3, epochs=300)
    rows.append((y, pr[0][0], pr[0][1], Yte[0][0], Yte[0][1]))
    print("year", y, "pred", np.round(pr[0], 2), "actual", np.round(Yte[0], 2), "sd", np.round(sd[0], 2))
print("LOYO Jan15 MAE T", round(float(np.mean([abs(r[1] - r[3]) for r in rows])), 2),
      "U", round(float(np.mean([abs(r[2] - r[4]) for r in rows])), 2))

# 2026: 用 2011,2013-2025 训练，输入 2026-01-08..14；已有 2026 目标
tr_years = [y for y in years_all if y != 2026]
Xtr, Ytr, _ = make_windows(tr_years)
Xte, Yte, _ = make_windows([2026], days=[15])
pr26, sd26 = fit_predict(Xtr, Ytr, Xte, seeds=10, epochs=400)
print("2026 prediction", pr26[0], "actual", Yte[0], "sd", sd26[0])

# 2027 无法构造 1 月 8-14 的输入（未来），所以短时效模型只做 2026 回测。
with open(os.path.join(DATA, "short_lead_result.json"), "w", encoding="utf-8") as f:
    json.dump({
        "loyo": [{"year": r[0], "predT": r[1], "predU": r[2], "actualT": r[3], "actualU": r[4]} for r in rows],
        "pred2026": {"T": float(pr26[0][0]), "U": float(pr26[0][1]), "sdT": float(sd26[0][0]), "sdU": float(sd26[0][1])},
        "actual2026": {"T": float(Yte[0][0]), "U": float(Yte[0][1])}
    }, f, ensure_ascii=False, indent=1)
