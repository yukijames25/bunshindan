"""logic.js と同じ計算の Python 版（テストと、目印の配置・安定性の測定で使う）。"""
import json
import math
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
WEIGHTS = (2, 1, 0, -1, -2)
W = 2


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def counts(questions, n_axes):
    """軸ごとの、その軸を動かす質問の数。"""
    return [sum(1 for q in questions if q["a"][0][1][i]) for i in range(n_axes)]


def tally(questions, picks, n_axes):
    s = [0] * n_axes
    for q, p in zip(questions, picks):
        for i, x in enumerate(q["a"][0][1]):
            s[i] += WEIGHTS[p] * x
    return s, counts(questions, n_axes)


def type_key(questions, picks, n_axes):
    """logic.js の typeKey と同じ。合計が正なら +、負なら -。0なら、最初に「どちらとも」以外を選んだ質問の向き。全部「どちらとも」なら +。"""
    sums, _ = tally(questions, picks, n_axes)
    key = ""
    for i, s in enumerate(sums):
        for q, p in zip(questions, picks):
            if s != 0:
                break
            s = WEIGHTS[p] * q["a"][0][1][i]
        key += "-" if s < 0 else "+"
    return key


def candidates(molecules):
    """診断の結果に出す分子（logic.js の candidates と同じ）。noResult の分子は結果にだけ出さない。"""
    return [m for m in molecules if not m.get("noResult")]


def pick_hash(picks):
    h = 0
    for p in picks:
        h = (h * 5 + p) & 0xFFFFFFFF   # logic.js と同じく 32 ビットに収める
    return h


def rank(molecules, questions, picks, n_axes, K):
    """近い順に並べた分子 ID のリスト（logic.js の rank と同じ順）。"""
    s, c = tally(questions, picks, n_axes)
    L = 1
    for n in c:
        n = n or 1
        L = L // math.gcd(L, n) * n
    h = pick_hash(picks)
    rows = []
    for i, m in enumerate(molecules):
        d = 0
        for a, (si, ci) in enumerate(zip(s, c)):
            ci = ci or 1
            x = m["axes"][a] * L * W - si * (L // ci) * K
            d += x * x
        rows.append((d, ((h ^ (i + 1)) * 2654435761) & 0xFFFFFFFF, m["id"]))
    rows.sort()
    return [r[2] for r in rows]


def nearest(points, axes):
    """numpy 版：points（人数×軸、傾向 -1〜1）それぞれについて、近い順の分子の番号（人数×分子数）と距離。

    たくさんの人をまとめて計算するためのもの。まったく同じ距離のときは番号の小さい分子を先にする
    （画面では回答の並びで決めるが、割合を見積もる用途では差が出ない）。
    """
    import numpy as np

    pts = np.asarray(points, dtype=np.float64)
    ax = np.asarray(axes, dtype=np.float64)
    d = (pts * pts).sum(1)[:, None] - 2 * pts @ ax.T + (ax * ax).sum(1)[None, :]
    return np.argsort(d, axis=1, kind="stable"), d
