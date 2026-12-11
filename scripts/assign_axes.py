"""分子に付ける「診断用の目印」（4軸の位置）を決め直す。

目印は分子の化学的な性質とは関係なく、診断の結果がなるべく偏らないように置く。
全 2^質問数 通りの答え方の傾向を点とし、「実際の人の答え方」に近い重み（respondents.py）を
つけて、重みつき k-means（ロイド法）で分子の数だけ代表点を求め、0.1 刻みに丸めて各分子に割り当てる。
乱数は使わないので、何度実行しても同じ結果になる。

使い方: python scripts/assign_axes.py   （data/molecules.json の axes を書き換える）
"""
import json
import pathlib
import sys
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from respondents import pattern_weights, pattern_tendency  # noqa: E402
K = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))["scale"]  # axes は -K〜K の整数（傾向 × K）


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def tendencies(questions, n_axes):
    """答え方ごとの傾向（軸ごとの平均）を、その答え方の出やすさで重みをつけた点として数える。"""
    pts = Counter()
    for idx, w in enumerate(pattern_weights(questions, n_axes)):
        pts[pattern_tendency(questions, n_axes, idx)] += w
    return pts


def d2(a, b):
    return sum((x - y) ** 2 for x, y in zip(a, b))


def kmeans(pts, k, rounds=200):
    items = sorted(pts.items())
    # 初期値：重みの大きい順ではなく、点を順に k 個おきに取る（決定的）
    step = max(1, len(items) // k)
    cent = [list(items[(i * step) % len(items)][0]) for i in range(k)]
    for _ in range(rounds):
        acc = [[0.0] * len(cent[0]) for _ in cent]
        w = [0.0] * k
        for p, n in items:
            j = min(range(k), key=lambda c: (d2(p, cent[c]), c))
            w[j] += n
            for i, x in enumerate(p):
                acc[j][i] += x * n
        new = [[a / w[j] for a in acc[j]] if w[j] else cent[j] for j in range(k)]
        if new == cent:
            break
        cent = new
    return cent


def snap(cent):
    """0.1 刻みに丸め、重なったら少しずらして全分子で違う位置にする。"""
    used, out = set(), []
    for c in cent:
        v = tuple(max(-K, min(K, round(x * K))) for x in c)
        cands = [v] + [tuple(v[i] + (dd if i == a else 0) for i in range(len(v)))
                       for a in range(len(v)) for dd in (1, -1)]
        v = next((x for x in cands if x not in used and all(-K <= y <= K for y in x)), None)
        if v is None:
            raise SystemExit(f"目印 {c} の近くに空きがありません。分子の数か K を見直してください。")
        used.add(v)
        out.append(list(v))
    return out


def main():
    qd = load("questions.json")
    mols = load("molecules.json")
    pts = tendencies(qd["questions"], len(qd["axes"]))
    targets = snap(kmeans(pts, len(mols)))
    # 割り当ては分子の並び順と代表点の並び順（辞書順）で決める。化学的な意味はない。
    targets.sort()
    for m, t in zip(mols, targets):
        m["axes"] = t
    text = ",\n".join(" " + json.dumps(m, ensure_ascii=False) for m in mols)
    (ROOT / "data" / "molecules.json").write_text("[\n" + text + "\n]\n", encoding="utf-8")
    print(f"{len(mols)} 分子の目印を更新しました")


if __name__ == "__main__":
    main()
