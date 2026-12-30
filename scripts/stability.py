"""答え直したときに、結果がどれくらい同じになるかを測る（シミュレーション）。

実際の人に2回答えてもらったデータではない。scripts/respondents.py のモデル（軸ごとの傾向 θ ＋ 毎回のゆらぎ）で、
同じ人（同じ θ）が2回答えたとして、次の数字を出す。
- 同じ分子: 1回目と2回目で、いちばん近い分子が同じだった人の割合
- 3位以内: 2回目の分子が、1回目の「1位〜3位」に入っていた人の割合
- 4軸の向き: 4つの軸の「どちら寄りか」が2回とも全部同じだった人の割合
- 傾向のずれ: 軸ごとの傾向（-1〜1）が、1回目と2回目で平均いくつ違ったか

2択（v2 のやり方）と5段階を、同じ人・同じゆらぎの大きさで比べる。人数は N、乱数の種は固定。

ゆらぎのうち、どれだけが「その人がその質問に持っている、いつも同じ好み」で、どれだけが「その日の気分」かは
わからない。そこで RHO（1回目と2回目のゆらぎの相関）を 0（全部その日の気分）・0.5・0.8 の3通りで出す。
RHO=0 だと、傾向がまんなかの人は同じ質問に2回続けて同じ側を答える確率が50%しかなく、実際よりかなり厳しい見積もりになる。

使い方: pip install numpy && python scripts/stability.py   （--json で数字だけを JSON で出す）
"""
import json
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import respondents  # noqa: E402
from assign_axes import assign  # noqa: E402
from diagnosis import candidates, counts, load, nearest  # noqa: E402

N = 100_000
SEED = 20261211


RHOS = (0.0, 0.5, 0.8)


def noise_pair(rng, shape, rho):
    """1回目と2回目のゆらぎ。どちらもロジスティック分布（モデルと同じ）で、正規分布に直したときの相関が rho。"""
    from math import sqrt
    a = rng.standard_normal(shape)
    b = rho * a + sqrt(1 - rho * rho) * rng.standard_normal(shape)

    def to_logistic(g):
        # 標準正規 → 一様 → ロジスティック
        from math import erf
        u = 0.5 * (1 + np.vectorize(erf)(g / sqrt(2)))
        u = np.clip(u, 1e-12, 1 - 1e-12)
        return np.log(u / (1 - u))
    return to_logistic(a), to_logistic(b)


def answer(noise, theta, V, levels, beta):
    """人数×質問の答えから、軸ごとの傾向（人数×軸）を返す。"""
    z = beta * theta @ V.T + noise
    if levels == 2:
        w = np.where(z > 0, 1.0, -1.0)
        top = 1.0
    else:
        w = (z > respondents.T_STRONG) * 1.0 + (z > respondents.T_WEAK) * 1.0 - (z < -respondents.T_WEAK) * 1.0 - (z < -respondents.T_STRONG) * 1.0
        top = 2.0
    c = np.abs(V).sum(0)
    return (w @ V) / (top * c)


def measure(questions, axes, levels, beta=respondents.BETA, rho=0.0, n=N, seed=SEED):
    V = np.array([q["a"][0][1] for q in questions], dtype=float)
    rng = np.random.default_rng(seed)
    theta = rng.uniform(-1, 1, size=(n, V.shape[1]))
    e1, e2 = noise_pair(rng, (n, V.shape[0]), rho)
    t1, t2 = answer(e1, theta, V, levels, beta), answer(e2, theta, V, levels, beta)
    o1, o2 = nearest(t1, axes)[0], nearest(t2, axes)[0]
    same = o1[:, 0] == o2[:, 0]
    top3 = (o1[:, :3] == o2[:, :1]).any(1)
    # 「どちら寄りか」は画面のタグと同じく、0 以上なら左側（pos）として数える
    sign = ((t1 >= 0) == (t2 >= 0)).all(1)
    return {
        "same_top1": round(float(same.mean()), 4),
        "retest_in_top3": round(float(top3.mean()), 4),
        "same_4_axis_labels": round(float(sign.mean()), 4),
        "mean_axis_shift": round(float(np.abs(t1 - t2).mean()), 4),
    }


def report():
    qd = load("questions.json")
    qs, n_axes, K = qd["questions"], len(qd["axes"]), qd["scale"]
    mols = candidates(load("molecules.json"))
    now = np.array([m["axes"] for m in mols]) / K
    v2d = json.loads((ROOT / "design" / "v2_axes.json").read_text(encoding="utf-8"))
    v2 = np.array(v2d["axes"]) / v2d["scale"]   # v2 の目印は 0.1 刻み（scale 10）で保存してある
    out = {"n_people": N, "n_questions": len(qs), "n_molecules": len(mols), "rows": []}

    def row(label, axes, levels, rho, beta=respondents.BETA):
        out["rows"].append({"label": label, "molecules": len(axes), "levels": levels, "rho": rho, "beta": beta,
                            **measure(qs, axes, levels, beta, rho)})

    five65 = now if len(mols) == len(v2) else np.array(assign(qs, n_axes, len(v2), K)) / K
    for rho in RHOS:
        row("2択・65分子（v2）", v2, 2, rho)
        # 分子の数が同じ条件でも比べられるよう、いまの質問・いまのモデルで65個ぶんの目印を置いたもの
        row("5段階・65分子", five65, 5, rho)
        if len(mols) != len(v2):
            row(f"5段階・{len(mols)}分子（いま）", now, 5, rho)
    return out


def main():
    out = report()
    if "--json" in sys.argv:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return
    print(f"{out['n_people']:,} 人が2回ずつ答えたとして（{out['n_questions']}問）")
    print("| ゆらぎの相関 RHO | 条件 | 同じ分子 | 3位以内 | 4軸の向きが全部同じ | 傾向のずれ（平均） |\n|---|---|---|---|---|---|")
    for r in out["rows"]:
        print(f"| {r['rho']} | {r['label']} | {r['same_top1']:.1%} | {r['retest_in_top3']:.1%} | {r['same_4_axis_labels']:.1%} | {r['mean_axis_shift']:.2f} |")


if __name__ == "__main__":
    main()
