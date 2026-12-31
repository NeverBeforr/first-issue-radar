<div align="center">

<a href="https://first-issue-radar.pages.dev/?lang=en"><img src="../assets/first-issue-radar.svg" width="100%" alt="First Issue Radar — Good first issues on GitHub"></a>

<p><a href="../../README.md">English</a> &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;·&nbsp; <strong>日本語</strong></p>

<p><strong>初めてのコントリビューションに向いた GitHub Issue を探して、着手前に担当状況を確認できます。</strong></p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=en"><img alt="Live site" src="https://img.shields.io/badge/Explore_issues-5146E5?style=for-the-badge&amp;logo=cloudflarepages&amp;logoColor=white"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/web.yml"><img alt="CI on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/web.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=CI"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml"><img alt="Data refresh on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/refresh.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=Data%20refresh"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/releases/latest"><img alt="Latest GitHub release" src="https://img.shields.io/github/v/release/NeverBeforr/first-issue-radar?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;label=Release&amp;sort=date&amp;display_name=tag"></a>
  <a href="../../LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-147968?style=for-the-badge"></a>
</p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;practice=1&amp;state=recommended">コードを書く課題</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;state=recommended">おすすめの Issue</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;view=repos">リポジトリ一覧</a> &nbsp;·&nbsp;
  <a href="https://github.com/NeverBeforr/first-issue-radar/issues/new">プロジェクトを提案</a> &nbsp;·&nbsp;
  <a href="../../CONTRIBUTING.md">開発に参加</a>
</p>

</div>

修正のプルリクエストが出た後も、Issue に `good first issue` ラベルが残ることがあります。First Issue Radar では、担当者、最近のコメント、関連する PR を元のタイトルと一緒に確認できます。開発環境を準備する前に、まず状況を確かめてみてください。

**コードを書いてみたい方へ。** コード、テスト、開発環境の設定に絞り込み、Recommended を選択すると、確認が必要な課題を一覧から除けます。初期表示では複数のリポジトリを順番に表示します。類似の課題は折りたたまれ、件数には含まれます。参加履歴からコメントと PR を確認できます。各リポジトリで更新の新しい未マージのオープン PR を最大 100 件調べますが、関連付けのない作業を見落とす可能性があります。

[![Issue の一覧と担当者、コメント、関連 PR の確認画面](../assets/issues-en.png)](https://first-issue-radar.pages.dev/?lang=en)

<details>
<summary><strong>その他の画面 · ダークモードのリポジトリ一覧とモバイル版の詳細</strong></summary>

<table>
<tr>
<td width="74%" valign="top"><img src="../assets/repositories-en.png" alt="リポジトリの比較"></td>
<td width="26%" valign="top"><img src="../assets/mobile-en.png" alt="モバイル表示"></td>
</tr>
</table>

</details>

## 最初の一件を探す

1. **得意な言語から選ぶ。** [Python](https://first-issue-radar.pages.dev/?lang=en&practice=1&state=recommended&language=Python) や [TypeScript](https://first-issue-radar.pages.dev/?lang=en&practice=1&language=TypeScript) を選び、分野、作業の種類、難易度、作成日、対応状況で絞り込みます。表示言語はリポジトリの主要言語です。実際の作業は翻訳やテスト、設定変更の場合もあります。
2. **判断の根拠を読む。** カードを開き、担当者、コメント、関連する PR を確認します。Issue の最終更新日時と Radar が確認した時刻は別々に表示されます。
3. **GitHub で相談する。** 開発環境を用意する前に貢献ガイドと最新のやり取りを読み、必要ならメンテナーに声をかけます。気になる Issue はブラウザに保存でき、絞り込み結果は URL で共有できます。

閲覧にログインや API キーは不要です。サイトの表示言語は英語と簡体字中国語です。ライト・ダーク両テーマに対応し、`/` で検索できます。ブックマークは現在のブラウザにのみ保存されます。

### 表示の見方

| 状態 | 判定の根拠 | 次の行動 |
| --- | --- | --- |
| 🟢 Recommended | 初心者向けの根拠があり、直近の確認では着手済みの形跡なし | 貢献ガイドを読む |
| 🟡 Check first | 作業希望のコメントがある、状況が不明、または情報が古い | 残っている作業を確認する |
| 🔵 In progress | 担当者、確認済みの作業宣言、または対応中の PR がある | 手伝えることがあるか尋ねる |
| ⚪ Not recommended | クローズ済み、ロック中など | 通常の候補から除外 |

**緑色の表示でも、未着手とは限りません。** 調査対象は一部の公開 Issue とコメントです。`help wanted` だけでは初心者向けと判断しません。確認から 36 時間を過ぎるとおすすめ表示を取り下げます。[Cloudflare](../../scheduler/) が毎時 15 分に [GitHub Actions の一括更新](https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml)を依頼し、25 分に実行漏れ、35 分に公開データを確認します。90 分以上更新がなければ警告が表示されます。画像は撮影時のものです。

**個別に再確認する。** ページ上部に全体の更新日時、詳細に個別の確認日時を表示します。「Recheck」で担当者、コメント、関連 PR を再確認できます。公開サイトでは Cloudflare Pages 経由、ZIP 版ではブラウザーから GitHub の公開 API に直接アクセスします。匿名での読み取りには回数制限があります。結果は最大 30 秒間再利用され、現在のページにのみ反映されます。新しいおすすめの判定は次回の一括更新で行います。

## ローカルで試す

[最新リリース](https://github.com/NeverBeforr/first-issue-radar/releases/latest)から、ファイル名が `-static.zip` で終わるものをダウンロードしてください。同名の `.zip.sha256` ファイルで整合性を確認できます。

展開後に `first-issue-radar` ディレクトリで Python 3.12 以上を使って `python start.py` を実行し、[127.0.0.1:4185](http://127.0.0.1:4185/) を開きます。ビルド済みの画面を同梱しているため Node.js や GitHub アカウントは不要です。最新の公開データの取得にはインターネット接続が必要です。

<details>
<summary><strong>ソースからビルドする場合</strong></summary>

Node.js 22.12 以上、npm、Python 3.12 以上、Git を用意し、Bash または PowerShell 7.4 以上で実行してください。

```sh
git clone https://github.com/NeverBeforr/first-issue-radar.git
cd first-issue-radar
npm ci --ignore-scripts --no-audit --no-fund
git fetch origin pulse-data
git show FETCH_HEAD:snapshot.json > snapshot.json
python scripts/snapshot.py restore snapshot.json
npm run generate
npm run preview
```

[127.0.0.1:4184](http://127.0.0.1:4184/) で確認できます。復元時には空のデータディレクトリが必要です。自分で収集する場合は GitHub CLI にログインし、`python -m collector` を実行して再ビルドします。SQLite はローカルに保存され、[データブランチ](https://github.com/NeverBeforr/first-issue-radar/tree/pulse-data)に公開されるのは検証済みの項目のみです。

```sh
python -m unittest discover -s tests -v
npm test
npm run typecheck
```

プレビューの起動中に別の端末で `npx playwright install chromium` と `npm run test:browser` を実行します。配布用 ZIP とチェックサムは `npm run release:static` で生成できます。

</details>

## データの流れ

[リポジトリ一覧](../../config/source.json) → [収集](../../collector/) → [対応状況の判定](../../collector/rules.py) → [スナップショットの検証](../../scripts/snapshot.py) → [Cloudflare Pages](https://first-issue-radar.pages.dev/?lang=en)

- [収集の条件と上限](../../config/README.md) · [運用ガイド（中国語）](../operations.md)
- [誤判定の報告](https://github.com/NeverBeforr/first-issue-radar/issues/new)には、公開 Issue と根拠となるコメントや PR のリンクを添えてください。

## 謝辞

[DeepSource の Good First Issue](https://github.com/DeepSourceCorp/good-first-issue/tree/b401201fd9fb9805895f98daf134c4ca4327abe8) のリポジトリ一覧、ラベル、カードをもとに、独立して開発しています。[MIT ライセンス](../../LICENSE)に従い、原著作者の表示を保持しています。外部プロジェクトと Issue の抜粋の権利は各著作者に帰属します。
