"""化学式を原子数に分解する（ライブラリなし）。"""
import re
from collections import Counter

_TOKEN = re.compile(r"([A-Z][a-z]?|\(|\)|\d+)")


def parse(formula):
    """'Ca(HCO3)2' -> Counter({'O': 6, 'H': 2, 'C': 2, 'Ca': 1})"""
    tokens = _TOKEN.findall(formula)
    if "".join(tokens) != formula:
        raise ValueError(f"読めない文字があります: {formula}")
    stack = [Counter()]
    i = 0
    while i < len(tokens):
        t = tokens[i]
        if t == "(":
            stack.append(Counter())
        elif t == ")":
            if len(stack) == 1:
                raise ValueError(f"かっこが合いません: {formula}")
            group = stack.pop()
            n = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                n = int(tokens[i + 1])
                i += 1
            for k, v in group.items():
                stack[-1][k] += v * n
        elif t.isdigit():
            raise ValueError(f"数字の位置がおかしいです: {formula}")
        else:
            n = 1
            if i + 1 < len(tokens) and tokens[i + 1].isdigit():
                n = int(tokens[i + 1])
                i += 1
            stack[-1][t] += n
        i += 1
    if len(stack) != 1:
        raise ValueError(f"かっこが合いません: {formula}")
    return stack[0]


def side_total(side):
    total = Counter()
    for coef, formula, _name in side:
        for k, v in parse(formula).items():
            total[k] += coef * v
    return total
