# -*- coding: utf-8 -*-
"""train_final.py —— 年尺度单输出模型：T、U 分别建模，输出 2027 预测。"""
import json
import os
import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
df = pd.read_csv(os.path.join(DATA, "features_annual.csv"))
df = df[df["year"] >= 2009].reset_index(drop=True)
train = df[df["year"] <= 2026].reset_index(drop=True)
row27 = df[df["year"] == 2027].iloc[0]

FEATS = ["dec_T", "dec_U", "dec_P", "nov_T", "dec_trend", "prev_jan_mean_T",
         "prev_jan15_T", "jan15_mean3", "year_trend", "oni_son", "ao_nov"]
X = train[FEATS].values.astype(float)
X27 = row27[FEATS].values.astype(float).reshape(1, -1)


def std(X):
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-9] = 1.0
    return mu, sd


def ridge_fit(X, y, alpha):
    mu, sd = std(X); Z = (X - mu) / sd
    Z1 = np.column_stack([np.ones(len(Z)), Z])
    A = Z1.T @ Z1 + alpha * np.eye(Z1.shape[1]); A[0, 0] -= alpha
    return np.linalg.solve(A, Z1.T @ y), mu, sd


def ridge_pred(w, mu, sd, X):
    Z = (X - mu) / sd
    return np.column_stack([np.ones(len(Z)), Z]) @ w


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
        self.t = 0; self.history = []

    def fwd(self, x):
        hs = [x]
        for i in range(len(self.W)):
            z = hs[-1] @ self.W[i] + self.b[i]
            hs.append(np.tanh(z) if i < len(self.W) - 1 else z)
        return hs

    def train(self, x, y, epochs=300, record=False):
        n = len(x)
        for ep in range(epochs):
            hs = self.fwd(x)
            delta = (hs[-1] - y) / n
            if record:
                self.history.append(float(np.mean((hs[-1] - y) ** 2)))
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


def eval_target(y, name, hidden=16, l2=1e-2, epochs=200, seeds=3):
    print(f"\n=== {name} ===")
    clim = np.mean([abs(y[i] - np.delete(y, i).mean()) for i in range(len(y))])
    print("climatology LOYO MAE", round(float(clim), 2))
    for alpha in [3, 10, 30]:
        preds = []
        for i in range(len(y)):
            tr = np.arange(len(y)) != i
            w, mu, sd = ridge_fit(X[tr], y[tr], alpha)
            preds.append(ridge_pred(w, mu, sd, X[i:i + 1])[0])
        print(f"ridge alpha={alpha} MAE", round(float(np.mean(np.abs(np.array(preds) - y))), 3))
    best = None
    for hidden in [8, 16]:
        for l2 in [1e-3, 1e-2]:
            for epochs in [100, 200, 400]:
                preds27 = []
                preds = []
                for i in range(len(y)):
                    tr = np.arange(len(y)) != i
                    mu, sd = std(X[tr]); Xtr = (X[tr] - mu) / sd
                    ym, ys = y[tr].mean(), y[tr].std()
                    vals = []
                    for seed in range(1, seeds + 1):
                        net = MLP([X.shape[1], hidden, 1], seed=seed, l2=l2, lr=0.005)
                        net.train(Xtr, ((y[tr] - ym) / ys).reshape(-1, 1), epochs=epochs)
                        vals.append(net.pred((X[i:i + 1] - mu) / sd)[0, 0] * ys + ym)
                    preds.append(np.mean(vals))
                mae = float(np.mean(np.abs(np.array(preds) - y)))
                # 全量训练后预测 2027
                mu, sd = std(X); Xtr = (X - mu) / sd
                ym, ys = y.mean(), y.std()
                vals27 = []
                for seed in range(1, seeds + 1):
                    net = MLP([X.shape[1], hidden, 1], seed=seed, l2=l2, lr=0.005)
                    net.train(Xtr, ((y - ym) / ys).reshape(-1, 1), epochs=epochs)
                    vals27.append(net.pred((X27 - mu) / sd)[0, 0] * ys + ym)
                p27 = float(np.mean(vals27))
                if best is None or mae < best[0]:
                    best = (mae, hidden, l2, epochs, p27, preds)
                print(f"mlp h={hidden} l2={l2} ep={epochs}: MAE={mae:.3f}  2027={p27:.2f}")
    print("BEST", best[:5])
    return best


T = train["T1500"].values.astype(float)
U = train["U1500"].values.astype(float)
bestT = eval_target(T, "temperature")
bestU = eval_target(U, "humidity")
print("\nBEST T 2027", bestT[4], "BEST U 2027", bestU[4])
