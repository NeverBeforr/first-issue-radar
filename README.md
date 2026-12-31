<div align="center">

<a href="https://first-issue-radar.pages.dev/?lang=en"><img src="docs/assets/first-issue-radar.svg" width="100%" alt="First Issue Radar — Good first issues on GitHub"></a>

<p><strong>English</strong> &nbsp;·&nbsp; <a href="docs/i18n/README.zh-CN.md">简体中文</a> &nbsp;·&nbsp; <a href="docs/i18n/README.ja.md">日本語</a></p>

<p><strong>Find a beginner-friendly GitHub issue and check whether someone is already working on it.</strong></p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=en"><img alt="Live site" src="https://img.shields.io/badge/Explore_issues-5146E5?style=for-the-badge&amp;logo=cloudflarepages&amp;logoColor=white"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/web.yml"><img alt="CI on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/web.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=CI"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml"><img alt="Data refresh on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/refresh.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=Data%20refresh"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/releases/latest"><img alt="Latest GitHub release" src="https://img.shields.io/github/v/release/NeverBeforr/first-issue-radar?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;label=Release&amp;sort=date&amp;display_name=tag"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-147968?style=for-the-badge"></a>
</p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;practice=1&amp;state=recommended">Coding tasks</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;state=recommended">Recommended issues</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=en&amp;view=repos">Browse repositories</a> &nbsp;·&nbsp;
  <a href="https://github.com/NeverBeforr/first-issue-radar/issues/new">Suggest a project</a> &nbsp;·&nbsp;
  <a href="CONTRIBUTING.md">Contribute</a>
</p>

</div>

An issue can still carry the `good first issue` label after a contributor has opened a pull request. First Issue Radar puts the assignee, recent claims and linked PRs beside the original issue, so you can check the evidence before setting up a development environment.

**Find something to build.** Turn on coding practice to show code, automated tests and tooling. Select Recommended to hide uncertain tasks. The default order rotates repositories and folds similar tasks into expandable groups. Counts include folded issues. Check the timeline for recent claims, withdrawals and related PRs. The search covers up to 100 recently updated open PRs per repository and can miss unlinked work.

[![Issue list with assignment, claim and pull request evidence](docs/assets/issues-en.png)](https://first-issue-radar.pages.dev/?lang=en)

<details>
<summary><strong>Repository comparison in dark mode and issue details on mobile</strong></summary>

<table>
<tr>
<td width="74%" valign="top"><img src="docs/assets/repositories-en.png" alt="Compare repositories"></td>
<td width="26%" valign="top"><img src="docs/assets/mobile-en.png" alt="Mobile issue detail"></td>
</tr>
</table>

</details>

## Pick an issue in three steps

1. **Start with a skill.** Try [Python](https://first-issue-radar.pages.dev/?lang=en&practice=1&state=recommended&language=Python) or [TypeScript](https://first-issue-radar.pages.dev/?lang=en&practice=1&language=TypeScript). Narrow the list by topic, type, difficulty, date and availability. The language is the repository's primary language. A specific task might involve a translation, a test or a configuration file.
2. **Read the checks.** Open a card and follow the linked comments and pull requests. Compare the issue's last update with the time Radar checked it.
3. **Confirm on GitHub.** Read the project's contribution guide and latest discussion. Ask before claiming work. Save the issue in your browser or share the filtered URL with a teammate.

No sign-in or API key is needed to browse. The web app supports English and Simplified Chinese, light and dark themes, and keyboard search with `/`. Bookmarks stay in the current browser.

### What the labels mean

| Status | Evidence | Next step |
| --- | --- | --- |
| 🟢 Recommended | A newcomer label and fresh checks with no claim detected | Read the contribution guide |
| 🟡 Check first | A possible claim, unclear scope or an incomplete or expired check | Ask the maintainer what remains open |
| 🔵 In progress | An assignee, a confirmed claim or an active PR addressing the issue | Check whether help is welcome |
| ⚪ Not recommended | Closed, locked or otherwise unsuitable | Hidden from the default candidate list |

**A green badge is a lead, not a reservation.** Checks cover a sample of public issues and comments. A request for help alone does not establish difficulty. Recommendations expire after 36 hours. The [Cloudflare scheduler](scheduler/) requests a [GitHub Actions refresh](https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml) at 15 minutes past each hour. At 25 past it checks for a missing run. At 35 past it compares the published batch with the website. Scans may run late. A warning appears after 90 minutes without a new snapshot. Screenshots show one batch.

**Recheck an issue.** The timestamp at the top of the page is for the whole batch. Each issue has its own check time. Select **Recheck** to check the public issue, discussion and pull requests again. The hosted site uses Cloudflare Pages. The local viewer contacts GitHub directly. Checks are anonymous, subject to rate limits and may reuse a result for 30 seconds. They only affect the current page. A new recommendation requires the full collector.

## Run the viewer locally

[Get the latest release](https://github.com/NeverBeforr/first-issue-radar/releases/latest) and choose the file ending in `-static.zip`. The matching `.zip.sha256` file lets you verify the download.

Extract the archive, open the `first-issue-radar` folder and run `python start.py` with Python 3.12 or newer. Visit [127.0.0.1:4185](http://127.0.0.1:4185/). The local viewer downloads current public data on demand, so it needs an internet connection. It includes the compiled interface and requires no Node.js, GitHub login or package installation.

<details>
<summary><strong>Build from source or refresh the data yourself</strong></summary>

Use Node.js 22.12+, npm, Python 3.12+ and Git. Run these commands in Bash or PowerShell 7.4+ from a fresh clone.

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

Open [127.0.0.1:4184](http://127.0.0.1:4184/). The restore command expects an empty data directory. For a fresh collection, authenticate the GitHub CLI, run `python -m collector` and rebuild. The collector keeps its SQLite database local. Only validated public fields reach the [data branch](https://github.com/NeverBeforr/first-issue-radar/tree/pulse-data).

```sh
python -m unittest discover -s tests -v
npm test
npm run typecheck
```

With the preview running, use `npx playwright install chromium` and `npm run test:browser`. To produce the viewer and its checksum, run `npm run release:static`.

</details>

## How the data gets here

[Repository list](config/source.json) → [GitHub collector](collector/) → [claim checks](collector/rules.py) → [validated snapshot](scripts/snapshot.py) → [Cloudflare Pages](https://first-issue-radar.pages.dev/?lang=en)

- [Sampling limits and eligibility](config/README.md) · [Operations guide (中文)](docs/operations.md)
- [Report an incorrect status](https://github.com/NeverBeforr/first-issue-radar/issues/new) with the public Issue URL and the comment or PR that changes the decision.

## Credits

Adapted from [DeepSource's Good First Issue](https://github.com/DeepSourceCorp/good-first-issue/tree/b401201fd9fb9805895f98daf134c4ca4327abe8), including the initial repository list, labels and repository card. First Issue Radar is independently maintained under the [MIT license](LICENSE). Linked projects and issue excerpts belong to their respective authors.
