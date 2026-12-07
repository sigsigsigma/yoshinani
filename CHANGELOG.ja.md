# 変更履歴（Changelog）

[English version](./CHANGELOG.md)

**Yoshinani** における主な変更履歴を記録します。

このファイルは [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) の形式に基づき、[Semantic Versioning](https://semver.org/spec/v2.0.0.html) に準拠しています。リリース方針と手順については [docs/releasing.ja.md](./docs/releasing.ja.md)（英語版: [docs/releasing.md](./docs/releasing.md)）を参照してください。

## [Unreleased]

## [0.1.0] - 2026-12-07

Yoshinani の初回リリースです。

### 追加

- **Antigravity プラグイン構成**: リポジトリ直下の `plugin.json`（`v0.1.0`, `license: "MIT"`）、`assets/logo.svg`、および MIT `LICENSE` を整備。
- **Agent Skills (`skills/`)**:
  - `/yoshinani`（`skills/yoshinani/SKILL.md` および `references/`）: 単なる質問・設計相談・レビューのみの依頼で誤起動しない境界ガード付きの日英委任トリガー、Light / Standard / Deep の 3 段階スケーリング、成果物ごとの言語指定対応、自律境界ルール、タスク後の振り返りフローを提供。
  - `/yoshinani-reflect`（`skills/yoshinani-reflect/SKILL.md`）: 振り返り・知識整理専用の明示スキル（`disable-model-invocation: true`）。
- **Custom Agents (`agents/`)**:
  - `yoshinani`（`agy --agent yoshinani`）: 明示的な `tools:` 許可リストを備えた司令役プライマリエージェント。
  - `yoshinani-implementer`: Dynamic Workflow 向けのサンドボックス内実装・修復サブエージェント。
  - `yoshinani-verifier` は Antigravity のサンドボックスで独立したコマンド検証を行い、`yoshinani-reviewer` は読み取り専用レビューと原因分析を担当します。
- **Dynamic Workflow**。実装、独立検証、独立レビュー、有界の修復、作業ツリーの鮮度確認を行います。検証結果は独立エージェントの報告として記録し、未実施と区別します。
- **クォータ停止**。モデルクォータを検知すると修復回数を維持して停止し、診断のみ保存します。起動元セッションの課金設定に従います。スタンドアロンのヘッドレス実行、外部監視、プロセス終了後の再開は将来版に延期しました。
- **プロジェクト固有の知識蓄積 (`skills/yoshinani/scripts/knowledge.py`)**:
  - プラグイン領域と分離された `<project-root>/.agents/yoshinani/knowledge.md` の遅延作成、人間追記の自由記述を保持する非破壊インプレースブロック更新、`Confirmed` と `Observed (Tentative)` の根拠分離、シンボリックリンクおよびプラグイン領域への書き込み拒否、構造破損時の中止、`expected_revision` による楽観的競合検知、ベストエフォートの正規表現シークレット検知を実装。
- **ドキュメント・テスト・CI**:
  - 日英ドキュメント（`README.md`, `README.ja.md`, `docs/design.md`, `docs/design.ja.md`, `docs/releasing.md`, `docs/releasing.ja.md`, `CHANGELOG.md`, `CHANGELOG.ja.md`）およびワークスペース開発ルール（`.agents/rules/AGENTS.md`）を整備。
  - Python 3.11+ 標準ライブラリのみの `unittest` スイート（`tests/`）および GitHub Actions CI（`.github/workflows/ci.yml`: `ubuntu-24.04` 上の Python `3.11` / `3.12` / `3.14`）を構築。

[Unreleased]: https://github.com/sigsigsigma/yoshinani/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/sigsigsigma/yoshinani/releases/tag/v0.1.0
