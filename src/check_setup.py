"""
check_setup.py - Day1 動作確認スクリプト

目的:
  - 設定ファイル(rules.yaml / column_map.yaml)が正しく読めるか
  - サンプルCSVを文字コード自動判定で読み込めるか
を確認する。仕訳ロジック本体はDay3で実装する。
"""

import sys
from pathlib import Path

import chardet
import pandas as pd
import yaml

BASE = Path(__file__).resolve().parent.parent
RULES = BASE / "rules" / "rules.yaml"
COLMAP = BASE / "rules" / "column_map.yaml"
SAMPLES = BASE / "samples"


def detect_encoding(path: Path) -> str:
    """ファイルの文字コードを自動判定する(銀行CSVはShift-JISが多い)。"""
    raw = path.read_bytes()
    guess = chardet.detect(raw)
    return guess.get("encoding") or "utf-8"


def load_yaml(path: Path) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def main() -> int:
    print("=" * 50)
    print(" Day1 セットアップ確認")
    print("=" * 50)

    # 1. 設定ファイル読み込み
    rules = load_yaml(RULES)
    colmap = load_yaml(COLMAP)
    print(f"✅ 仕訳ルール: {len(rules['rules'])} 件 / 既定科目「{rules['default_account']}」")
    print(f"✅ 列マッピング: {len(colmap['formats'])} フォーマット対応")
    for key, fmt in colmap["formats"].items():
        print(f"     - {fmt['display_name']} ({key})")

    print("-" * 50)

    # 2. サンプルCSVを文字コード判定して読み込み
    csv_files = sorted(SAMPLES.glob("*.csv"))
    if not csv_files:
        print("⚠ サンプルCSVが見つかりません")
        return 1

    for csv_path in csv_files:
        enc = detect_encoding(csv_path)
        df = pd.read_csv(csv_path, encoding=enc)
        print(f"📄 {csv_path.name}")
        print(f"     文字コード判定: {enc}")
        print(f"     行数: {len(df)} 件 / 列: {list(df.columns)}")

    print("-" * 50)
    print("✅ Day1 完了: 環境・設定・サンプル読み込み すべてOK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
