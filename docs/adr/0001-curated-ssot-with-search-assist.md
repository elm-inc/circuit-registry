# ADR-0001: 外部ソースは検索アシストに留め、登録データは人手検証済み curated SSOT とする

## ステータス

採択 (2026-05-27)

## 文脈

`circuit-registry` は ESPr Developer S3 / MAX98357A / Jetson Nano 等の部品・基板の正データ (pinout・電圧・機能割り当て) を一元管理し、`circuit-examples` 等の試作が参照する正データ源となる ([circuit-examples ADR-0001](https://github.com/elm-inc/circuit-examples/blob/main/docs/adr/0001-scope-and-parts-master-separation.md))。

ネット上には KiCad ライブラリ・データシート・ベンダーページ等に既存データが多数あり再利用したい。しかし、**これら外部ソースの情報が必ずしも正データとは限らない** (版差異・誤記・breakout 基板での読み替え等)。外部を無検証で取り込むと、防ぎたい「取り違い」を registry が再生産してしまう。

## 決定

- **外部データソースは「正データ」ではなく「検索・参照の対象」として扱う**
- 登録フローを以下とする:
  1. **discover**: 外部ソース (KiCad / データシート / ベンダー) を検索し候補データを提示
  2. **verify**: 人間が一次資料と突き合わせて正否を判断
  3. **register**: 正しいと判断したものを**自分で作成して登録**。参照根拠 (provenance) を記録
  4. **validate**: スキーマ + lint で機械検証
- registry に置くデータは **人手検証済みの curated SSOT** のみとする
- `references` (判断の根拠にした外部参照) を**登録の必須フィールド**とする。出典なき登録を禁止する
- ストレージは **in-repo YAML + git** とし、外部 SaaS / 重 DB は採用しない (需要が出るまで)

## 理由

- **取り違い防止が目的**: 外部の誤り・版差異を素通しすると目的に反する。人手検証を必須にすることで registry を信頼できる SSOT に保つ
- **ライセンス・drift 回避**: 外部を丸コピーしないため再配布上の懸念が小さく、上流変更にも引きずられない。provenance は「コピー元」ではなく「根拠にした参照先」
- **既存能力の活用**: 検索アシストの多くは Claude Code (WebFetch / PDF 読解 / grep) で実現でき、新規インフラを最小化できる (「自動化は skill/hook/memory 優先」方針に整合)
- **in-repo 方針**: elm-inc 全体方針 (設計図・正データは in-repo) と [circuit-examples ADR-0001](https://github.com/elm-inc/circuit-examples/blob/main/docs/adr/0001-scope-and-parts-master-separation.md) に整合

## 検討した代替案

### 代替案 A: 外部ソースを自動取り込み・正規化 (auto-ingest)

- Pros: 登録の手間が小さい。大量部品に強い
- Cons: 外部の誤り・版差異をそのまま正データ化し取り違いを再生産。ライセンス・drift リスク
- 不採用理由: 「外部は必ずしも正データではない」という前提に反する

### 代替案 B: 参照のみ (型番 + URL だけ保持し pin はローカルに持たない)

- Pros: 重複ゼロ・ライセンス懸念ゼロ
- Cons: 自己完結せず、構造化もされないため実装時の取り違い防止効果が薄い。上流消失で壊れる
- 不採用理由: 取り違い防止という主目的を満たせない

### 代替案 C: 外部 SaaS / 重 DB (InvenTree 等)

- Pros: 既製の管理・検索機能
- Cons: vendor lock-in、AI 摩擦、特定 dev board 情報は載らない
- 不採用理由: in-repo 方針に反する。需要が出れば別 ADR で再評価

## 帰結

### Pros

- registry が人手検証済みの信頼できる SSOT になる
- ライセンス・drift リスクが小さい
- 検索アシストを Claude Code 既存能力で賄え、初期インフラが軽い

### Cons

- 登録に人手検証コストがかかる (大量部品には不向き → 当面は試作で使う部品に限定)
- 検証の品質が人間に依存する (references 必須化と lint で最低線を担保)

### 実機検証 / 将来の検討事項

- 消費側 (`circuit-examples`) への提供方式 (submodule / release / copy) は別 ADR で決定する
- connectors をスクリプト化するか Claude Code skill 化するかは M2 で判断する
- 部品数が増えて人手検証が律速になった場合、auto-ingest + 人手承認のハイブリッドを再検討する

### 関連 ADR

- [circuit-examples ADR-0001: スコープと部品マスタの分離](https://github.com/elm-inc/circuit-examples/blob/main/docs/adr/0001-scope-and-parts-master-separation.md)
- 全体設計: [docs/design/0001-overview.md](../design/0001-overview.md)
