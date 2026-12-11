"""通信なしで確かめるテスト。python -m unittest で実行する。"""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from chem import parse, side_total  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


ELEMENTS = load("elements.json")
MOLECULES = load("molecules.json")
REACTIONS = load("reactions.json")
SYMBOLS = {e["symbol"] for e in ELEMENTS}
IDS = {m["id"] for m in MOLECULES}


class ParserTest(unittest.TestCase):
    def test_parentheses(self):
        self.assertEqual(parse("Ca(HCO3)2"), {"Ca": 1, "H": 2, "C": 2, "O": 6})
        self.assertEqual(parse("CH3COONa"), {"C": 2, "H": 3, "O": 2, "Na": 1})

    def test_rejects_bad_input(self):
        for bad in ("h2o", "H2O)", "(H2O", "2H2O", "H2O!"):
            with self.assertRaises(ValueError):
                parse(bad)


class DataTest(unittest.TestCase):
    def test_unique_ids(self):
        self.assertEqual(len(IDS), len(MOLECULES))
        self.assertEqual(len({r["id"] for r in REACTIONS}), len(REACTIONS))

    def test_every_atom_is_a_listed_element(self):
        formulas = [m["formula"] for m in MOLECULES]
        formulas += [f for r in REACTIONS for side in ("lhs", "rhs") for _c, f, _n in r[side]]
        for f in formulas:
            self.assertLessEqual(set(parse(f)), SYMBOLS, f)

    def test_molecule_fields(self):
        for m in MOLECULES:
            self.assertTrue(m["src"].startswith("https://"), m["id"])
            self.assertTrue(m["fact"] and m["ja"] and m["en"], m["id"])
            self.assertEqual(len(m["axes"]), 4, m["id"])
            self.assertTrue(all(a in (-1, 0, 1) for a in m["axes"]), m["id"])

    def test_reactions_are_balanced(self):
        for r in REACTIONS:
            self.assertEqual(side_total(r["lhs"]), side_total(r["rhs"]), r["id"])

    def test_reaction_pairs_point_to_molecules(self):
        by_id = {m["id"]: m for m in MOLECULES}
        for r in REACTIONS:
            self.assertEqual(len(r["pair"]), 2, r["id"])
            lhs = {frozenset(parse(f).items()) for _c, f, _n in r["lhs"]}
            for mid in r["pair"] + ([r["needs"]] if "needs" in r else []):
                self.assertIn(mid, IDS, r["id"])
                self.assertIn(frozenset(parse(by_id[mid]["formula"]).items()), lhs, r["id"])
            self.assertTrue(r["src"].startswith("https://"), r["id"])

    def test_same_name_same_formula(self):
        seen = {}
        for m in MOLECULES:
            seen[m["en"]] = parse(m["formula"])
        for r in REACTIONS:
            for side in ("lhs", "rhs"):
                for _c, f, n in r[side]:
                    if n in seen:
                        self.assertEqual(seen[n], parse(f), f"{r['id']}: {n}")


if __name__ == "__main__":
    unittest.main()
