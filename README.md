# circuit-registry

部品・基板の正データ (pinout・電圧・機能割り当て) を一元管理する **人手検証済み curated SSOT**。
[`circuit-examples`](https://github.com/elm-inc/circuit-examples) 等の試作実装が参照する。

- 全体設計: [docs/design/0001-overview.md](docs/design/0001-overview.md)
- 中核判断: [docs/adr/0001-curated-ssot-with-search-assist.md](docs/adr/0001-curated-ssot-with-search-assist.md)

## 構成

```
schema/part.schema.json   # part の JSON Schema (正規化モデル)
parts/<id>.yaml           # 正データ (1 部品 1 ファイル)
scripts/validate.py       # schema + lint 検証 (pre-commit)
scripts/query.py          # 型番・機能で引く検索 CLI
docs/{adr,architecture,design}/
```

## 部品の追加フロー (ADR-0001)

外部ソースは「正データ」ではなく検索・参照の対象。以下の順で登録する。

1. **discover**: KiCad / データシート / ベンダーページを検索し候補データを得る
2. **verify**: 一次資料 (メーカーデータシート/回路図) と突き合わせ正否を判断
3. **register**: `parts/<id>.yaml` を作成。`references` に判断根拠を必須記載。検証完了後に `verified_at` を入れる
4. **validate**: `./scripts/validate.py` で機械検証 (PR レビューで人手検証)

## コマンド

```bash
./scripts/validate.py                 # parts/ 全件を検証
./scripts/query.py --function i2s_bclk # その機能を持つ部品
./scripts/query.py --id max98357a --pins
```

スクリプトは [PEP 723](https://peps.python.org/pep-0723/) インラインメタデータ付きで `uv` が依存を解決する (`uv` 必須)。
