"""分子の構造の絵（img/mol/<id>.svg）を描く。

PubChem の画像は使わず、data/molecules.json の smiles（PubChem の値）から RDKit で自前に描く。
文字も線として描くので、見る人の端末のフォントに関係なく同じ絵になる。
乱数は使わないので、同じ RDKit の版なら何度描いても同じファイルになる。

使い方: pip install rdkit && python scripts/make_structures.py   （--check で、絵が足りない分子がないかだけ見る）
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "img" / "mol"
W, H = 360, 240


def draw(smiles):
    from rdkit import Chem
    from rdkit.Chem import rdDepictor
    from rdkit.Chem.Draw import rdMolDraw2D

    if smiles == "[HH]":
        # 水素分子。PubChem の書き方のままだと「HH」と1つの文字のように描かれるので、H−H と線でつないで描く
        params = Chem.SmilesParserParams()
        params.removeHs = False
        mol = Chem.MolFromSmiles("[H][H]", params)
    else:
        mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"SMILES を読めません: {smiles}")
    rdDepictor.SetPreferCoordGen(False)
    rdDepictor.Compute2DCoords(mol)
    d = rdMolDraw2D.MolDraw2DSVG(W, H)
    o = d.drawOptions()
    o.clearBackground = False          # 背景は塗らない（ページ側の白い台紙に載せる）
    o.bondLineWidth = 2
    o.padding = 0.08
    # 小さい分子ほど大きく描く（図鑑の小さな絵でも「Na+ Cl-」などが読めるように）。
    # 大きい分子は、線の長さを決めずに枠いっぱいに収める。
    n = mol.GetNumAtoms()
    bond, font = (70, 34) if n <= 2 else (58, 26) if n <= 5 else (44, 18) if n <= 9 else (34, 14)
    o.fixedBondLength = bond
    o.minFontSize = font
    o.maxFontSize = max(font, 26)
    rdMolDraw2D.PrepareAndDrawMolecule(d, mol)
    d.FinishDrawing()
    return tidy(d.GetDrawingText())


def tidy(svg):
    """RDKit の出力から、要らない宣言と余分な小数を取って小さくする。"""
    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!--.*?-->\s*", "", svg, flags=re.S)
    svg = re.sub(r"\s*xmlns:(rdkit|xlink)='[^']*'", "", svg)
    svg = re.sub(r"\s*xml:space='preserve'", "", svg)
    svg = re.sub(r"\s*baseProfile='full'", "", svg)
    svg = re.sub(r"(\d+\.\d)\d+", r"\1", svg)
    svg = re.sub(r"\s*class='(bond|atom)-\d+( atom-\d+)*'", "", svg)
    svg = re.sub(r"\n(?=[A-Z] |' )", " ", svg).replace(" ' ", "' ")   # パスの中の改行をなくす
    svg = re.sub(r"\s*\n\s*", "\n", svg).strip() + "\n"
    return svg.replace("<svg ", "<svg role='img' ", 1)


def main():
    mols = json.loads((ROOT / "data" / "molecules.json").read_text(encoding="utf-8"))
    if "--check" in sys.argv:
        missing = [m["id"] for m in mols if not (OUT / f"{m['id']}.svg").exists()]
        if missing:
            sys.exit(f"構造の絵がありません: {missing}")
        print(f"{len(mols)} 分子ぶんの構造の絵があります")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    keep = set()
    for m in mols:
        p = OUT / f"{m['id']}.svg"
        p.write_text(draw(m["smiles"]), encoding="utf-8")
        keep.add(p.name)
    for p in OUT.glob("*.svg"):
        if p.name not in keep:
            p.unlink()
    print(f"{len(keep)} 個の絵を {OUT.relative_to(ROOT)}/ に書きました")


if __name__ == "__main__":
    main()
