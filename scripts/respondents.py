"""「実際の人の答え方」に近い、答え方ごとの出やすさ（重み）を計算する。

どの答え方も同じ確率だとみなすと、どっちつかずの答え方（傾向が0に近い）が多すぎることになる。
実際の人は、軸ごとに一貫した傾向を持って答えることが多い。そこで次のモデルを使う。

- 人は軸ごとに傾向 θ（-1〜1、下の LEVELS の4段階）を持つ。どの組み合わせも同じ割合でいる。
- 各質問で1つ目の答え（ベクトル v）を選ぶ確率は 1 / (1 + exp(-BETA · v·θ))。
  BETA=1.5 なら、傾向がはっきりした人（θ=±1）は1軸の質問で約82%、自分の傾向どおりに答える。

乱数は使わず、すべての組み合わせを足し合わせるので、結果はいつも同じになる。
scripts/assign_axes.py（目印の配置）と tests/test_logic.py（偏りのテスト）から使う。
"""
import itertools
import math

LEVELS = (-1.0, -1 / 3, 1 / 3, 1.0)
BETA = 1.5


def pattern_weights(questions, n_axes):
    """答え方の番号（1問目がいちばん上の桁、0=1つ目の答え）ごとの出やすさ。合計は1。"""
    total = [0.0] * (1 << len(questions))
    thetas = list(itertools.product(LEVELS, repeat=n_axes))
    for th in thetas:
        probs = [1.0]
        for q in questions:
            z = sum(a * t for a, t in zip(q["a"][0][1], th))
            p0 = 1 / (1 + math.exp(-BETA * z))
            probs = [x * p for x in probs for p in (p0, 1 - p0)]
        total = [a + b for a, b in zip(total, probs)]
    n = len(thetas)
    return [w / n for w in total]


def pattern_tendency(questions, n_axes, idx):
    """答え方の番号から、軸ごとの傾向（平均）を求める。"""
    n = len(questions)
    s, c = [0] * n_axes, [0] * n_axes
    for i, q in enumerate(questions):
        p = (idx >> (n - 1 - i)) & 1
        for a, x in enumerate(q["a"][p][1]):
            if x:
                s[a] += x
                c[a] += 1
    return tuple(si / ci if ci else 0.0 for si, ci in zip(s, c))
