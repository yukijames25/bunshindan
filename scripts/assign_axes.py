"""分子に付ける「診断用の目印」（4軸の位置）を決め直す。

目印は分子の化学的な性質とは関係なく、診断の結果がなるべく偏らないように置く。
「軸ごとの合計」ごとの出やすさ（respondents.py のモデル）を重みにした点の集まりを、
重みつき k-means（ロイド法）で分子の数だけの代表点にまとめ、1/scale 刻み（いまは 0.05 刻み）に丸めて各分子に割り当てる。
乱数は使わないので、何度実行しても同じ結果になる。

使い方: pip install numpy && python scripts/assign_axes.py   （data/molecules.json の axes を書き換える）
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from diagnosis import W, candidates, counts, load  # noqa: E402
from respondents import state_weights  # noqa: E402


def weighted_points(questions, n_axes):
    """(点の配列 人数×軸（傾向 -1〜1）, 重みの配列)。点は辞書順に並べる（決定的にするため）。"""
    sw = state_weights(questions, n_axes)
    c = counts(questions, n_axes)
    states = sorted(sw)
    pts = np.array([[s[i] / (W * c[i]) for i in range(n_axes)] for s in states])
    return pts, np.array([sw[s] for s in states])


def kmeans(pts, w, k, rounds=300):
    # 初期値：重みの累積が等間隔になる点を k 個取る（決定的。出やすいところに多めに置かれる）
    cum = np.cumsum(w) / w.sum()
    cent = pts[np.searchsorted(cum, (np.arange(k) + 0.5) / k)].copy()
    for _ in range(rounds):
        d = (pts * pts).sum(1)[:, None] - 2 * pts @ cent.T + (cent * cent).sum(1)[None, :]
        lab = d.argmin(1)
        new = cent.copy()
        for j in range(k):
            sel = lab == j
            if sel.any():
                new[j] = (pts[sel] * w[sel, None]).sum(0) / w[sel].sum()
        if np.allclose(new, cent, atol=1e-9):
            break
        cent = new
    return cent


def snap(cent, K):
    """1/K 刻みに丸め、重なったら少しずらして全分子で違う位置にする。"""
    used, out = set(), []
    for c in cent:
        v = tuple(int(max(-K, min(K, round(float(x) * K)))) for x in c)
        cands = [v] + [tuple(v[i] + (dd if i == a else 0) for i in range(len(v)))
                       for a in range(len(v)) for dd in (1, -1)]
        v = next((x for x in cands if x not in used and all(-K <= y <= K for y in x)), None)
        if v is None:
            raise SystemExit(f"目印 {c} の近くに空きがありません。分子の数か K を見直してください。")
        used.add(v)
        out.append(list(v))
    return out


def assign(questions, n_axes, k, K):
    pts, w = weighted_points(questions, n_axes)
    return sorted(snap(kmeans(pts, w, k), K))


def main():
    qd = load("questions.json")
    mols = load("molecules.json")
    shown = candidates(mols)   # 結果に出さない分子の目印は、相性の画面で使うので前のまま残す
    targets = assign(qd["questions"], len(qd["axes"]), len(shown), qd["scale"])
    # 割り当ては分子の並び順と代表点の並び順（辞書順）で決める。化学的な意味はない。
    for m, t in zip(shown, targets):
        m["axes"] = t
    text = ",\n".join(" " + json.dumps(m, ensure_ascii=False) for m in mols)
    (ROOT / "data" / "molecules.json").write_text("[\n" + text + "\n]\n", encoding="utf-8")
    print(f"{len(shown)} 分子の目印を更新しました")


if __name__ == "__main__":
    main()
