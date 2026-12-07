# Yoshinani リリース方針・運用フロー

[English version](./releasing.md)

このドキュメントでは、Yoshinani のバージョン決定基準、公開前監査、リリース準備 PR の手順、およびマージ後の不変タグ・GitHub Release 公開手順を定義します。

## 1. バージョニング方針（Semantic Versioning 2.0.0）

[plugin.json](../plugin.json) の `"version"` フィールド（`X.Y.Z`）を正とし、リリース時は次の 3 点を一致させます。

- `plugin.json` の `"version": "X.Y.Z"`
- Git 注釈付きタグ `vX.Y.Z`
- [CHANGELOG.ja.md](../CHANGELOG.ja.md) および [CHANGELOG.md](../CHANGELOG.md) の見出し `## [X.Y.Z] - YYYY-MM-DD`

### 前回リリースとの差分からバージョンを判断する基準

前回のリリースタグ以降のコミット・PR 差分（`git log <prev-tag>..HEAD` / `git diff <prev-tag>..HEAD`）を確認し、次の基準でバージョンを決めます。

- **初回リリース**: 過去の GitHub Release および Git タグが存在しない場合は、**`0.1.0`**（`v0.1.0`）を初回リリースとします。
- **`v1.0.0` 未満（`0.y.z`）の互換性方針**。仕様、CLI オプションと出力、スキルとエージェントの挙動、プラグインインターフェースはリリース間で変更される場合があります。
  - **Patch（`0.y.Z+1`）**: バグ修正、ドキュメント更新、テスト追加、CI 保守、挙動・契約を変えない内部リファクタリング。
  - **Minor（`0.Y+1.0`）**: 新機能の追加、CLI サブコマンドやフラグの追加、スキル・エージェントの追加、または `0.x` 開発中の非互換変更（非互換変更は `CHANGELOG.ja.md` / `CHANGELOG.md` の `### 変更`・`### Changed` 等で明示する）。
  - **Major（`1.0.0` 以降）**: CLI 契約やプラグイン構造が安定した段階での明示的な `1.0.0` 昇格、および以降の破壊的変更。

### CHANGELOG のリリース日方針

- `CHANGELOG.ja.md` および `CHANGELOG.md` の見出し `## [X.Y.Z] - YYYY-MM-DD` に記載する日付は、**実際の公開日**（UTC 基準の `YYYY-MM-DD`、または公開当日の日付）に合わせます。
- リリース準備 PR の作成日と実際のマージ／公開日がずれた場合は、マージ・タグ付け前に両ファイルのリリース日を更新します。

### 公開済みタグの不変方針

- **公開済みタグ（`vX.Y.Z`）は原則として変更しません**: 一度公開したタグの削除・移動・再タグ付け・強制プッシュは行いません。
- 公開後に不具合や抜け漏れが見つかった場合は、`main` 上で修正したうえで新しいバージョン（例: パッチリリース `vX.Y.(Z+1)`）としてリリースします。
- 重大なセキュリティインシデントや権利侵害対応など例外的な事由でやむを得ず取り下げる場合のみ、リリースノートおよび変更履歴で経緯を明示して対応します。

初回版の公開日が未確定の間は、両 CHANGELOG の `## [0.1.0]` に日付を付けず、公開確定時に同じ実日付を追記してください。

## 2. 公開前監査

リリースを公開する前（特に初回 OSS 公開時）には、以下の監査手順をすべて実施します。

1. **機密情報・認証情報の監査**: 追跡対象・配布対象ファイルに API キー、トークン、秘密鍵、`.env`、認証情報が含まれていないことを確認する。
2. **個人情報・無効参照の監査**: 個人メールアドレス、ローカル環境のユーザーホームパス、内部環境 URL、および公開先で参照できない旧・非公開リポジトリの PR 番号・Issue 番号・コミットハッシュへの参照が公開用ドキュメントに残っていないことを確認する。
3. **ライセンス・マニフェスト監査**: リポジトリ直下に `LICENSE` が配置されていること、`plugin.json` のメタデータ（`version`, `license`, `author`, `repository`, `homepage`）が正しいこと、およびライセンス表記漏れのある第三者資産が混入していないことを確認する。
4. **リポジトリ衛生状態・検証監査**: プラグインリポジトリ内に 追跡対象の `.agents/yoshinani/`・キャッシュ・一時ファイルが存在しないことを確認し、`agy plugin validate --strict .`（エラー 0 / 警告 0、`rules: 0`）と `python3 -m unittest discover -s tests -v` がすべて成功することを確認する。
5. **独立レビュー**: リリース準備差分に対して、独立した読み取り専用レビューを実施する。
6. **監査済みソースコードからのクリーン履歴による初回 OSS 公開手順**: 既存の Private リポジトリの開発履歴を引き継がず、監査済みソースから独立した新規公開リポジトリを作成して初回公開する場合は、次の手順で進めます。
   - Private リポジトリの Git 履歴を持ち込まず、監査済みのソースファイル一式のみを新規リポジトリへ配置する。
   - 公開用ドキュメントに旧 PR／Issue 番号やコミットハッシュが残っていないこと、および `CHANGELOG.ja.md` / `CHANGELOG.md` の日付が実際の公開日に一致していることを再確認する。
   - 新規公開リポジトリの `main` へ初期コミットをプッシュし、そのコミット上で CI が成功したことを確認したうえで、当該コミット SHA を明示して `v0.1.0` タグを作成する。

初回公開のエクスポートでは、監査済みコミットの追跡済みソースのみを移してください。旧 Git 履歴、非公開の退避ブランチ、ワークスペースの診断記録、延期したヘッドレスランナーは公開対象に含めません。

Linux 上の認証済み `agy 1.5.25` で、ダミーファイルのみの一時リポジトリを使ってネイティブワークフローを一度通してください。事前に端末サンドボックスを有効にし、Use AI Credits を無効にします。Implementer、Verifier、Reviewer の順に起動し、Verifier のサンドボックス内コマンドと構造化出力、Reviewer の読み取り専用ツールと `finish`、完了時の `reported_passed` を確認します。実クォータ到達を意図的に起こさず、停止はモックの結果と区別して記録します。

## 3. リリース準備 PR チェックリスト

リリース準備は `main` 向けの PR（ブランチ例: `release/vX.Y.Z`）として作成し、PR 作成段階でリポジトリの改名・新規作成、Public 化、タグ作成・プッシュ、GitHub Release 公開は自動実行しません。

1. 既存の GitHub Release・タグと `git log <prev-tag>..HEAD` を確認し、セクション 1 に従って対象バージョン `X.Y.Z` を決定する。
2. 最新の `main` から `release/vX.Y.Z` ブランチを作成する。
3. `plugin.json` の `"version"` を `"X.Y.Z"` に更新する。
4. `CHANGELOG.ja.md` と `CHANGELOG.md` の両方を更新する。
   - `## [Unreleased]` の内容を `## [X.Y.Z] - YYYY-MM-DD`（予定／実際の公開日、`Added` / `追加`, `Changed` / `変更`, `Fixed` / `修正` 等）へ移し、`## [Unreleased]` は空にして次回用に残す。
   - 両ファイルの末尾にある比較リンク（`[Unreleased]` と `[X.Y.Z]`）を更新する。
5. リポジトリルートで決定的な検証を実行し、エラー・警告ゼロ（`rules: 0`）を確認する。
   ```bash
   agy plugin validate --strict .
   python3 -m unittest discover -s tests -v
   ```
6. セクション 2 の「公開前監査」をすべて完了する。
7. `release/vX.Y.Z` から `main` への PR を作成し、本文に次を記載する。
   - 前回リリースとの差分に基づくバージョン判断根拠
   - 検証および公開前監査の結果
   - GitHub Release ノート案とマージ後の手動チェックリスト
8. マージ・公開直前に、`CHANGELOG.ja.md` と `CHANGELOG.md` のリリース日が実際の公開日と一致していることを最終確認する。

## 4. マージ後の手動タグ付け・公開手順

リリース準備 PR が CI を通過して `main` にマージされた後（または初回クリーン公開で監査済みコミットを `main` へプッシュした後）、手動で公開作業を行います。

1. `origin/main` を取得し、GitHub Actions CI が成功した対象コミット SHA `<COMMIT_SHA>` を特定して内容を確認する。
   ```bash
   git fetch origin main
   # origin/main 上の <COMMIT_SHA> で GitHub Actions CI が成功していることを確認する
   git show --stat <COMMIT_SHA>
   ```
2. 未検証のブランチ先頭ではなく CI が成功した `<COMMIT_SHA>` を明示して注釈付きタグを作成し、そのタグのみをプッシュする。
   ```bash
   git tag -a vX.Y.Z <COMMIT_SHA> -m "Release vX.Y.Z"
   git push origin refs/tags/vX.Y.Z
   ```
3. プッシュ済みタグを明示指定して GitHub Release を作成・公開する（GitHub UI または `gh release create vX.Y.Z --verify-tag --title "vX.Y.Z" --notes-file <notes.md>`）。
4. **公開後のスモークテスト**: 公開後に `agy plugin install https://github.com/sigsigsigma/yoshinani`（および `agy plugin list` / `agy agents`）を実行し、GitHub からの導入が正常に完了することを確認します。
