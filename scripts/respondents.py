"""「実際の人の答え方」に近い、答え方の出やすさを計算するモデル。

どの答え方も同じ確率だとみなすと、どっちつかずの答え方（傾向が0に近い）が多すぎることになる。
実際の人は、軸ごとに一貫した傾向を持って答えることが多い。そこで次のモデルを使う（心理測定でいう段階反応モデルの形）。

- 人は軸ごとに傾向 θ（-1〜1）を持つ。どの軸も、THETAS の値のどれかを同じ割合で取る。
- 質問の「左の答え」の向きを v とすると、その人の気持ちは z = BETA·(v·θ) + ゆらぎ（ロジスティック分布）。
- 5段階の答えは z をしきい値で区切って決まる:
    z > T_STRONG … 左にとても近い / T_WEAK < z … やや近い / −T_WEAK〜T_WEAK … どちらともいえない / あとは右側
  2択のときは z > 0 なら左（v2 までのモデルと同じ式: 左を選ぶ確率 = 1 / (1 + exp(−BETA·v·θ))）。
  BETA=1.5 なら、傾向がはっきりした人（θ=±1）は1軸の質問で約82%、自分の傾向の側に答える。

BETA としきい値は実測ではなく仮定。scripts/stability.py が、仮定を変えたときの数字も出す。
乱数は使わず、すべての組み合わせを足し合わせるので、結果はいつも同じになる。
scripts/assign_axes.py（目印の配置）と tests/test_logic.py（偏りのテスト）から使う。
"""
import itertools
import math

THETAS = tuple(i / 4 for i in range(-4, 5))   # -1, -0.75, …, 1 の9段階
BETA = 1.5
T_WEAK, T_STRONG = 0.5, 2.0
WEIGHTS = (2, 1, 0, -1, -2)                    # logic.js と同じ


def _sig(x):
    return 1 / (1 + math.exp(-x))


def answer_probs(z):
    """気持ち z（ゆらぎを足す前）のとき、5段階の答え 0〜4 それぞれを選ぶ確率。"""
    cuts = (_sig(z - T_STRONG), _sig(z - T_WEAK), _sig(z + T_WEAK), _sig(z + T_STRONG))
    return (cuts[0], cuts[1] - cuts[0], cuts[2] - cuts[1], cuts[3] - cuts[2], 1 - cuts[3])


def components(questions, n_axes):
    """同じ質問で一緒に動く軸をまとめる（別のまとまりの軸どうしは、モデルの上では独立）。"""
    parent = list(range(n_axes))

    def find(a):
        while parent[a] != a:
            a = parent[a]
        return a

    for q in questions:
        used = [i for i, x in enumerate(q["a"][0][1]) if x]
        for i in used[1:]:
            parent[find(i)] = find(used[0])
    groups = {}
    for a in range(n_axes):
        groups.setdefault(find(a), []).append(a)
    return sorted(groups.values())


def _component_weights(questions, axes):
    """軸のまとまり1つについて、{その軸たちの合計の組: 出やすさ}。"""
    qs = [q["a"][0][1] for q in questions if any(q["a"][0][1][a] for a in axes)]
    total = {}
    combos = list(itertools.product(THETAS, repeat=len(axes)))
    for th in combos:
        dist = {(0,) * len(axes): 1.0}
        for v in qs:
            probs = answer_probs(BETA * sum(v[a] * t for a, t in zip(axes, th)))
            nxt = {}
            for state, p in dist.items():
                for w, pw in zip(WEIGHTS, probs):
                    s = tuple(x + w * v[a] for x, a in zip(state, axes))
                    nxt[s] = nxt.get(s, 0.0) + p * pw
            dist = nxt
        for s, p in dist.items():
            total[s] = total.get(s, 0.0) + p / len(combos)
    return total


def state_weights(questions, n_axes):
    """{軸ごとの合計（sum）の組: その合計になる人の割合}。合計は1。

    5^質問数 通りの答え方を全部は数えられないので、結果を決める「軸ごとの合計」ごとにまとめて数える
    （同じ合計なら、近い分子の順位は同じ。まったく同じ距離の分子があるときだけ、答えの並びで順が変わる）。
    """
    parts = [(axes, _component_weights(questions, axes)) for axes in components(questions, n_axes)]
    out = {(): 1.0}
    order = []
    for axes, weights in parts:
        order += axes
        out = {s + t: p * w for s, p in out.items() for t, w in weights.items()}
    back = [order.index(a) for a in range(n_axes)]
    return {tuple(s[i] for i in back): p for s, p in out.items()}
