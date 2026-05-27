# circuit-registry 全体設計

- ステータス: ドラフト (2026-05-27)
- 関連 ADR: [ADR-0001](../adr/0001-curated-ssot-with-search-assist.md)
- 関連リポ: [`circuit-examples`](https://github.com/elm-inc/circuit-examples) (本 registry の正データを消費する試作リポ)

## 1. 目的とスコープ

ESPr Developer S3 / MAX98357A / Jetson Nano 等の部品・基板について、**実装時に取り違いが起きない正データ (pinout・電圧レベル・機能割り当て等) を一元管理**する。`circuit-examples` 等の試作はこの registry を参照して実装する。

スコープ:

- **含む**: 部品マスタの登録・検証・検索 (query)、外部ソースの検索アシスト、消費側へのバージョン提供
- **含まない**: 具体的な回路結線・ファーム実装 (= `circuit-examples` 側)。配線図 (wiring) も試作固有なので試作側が持ち、registry の part id を参照する

## 2. 中核となる考え方

**外部データソースの情報は「正データ」ではなく「検索・参照の対象」として扱う。**

```
[discover] 外部ソースを検索 → 候補データを提示
[verify]   人間が一次資料と突き合わせ、正しいか判断
[register] 正しいと判断したものを自分で作成し登録 (参照根拠 = provenance を記録)
[validate] スキーマ + lint で機械検証
[consume]  circuit-examples がバージョン固定で取得
```

→ registry のデータは **人手検証済みの curated SSOT**。外部を丸コピーしない (信頼性・ライセンス・drift 回避)。provenance は「コピー元」ではなく「判断の根拠にした参照先」として残す。

## 3. アーキテクチャ (5 層)

```
circuit-registry/
  schema/            # JSON Schema: part / pin の正規化モデル
  parts/             # 正データ (YAML, 1 部品 1 ファイル, 人手検証済み)
    espr-developer-s3.yaml
    max98357a.yaml
    jetson-nano.yaml
  connectors/        # 外部ソース検索アシスト (任意・再現性のため)
    kicad_search.py        # KiCad シンボルライブラリを検索しピン候補を提示
    datasheet_extract.py   # データシート PDF からピン表を抽出し提示
    vendor_fetch.py        # ベンダーページ (Switch Science/Adafruit 等) から pinout 取得
  scripts/
    validate.py            # JSON Schema + lint (重複 pin / 電圧不整合 / 必須 pin 欠落)
    query.py               # 型番・機能で引く検索 CLI
  docs/{adr,architecture,design}/
```

### 3.1 外部ソース検索層 (discovery)

外部の既存データを**検索して候補を提示**する。重要なのは、この層の多くは **Claude Code 自身が既存能力で実行できる**点 (新規インフラを最小化):

| ソース | 検索手段 | 提示物 |
|---|---|---|
| KiCad 公式ライブラリ | `kicad-symbols` を clone し symbol を grep/parse | ピン名・番号・電気種別の候補 |
| データシート PDF | URL 取得 → Read tool で PDF 読解 (ピン表/図) | ピン定義の候補 |
| ベンダーページ | WebFetch (Switch Science=ESPr, Adafruit/SparkFun=breakout) | ボード固有 pinout |

再現性が要るものだけ `connectors/` にスクリプト化 (skill 化も視野。既存方針「自動化は skill/hook/memory 優先」に整合)。

### 3.2 登録データ層 (curated SSOT)

1 部品 = 1 YAML。**人手検証済みのみ**を置く。スキーマ (案):

```yaml
id: max98357a
type: ic                 # ic | board | module
mpn: MAX98357AETE+
description: I2S 入力 モノラル Class-D アンプ
verified_at: 2026-05-27
references:              # 判断の根拠にした外部参照 (provenance, コピー元ではない)
  - source: datasheet
    url: https://www.analog.com/media/en/technical-documentation/data-sheets/MAX98357A-MAX98357B.pdf
    note: ピン表 p.6
  - source: kicad
    symbol: Amplifier_Audio:MAX98357A
pins:
  - name: BCLK
    number: 1
    function: i2s_bclk    # 機能タグで結線時の取り違いを防ぐ
    direction: in
    electrical: { level: 3v3 }
  # ...
packages: [ { name: TQFN-16, ... } ]
```

`function` タグ (i2s_bclk, i2s_lrclk, i2s_din, power_3v3, gnd ...) を設けることで、結線時に「役割」で接続でき番号取り違いを防ぐ。

### 3.3 検証層

`scripts/validate.py` を pre-commit / CI で実行。チェック項目:

- JSON Schema 適合 (必須フィールド、型、enum)
- 同一 part 内のピン番号重複
- 電圧レベルの整合 (例: 3v3 デバイスに 5v 直結の警告は wiring 側だが、part 単位では level 必須化)
- `references` が 1 件以上 (出典なき登録を禁止)

### 3.4 クエリ層 (検索 = 構造化 YAML + CLI)

`scripts/query.py` で型番・機能・タイプから引く。重 DB (SQLite FTS / InvenTree 等) は需要が出てから検討 (ADR-0001 で in-repo 方針確定)。

### 3.5 消費層

`circuit-examples` は registry を**バージョン固定**で取り込む。方式は別途決定 (候補):

- git submodule (バージョン固定が明示的、更新は意図的)
- リリース成果物 (parts を固めた tarball / 生成 JSON を release に添付)
- 必要 part のみコピー + 出典に registry の tag/commit を記録

→ 具体方式は consumption の ADR で決める (circuit-examples 側 ADR と対で)。

## 4. 登録フロー (実運用)

```
1. discover : connectors or Claude で対象部品を外部検索 → 候補ピン/スペック提示
2. verify   : 一次資料 (メーカーデータシート/回路図) と突き合わせて正否判断
3. register : parts/<id>.yaml を作成。references に根拠を記録
4. validate : scripts/validate.py (pre-commit) で機械検証
5. PR        : branch + PR でレビュー後マージ (main 確立後)
```

## 5. 技術スタック

- データ: YAML (parts), JSON Schema (検証)
- スクリプト: Python (uv, PEP 723 で shebang 一発実行)
- 検証: pre-commit + JSON Schema
- 検索アシスト: Claude Code (WebFetch / Read PDF / grep) + 任意の connectors

## 6. ロードマップ (案)

| マイルストーン | 内容 |
|---|---|
| **M1** スキーマ + 初期登録 | part スキーマ確定、validate/query CLI、最初の 3 部品 (ESPr Developer S3 / MAX98357A / Jetson Nano) を検索アシストで登録 |
| **M2** 検索アシスト整備 | kicad_search / datasheet_extract / vendor_fetch を connectors (or skill) 化し再現性を持たせる |
| **M3** 消費統合 | circuit-examples からのバージョン固定取り込み方式を確定し結線 |

## 7. 未決事項

- 消費方式 (submodule / release / copy) の最終決定
- connectors をスクリプトにするか Claude Code skill にするか
- wiring (結線) を試作側に置く前提の最終確認 (現状: registry は part のみ、wiring は circuit-examples)
