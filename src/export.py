"""
export.py - Day4 会計ソフト形式 出力モジュール

仕訳済みデータ(classify.pyの出力)を、各会計ソフトが取り込める
CSV形式で書き出す。レシートOCRのfreee出力と列構成を統一している。

対応形式:
  freee : 発生日, 勘定科目, 金額, 税区分, 品目, メモタグ, 取引先
  mf    : 取引日, 借方勘定科目, 借方金額, 摘要         (MFクラウド簡易形式)
  yayoi : 日付, 勘定科目, 金額, 摘要                  (弥生 振替形式の簡易版)

銀行明細には税区分の情報がないため、freeeの税区分は既定値「対象外」を入れる。
(利用者が会計ソフト側で必要に応じて修正できる)
"""

import csv
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OUTPUT_DIR = BASE / "output"


def _tax_default(flow: str) -> str:
    """銀行明細は税区分が不明なため既定値を返す。"""
    # 入金(売上)は課税売上、出金はいったん対象外(後で利用者が調整)
    return "課税売上10%" if flow == "in" else "対象外"


def export_freee(df, path: Path):
    """レシートOCRと同一の列構成で出力。"""
    headers = ["発生日", "勘定科目", "金額", "税区分", "品目", "メモタグ", "取引先"]
    with open(path, "w", encoding="cp932", newline="", errors="replace") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for _, r in df.iterrows():
            w.writerow([
                r["date"],
                r["account"],
                r["amount"],
                _tax_default(r["flow"]),
                r["desc"],            # 品目に摘要を入れる
                r.get("source", ""),  # メモタグに「楽天銀行」等
                "",                   # 取引先は空(利用者が補完)
            ])


def export_mf(df, path: Path):
    """MFクラウド向け簡易形式。"""
    headers = ["取引日", "借方勘定科目", "借方金額", "摘要"]
    with open(path, "w", encoding="cp932", newline="", errors="replace") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for _, r in df.iterrows():
            w.writerow([r["date"], r["account"], r["amount"], r["desc"]])


def export_yayoi(df, path: Path):
    """弥生向け簡易形式。"""
    headers = ["日付", "勘定科目", "金額", "摘要"]
    with open(path, "w", encoding="cp932", newline="", errors="replace") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for _, r in df.iterrows():
            w.writerow([r["date"], r["account"], r["amount"], r["desc"]])


EXPORTERS = {
    "freee": ("journal_freee.csv", export_freee),
    "mf": ("journal_mf.csv", export_mf),
    "yayoi": ("journal_yayoi.csv", export_yayoi),
}


def export_all(df, output_dir: Path = OUTPUT_DIR) -> list[Path]:
    output_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for key, (filename, func) in EXPORTERS.items():
        path = output_dir / filename
        func(df, path)
        written.append(path)
    return written


if __name__ == "__main__":
    import pandas as pd
    from normalize import load_column_map, normalize
    from classify import load_rules, classify_dataframe

    rules = load_rules()
    colmap = load_column_map()
    samples = BASE / "samples"

    targets = [
        ("sample_rakuten_bank.csv", "rakuten_bank"),
        ("sample_rakuten_card.csv", "rakuten_card"),
    ]
    frames = []
    for filename, fmt_key in targets:
        path = samples / filename
        if path.exists():
            frames.append(normalize(path, fmt_key, colmap))
    combined = pd.concat(frames, ignore_index=True)
    result = classify_dataframe(combined, rules)

    print("=" * 60)
    print(" Day4 会計ソフト形式 出力テスト")
    print("=" * 60)

    written = export_all(result)
    for path in written:
        # 出力結果の先頭2行を確認表示
        with open(path, encoding="cp932") as f:
            lines = f.read().splitlines()
        print(f"\n✅ {path.name}  ({len(result)} 件)")
        print(f"   ヘッダー: {lines[0]}")
        print(f"   先頭行  : {lines[1]}")

    print("\n" + "-" * 60)
    print(f"✅ Day4 完了: freee/MF/弥生 の3形式を出力しました")
    print(f"   出力先: {OUTPUT_DIR}")
