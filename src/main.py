"""
main.py - 銀行・クレカ明細 仕訳CSV自動化ツール (メイン実行)

samples/ 内の明細CSVを読み込み、正規化 → 自動仕訳 → 会計ソフト形式で出力
までを一気に実行する。

使い方:
    python src/main.py
    python src/main.py --format freee     # freeeだけ出力
    python src/main.py --input ./samples  # 入力フォルダ指定

入力ファイル名にフォーマットのキーを含めると自動認識する:
    sample_rakuten_bank.csv  → rakuten_bank
    *_card / *card*          → rakuten_card 等
判定できないものは generic(汎用) として処理を試みる。
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

from normalize import load_column_map, normalize, detect_encoding
from classify import load_rules, classify_dataframe
from export import EXPORTERS, export_all

BASE = Path(__file__).resolve().parent.parent
DEFAULT_INPUT = BASE / "samples"
DEFAULT_OUTPUT = BASE / "output"


def guess_format(filename: str, colmap: dict) -> str:
    """ファイル名からフォーマットキーを推定する。"""
    name = filename.lower()
    # 明示的なキー一致を優先
    for key in colmap:
        if key.lower() in name:
            return key
    # ざっくりキーワードで推定
    if "card" in name or "カード" in name:
        return "rakuten_card"
    if "bank" in name or "銀行" in name:
        return "rakuten_bank"
    return "generic"


def main() -> int:
    parser = argparse.ArgumentParser(description="銀行・クレカ明細 仕訳CSV自動化ツール")
    parser.add_argument("--input", default=str(DEFAULT_INPUT), help="入力フォルダ")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="出力フォルダ")
    parser.add_argument("--format", default="all",
                        choices=["all", "freee", "mf", "yayoi"], help="出力形式")
    args = parser.parse_args()

    input_dir = Path(args.input)
    output_dir = Path(args.output)

    rules = load_rules()
    colmap = load_column_map()

    # 出力ファイル(journal_*.csv)を誤って入力に含めないよう除外する。
    # これにより、出力先と入力先が同じフォルダでも二重取り込みを防ぐ。
    output_names = {fname for fname, _ in EXPORTERS.values()}
    csv_files = [
        p for p in sorted(input_dir.glob("*.csv"))
        if p.name not in output_names and not p.name.startswith("journal_")
    ]
    if not csv_files:
        print(f"⚠ 入力フォルダに処理対象のCSVがありません: {input_dir}")
        return 1

    print("=" * 64)
    print(" 銀行・クレカ明細 仕訳CSV自動化ツール")
    print("=" * 64)
    print(f"📂 入力フォルダ: {input_dir}")
    print(f"📁 出力フォルダ: {output_dir}")
    print(f"📋 出力形式    : {args.format}")
    print("-" * 64)

    frames = []
    for csv_path in csv_files:
        fmt_key = guess_format(csv_path.name, colmap)
        enc = detect_encoding(csv_path)
        try:
            df = normalize(csv_path, fmt_key, colmap)
        except Exception as e:
            print(f"⚠ {csv_path.name}: 処理スキップ ({e})")
            continue
        frames.append(df)
        print(f"📄 {csv_path.name}")
        print(f"     形式判定: {colmap[fmt_key]['display_name']} / 文字コード: {enc}")
        print(f"     取込件数: {len(df)} 件")

    if not frames:
        print("⚠ 処理できるデータがありませんでした")
        return 1

    combined = pd.concat(frames, ignore_index=True)
    result = classify_dataframe(combined, rules)

    # ---- 仕訳サマリー ----
    total = len(result)
    unclassified = result[result["account"] == rules["default_account"]]
    classified_n = total - len(unclassified)

    print("-" * 64)
    print(f"🧮 仕訳結果: {classified_n}/{total} 件 自動分類 "
          f"(未分類 {len(unclassified)} 件)")

    # 勘定科目ごとの集計
    print("\n【勘定科目별 集計】".replace("별", "別"))
    summary = (result.groupby("account")["amount"].agg(["count", "sum"])
               .sort_values("sum", ascending=False))
    for account, row in summary.iterrows():
        print(f"   {account:<8} {int(row['count']):>2}件  ¥{int(row['sum']):>9,}")

    # ---- 未分類レポート(実務で重要) ----
    if len(unclassified) > 0:
        print("\n⚠ 未分類の取引(確認・辞書追加をおすすめします):")
        for _, r in unclassified.iterrows():
            print(f"   {r['date']} | ¥{r['amount']:>7,} | {r['desc']}")
        print("   → rules/rules.yaml にキーワードを追加すると次回から自動分類されます")

    # ---- 出力 ----
    print("\n" + "-" * 64)
    output_dir.mkdir(parents=True, exist_ok=True)
    if args.format == "all":
        written = export_all(result, output_dir)
    else:
        filename, func = EXPORTERS[args.format]
        path = output_dir / filename
        func(result, path)
        written = [path]

    for path in written:
        print(f"✅ 出力: {path}")

    print("\n🎉 完了しました")
    return 0


if __name__ == "__main__":
    sys.exit(main())
