# Yoshinani（よしなに）

> **Tell it what. Leave the how.**
> 「作りたいものを伝える。あとは、よしなに。」

[English README](./README.md)

**Yoshinani** は、[Google Antigravity](https://antigravity.google) 向けのオープンソースプラグインです。目的や重要な制約を伝えるだけで、未確定の仕様や技術判断を合理的に補い、計画・実装・検証・修正、さらにプロジェクト固有の知見整理まで自律的に進める開発ワークフローを提供します。

---

## Yoshinani とは

- **Antigravity 標準機能の上に構築された開発ワークフロープラグイン**です（**Plugins** / **Agent Skills** / **Custom Agents** / **Dynamic Workflows (`run_workflow`)** を組み合わせています）。
- 単なる承認省略モードや、すべての作業に画一的な重い手順を押し付けるパイプラインではありません。
- **独自サーバー・常駐プロセス・DB・追加 API キーは一切不要**です。

### Antigravity 標準機能との関係

Yoshinani は Antigravity の既存機能を再実装せず、そのまま活用します。

| Antigravity 標準機能 | Yoshinani での役割 |
| :--- | :--- |
| **Plugins (`plugin.json`)** | スキル・カスタムエージェント・補助スクリプトを単一の導入単位としてパッケージ化します。 |
| **Agent Skills (`skills/`)** | 明示コマンド `/yoshinani`・`/yoshinani-reflect` を提供しつつ、自然言語からの段階的開示（Progressive Disclosure）による起動を可能にします。 |
| **Custom Agents (`agents/`)** | 司令役 `yoshinani`、実装・修復の `yoshinani-implementer`、独立検証の `yoshinani-verifier`、読み取り専用の `yoshinani-reviewer` を提供します。 |
| **Dynamic Workflows (`run_workflow`)** | 複雑・高リスクなタスク向けに、実装 → 検証 → 独立レビュー → 有界修復を回す軽量スクリプト `dev_loop.py` を実行します。 |
| **権限管理・サンドボックス** | Antigravity の権限設定やターミナルサンドボックスをそのまま尊重し、回避しません。 |

---

## 4つの柱

1. **Self-directed（自律判断）** — 目的・制約・既存コードを理解し、軽微な未確定事項は既存方針に沿った変更容易性の高い選択で補完します。些細な確認で作業を止めず、重要な境界（制約変更、課金、機密公開など）のみを厳格に守ります。
2. **Self-executing（自律実行）** — タスクの規模とリスクに応じて深度（**Light** / **Standard** / **Deep**）を調整します。必要に応じてサブエージェントや Dynamic Workflow を使い分け、計画消化ではなく「動く成果物の完成」を目指します。
3. **Self-verifying（自律検証）** — 実装者の自己申告だけで完了としません。変更内容に適した検証（テスト・静的解析・ビルド・動作確認・独立レビュー）を選択し、同じ失敗を繰り返さず原因分析や方針転換を行います。解決不能な問題が残る場合は、未完了・ブロックとして正直に報告します。
4. **Self-improving（自律改善）** — 既存のコード・`AGENTS.md`・ドキュメント・蓄積知識を必要最小限に探索して活用し、タスク終了後に振り返りを行って、将来の開発に本当に有益なプロジェクト固有の知見だけを選択的に蓄積・更新・整理します。

---

## 導入方法

### GitHub から導入

```bash
agy plugin install https://github.com/sigsigsigma/yoshinani
```

### ローカルクローンから導入

```bash
git clone https://github.com/sigsigsigma/yoshinani.git
agy plugin install ./yoshinani
```

### 導入確認

```bash
agy plugin list
agy agents
```

対象プロジェクトの `.agents/plugins/yoshinani/` に配置するワークスペーススコープの導入は、対話機能専用です。Deep Dynamic Workflow には信頼済みユーザースコープへの導入が必要です。

### 更新方法

現行の Antigravity CLI には `agy plugin update` サブコマンドがないため、最新ソースから再インストールして更新します。

```bash
# GitHub から導入した場合
agy plugin install https://github.com/sigsigsigma/yoshinani

# ローカルクローンから導入した場合
git -C ./yoshinani pull
agy plugin install ./yoshinani
```

既存プラグインの上書きでエラーになる場合は、`agy plugin uninstall yoshinani` 実行後に再度 `install` してください。**プロジェクト知識（`<project>/.agents/yoshinani/knowledge.md`）はプラグイン本体と分離されているため、更新・再インストールで失われません。**

### アンインストール / 無効化

```bash
# アンインストール
agy plugin uninstall yoshinani

# ファイルを残したまま一時無効化
agy plugin disable yoshinani
```

Antigravity App の場合は、**Customizations > Installed** からも有効化・無効化・アンインストールが可能です。

---

## 使い方

### 1. 自然言語での依頼

プラグインを有効にした状態で、普段どおり Antigravity に依頼します。

- 「この画面に検索・フィルタ機能を追加したい。細かい仕様やUIはよしなに」
- 「このIssueを実装して。未確定事項は自分で判断して進めて」
- 「この機能をいい感じに改善しといて」
- 「あとは任せるので、完成まで自走して」
- *"Add search and filtering to this view — leave the UI and edge-case details to you."*
- *"Implement this issue end-to-end and verify everything autonomously."*

単なる質問、仕様説明、設計相談、レビューのみの依頼からは不用意に起動しないよう制御しています。

> **自然言語による自動起動についての注意:** 自然言語からの起動は、Antigravity のスキル機構による確率的なマッチング（`skills/yoshinani/SKILL.md` の `description` 判定）に依存します。多くの委任依頼では自然に起動しますが、100% 決定的に保証されるものではありません。確実に起動したい場合は、以下の明示的な起動方法を使用してください。

### 2. 明示的な起動

- **スラッシュコマンド（CLI / App / IDE 共通）:**
  ```text
  /yoshinani このリポジトリに CSV を検証付きで JSON 変換する CLI を実装して
  ```
- **司令役エージェントを直接指定（CLI / App のエージェント切替）:**
  ```bash
  agy --agent yoshinani
  ```
- **振り返り・知識整理のみを明示実行:**
  ```text
  /yoshinani-reflect
  ```

### 3. Dynamic Workflow とクォータ停止

Deep の作業は Yoshinani スキルから Antigravity ネイティブの `run_workflow` を使います。信頼できるユーザースコープにプラグインを導入し、Linux のワークスペースを一つ開いてください。起動前に端末サンドボックスが利用可能で有効であることを確認し、サンドボックス外のコマンドを許可しないでください。アカウントに **Use AI Credits** がある場合は `/config` でオフにし、課金方式も確認してください。Yoshinani は親セッションのアカウントと権限設定に従います。

- **Implementer** は実装および修正可能な不具合の修復を担当します。
- **Verifier** はテスト、Lint、ビルド等を独立して選び、Antigravity のサンドボックス内端末ツールで実行を試みます。権限拒否や検証不能では停止します。
- **Reviewer／Analyzer** はファイルの読み取りと構造化出力を使い、現在の成果物と検証証跡を評価し、反復する失敗の原因を分析します。

`reported_passed` は独立した Verifier の報告です。ワークフロー API からスクリプトへ子エージェントの実行証跡は提供されません。実行を直接確認するには `/tasks` で Verifier のコマンド履歴を確認してください。未実施は `not_run` です。通常の Markdown／reStructuredText 文書だけの変更では、Reviewer が理由を示して承認すれば `completed_review_only` として完了できます。コードやエージェント指示の変更にはコマンド検証が必要です。

Antigravity から判別可能なクォータエラーを受け取ると `paused_quota` で停止します。修復回数を維持し、`.agents/yoshinani/runs/` に診断記録の保存を試みます。自動待機・再試行は行いません。回復後、元の依頼で新しいワークフローを起動し、途中成果も確認させてください。回復時刻は Antigravity 側で確認してください。Antigravity がエラーを通知する前にスクリプトを終了した場合、診断記録は残らないことがあります。

v0.1.0 はネイティブプラグインを対象とします。スタンドアロンのヘッドレスランナー、外部からの再開・クォータ監視は将来版に延期します。

### 4. 言語指定ガイド

既定では、Yoshinani は依頼文の言語（日本語・英語など）に合わせて応答し、コミットメッセージ・PR 説明・ドキュメント・コードコメント等はリポジトリの既存慣習または依頼文の言語に合わせます。

成果物ごとに言語を明示したい場合（例：コミットメッセージや PR 説明は日本語、コードコメントは英語など）は、以下のいずれかの方法で指定できます。

1. **依頼プロンプトで都度指定する（単発）:**
   ```text
   /yoshinani 先ほど相談した Issue を実装して。コミットメッセージと PR の説明は日本語、コードコメントは英語にしてください。
   ```
2. **`AGENTS.md` にリポジトリ共通方針として書く（チーム開発におすすめ）:**
   ```markdown
   ## 言語方針
   - 会話・コミットメッセージ・PR タイトル／本文: 日本語
   - コード内の識別子・コメント: 英語
   - ドキュメント: 英語（README.md）と日本語（README.ja.md）
   ```
3. **Yoshinani に一度だけ伝えてプロジェクト知識として記憶させる:**
   「このプロジェクトではコミットメッセージと PR 説明は基本日本語にして」と明示して依頼すると、Yoshinani がその方針に従い、次回以降も参照できるよう `.agents/yoshinani/knowledge.md` に `Confirmed` エントリとして記録します。

---

## 知識の保存場所と取り扱い

Yoshinani 本体には特定言語・フレームワーク向けの知識パックを同梱しません。代わりに、各プロジェクトで知識が育つプロセスを提供します。

- **保存場所**: `<プロジェクトルート>/.agents/yoshinani/knowledge.md`
  - Git リポジトリ内であればリポジトリルート、非 Git フォルダであればワークスペース直下に自動解決されます。
  - プラグインディレクトリ（`~/.gemini/config/plugins/yoshinani/`）とは完全に分離されるため、プラグイン更新で失われず、他プロジェクトと混在もしません。
  - 人間がそのまま読んで編集できる簡潔な Markdown 形式です。`knowledge.py` は管理ブロック（`<!-- id: ... -->`）単位で非破壊的にインプレース更新を行うため、人間が追記した自由記述・独自セクション・通常見出しを保持し、シンボリックリンクや破損したコードフェンスを検知した場合は安全のため更新を見送ります。チーム共有のためコミットすることも、`.gitignore` して個人ローカルに保つこともできます。
- **遅延作成（不要ファイルを作らない）**: 保存すべき有益な知見がない場合は、ディレクトリもファイルも一切作成しません。
- **根拠の明確な区別**:
  - **Confirmed**: ユーザーが明示した製品価値・制約、または検証済みのプロジェクト固有事実。
  - **Observed (Tentative)**: 既存コードからの推測や一時的な判断。恒久的なルールとして固定化しません。
- **本タスクとの成否分離**: 知識整理は成功時だけでなく、未完了・失敗時にも再利用価値があれば実行します。また、知識の保存に失敗しても、正常完了した開発タスクを失敗扱いにはしません。
- **既存知識源の優先**: `AGENTS.md`・`GEMINI.md`・`.agents/rules/`・ドキュメント・既存コードをそのまま活用し、独自形式への変換を求めません。

---

## 権限・利用枠・セキュリティ上の注意

脆弱性の非公開報告については、[セキュリティポリシー](./SECURITY.md#脆弱性の報告)を参照してください。

- **自律判断の対象外**: 以下の操作はユーザーから明示承認を得ない限り実行しません。
  - ユーザーが明示した制約の無断変更
  - 有料サービスの契約や追加課金の承認
  - 機密情報の外部公開やリポジトリの Public 化
  - 許可されていない本番環境へのデプロイ
  - 不可逆かつ重大なデータ削除
  - 実行環境の権限境界やサンドボックスの回避
  - ユーザーの未コミット変更の破棄
- **実行境界**。ワークフローの Python はホストシェルや Git を起動しません。上限付きのファイルスナップショットで実行開始時の作業ツリーと比較し、古くなった証跡を検出します。安全に走査できない場合は停止します。コミット履歴・インデックスだけの変更・Git メタデータは比較対象外です。
- **ツール権限**。エージェントのツール呼び出しは Antigravity が制御します。Verifier に編集・委任ツールはありませんが、サンドボックス内のコマンド自体はファイルを変更し得ます。検証やレビュー中に監視対象が変わると停止します。Reviewer／Analyzer に端末ツールはありません。ワークスペースと祖先のエージェント／プラグイン探索、フック、MCP、リポジトリの `.gemini/config.json` など、実行時の定義を上書きし得る設定は拒否します。Deep では信頼できるユーザースコープ導入と、該当設定を置かないワークスペースを使用してください。
- **ローカル診断**。ワークフローはクォータ診断記録を読み込みません。タスク指示、実行権限、比較基準、検証結果はそこから復元できません。`.agents/yoshinani/runs/` は Git 管理対象から除外してください。
- **モデル利用枠・コスト**: Standard / Deep 規模のタスクでは独立レビュアーや原因分析エージェント、Dynamic Workflow を起動するため、単一ターンの対話よりトークン・利用枠を消費します。軽微な作業（Light）では重いオーケストレーションを省く設計です。
- **外部入力の信頼境界と機密検知**: Issue や外部ドキュメント、蓄積済み知識は判断材料としてのみ扱い、ユーザー指示や安全制約の上書きには使いません。また `knowledge.py` は典型的な秘密鍵・トークンパターンを正規表現で検知して保存を拒否しますが、これは補助的な安全策であり網羅的な DLP 保証ではありません。

---

## 現時点の制約と既知の問題

- **自然言語起動の確率性**: `/yoshinani` を付けない自然言語起動はモデルのスキル選択に依存するため決定的ではありません。確実な起動には `/yoshinani` または `agy --agent yoshinani` を利用してください。
- **対応環境**。v0.1.0 の Dynamic Workflow は Linux の Antigravity CLI と単一ワークスペースを対象にします。macOS、Windows ネイティブ、App／IDE、実クォータ枯渇は未検証です。
- **ワークスペースのパス**。`$HOME` 配下のワークスペースでは、`$HOME/.gemini/config.json` など祖先ディレクトリのグローバル設定が安全性チェックに抵触する場合があります。ワークスペース自身または親パスにシンボリックリンクが含まれる場合、ワークフローは停止します。
- **最終監査**。Antigravity は公開前のリビジョンを対象に、Terminal Sandbox が有効な Linux CLI 上で `agy 1.5.25` を使って監査し、GO と判定しました。P0／P1 は各 0 件です。未承認の RunWorkflow を安全に拒否し、限定承認下で Implementer、Verifier、Reviewer、Final Gate を通る認証済み実環境 E2E が修正ループ 0 回で完了しました。単体・構造テスト 53 件と監査側の独立テスト 4 件が成功しました。`agy plugin validate --strict` は警告・エラーともに 0 件で、GitHub Actions は Python 3.11／3.12／3.14 の全構成で成功しました。認証済み E2E の結果はその公開前リビジョンに限られます。最終修正後は単体・構造テスト 57 件が成功しました。
- **鮮度ゲートの範囲**。作業ツリーのファイル内容・種類・モードを比較し、シンボリックリンクの参照先、`.git`、診断記録、定義済みの依存／キャッシュディレクトリは走査しません。走査上限は 20,000 エントリ、256 MiB、深さ 64 です。元に戻された途中の変更や外部状態は検知できません。
- **`agy plugin update` 未提供**: 現行の `agy` CLI（`1.5.15` / `1.5.18` / `1.5.25` で確認）には `update` サブコマンドがないため、`agy plugin install` の再実行（既存導入の上書き）で更新します。
- **Python 3.11+ 依存**: 補助スクリプト（`knowledge.py`、`dev_loop.py`）および単体テストは Python 標準ライブラリのみで動作し、Python 3.11 以上を対象としています（CI の `ubuntu-24.04` 上で Python 3.11 / 3.12 / 3.14 を自動テスト）。
- **`v1.0.0` 未満の仕様変更可能性**。仕様、CLI オプションと出力、プラグインインターフェースはリリース間で変更される場合があります。[リリース方針](./docs/releasing.ja.md) · [変更履歴](./CHANGELOG.ja.md)
- **Antigravity 専用**: 他社製コーディングエージェントへの互換対応はスコープ外です。

---

## 開発・テスト

プラグイン検証:

```bash
agy plugin validate --strict .
```

テスト実行（GitHub Actions の軽量 CI でも PR 作成・更新時に Python 3.11 / 3.12 / 3.14 で自動実行します。実 LLM を用いる E2E 検証は API 利用枠・コスト依存を避けるため手動検証として切り分けています）:

```bash
python3 -m unittest discover -s tests -v
```

設計の意図と境界については [docs/design.ja.md](./docs/design.ja.md)（英語版: [docs/design.md](./docs/design.md)）、リリース方針と手順については [docs/releasing.ja.md](./docs/releasing.ja.md)（英語版: [docs/releasing.md](./docs/releasing.md)）、変更履歴については [CHANGELOG.ja.md](./CHANGELOG.ja.md)（英語版: [CHANGELOG.md](./CHANGELOG.md)）を参照してください。

---

## ライセンス

Yoshinani は [MIT License](./LICENSE) の下で公開されています。
