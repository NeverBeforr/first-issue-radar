<div align="center">

<a href="https://first-issue-radar.pages.dev/?lang=zh"><img src="../assets/first-issue-radar.svg" width="100%" alt="First Issue Radar — Good first issues on GitHub"></a>

<p><a href="../../README.md">English</a> &nbsp;·&nbsp; <strong>简体中文</strong> &nbsp;·&nbsp; <a href="README.ja.md">日本語</a></p>

<p><strong>找到适合新人的 GitHub Issue，先看有没有人正在做。</strong></p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=zh"><img alt="Live site" src="https://img.shields.io/badge/Open_live_site-5146E5?style=for-the-badge&amp;logo=cloudflarepages&amp;logoColor=white"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/web.yml"><img alt="CI on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/web.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=CI"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml"><img alt="Data refresh on main" src="https://img.shields.io/github/actions/workflow/status/NeverBeforr/first-issue-radar/refresh.yml?branch=main&amp;style=for-the-badge&amp;logo=githubactions&amp;logoColor=white&amp;label=Data%20refresh"></a>
  <a href="https://github.com/NeverBeforr/first-issue-radar/releases/latest"><img alt="Latest GitHub release" src="https://img.shields.io/github/v/release/NeverBeforr/first-issue-radar?style=for-the-badge&amp;logo=github&amp;logoColor=white&amp;label=Release&amp;sort=date&amp;display_name=tag"></a>
  <a href="../../LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-147968?style=for-the-badge"></a>
</p>

<p>
  <a href="https://first-issue-radar.pages.dev/?lang=zh&amp;practice=1&amp;state=recommended">编程推荐</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=zh&amp;state=recommended">推荐参与</a> &nbsp;·&nbsp;
  <a href="https://first-issue-radar.pages.dev/?lang=zh&amp;view=repos">探索仓库</a> &nbsp;·&nbsp;
  <a href="https://github.com/NeverBeforr/first-issue-radar/issues/new">推荐新项目</a> &nbsp;·&nbsp;
  <a href="../../CONTRIBUTING.md">参与开发</a>
</p>

</div>

别人已经提交了修复，Issue 却还挂着 `good first issue` 标签。First Issue Radar 把负责人、认领讨论和关联 PR 放在原题旁边，方便你在搭环境之前先核对进展。

**想动手写代码？** 开启「仅看编程实践」，再点「推荐参与」，就能只看代码、自动化测试和工程配置。默认排序轮换显示不同仓库，同模板任务可以展开，计数包含折叠项。详情页的参与记录会列出意向、退出和相关 PR。每仓额外检查最近更新的 100 个开放 PR，仍可能漏掉未关联的工作。

[![任务列表与负责人、认领讨论及关联 PR 的核查依据](../assets/issues-zh.png)](https://first-issue-radar.pages.dev/?lang=zh)

<details>
<summary><strong>查看更多截图 · 深色仓库浏览与手机任务详情</strong></summary>

<table>
<tr>
<td width="74%" valign="top"><img src="../assets/repositories-zh.png" alt="对比仓库"></td>
<td width="26%" valign="top"><img src="../assets/mobile-zh.png" alt="移动端详情"></td>
</tr>
</table>

</details>

## 三步找到可以动手的任务

1. **从熟悉的技能开始。** 试试 [Python](https://first-issue-radar.pages.dev/?lang=zh&practice=1&state=recommended&language=Python) 或 [TypeScript](https://first-issue-radar.pages.dev/?lang=zh&practice=1&language=TypeScript)，再按方向、任务类型、难度、发布时间和参与状态筛选。语言指仓库主语言，具体工作可能只是翻译、测试或配置。
2. **查看核查依据。** 点开任务，沿链接阅读认领评论和相关 PR。注意区分原文上次更新与系统最近核查的时间。
3. **到 GitHub 确认。** 阅读项目的贡献指南和最新讨论，再按约定留言。你可以在当前浏览器收藏任务，或把筛选后的链接发给同伴。

浏览无需登录或 API Key。界面支持中文、英文和明暗主题。按 `/` 快速搜索，收藏只保存在当前浏览器。

### 怎么看参与状态

| 状态 | 发现了什么 | 下一步 |
| --- | --- | --- |
| 🟢 推荐参与 | 有新人依据，核查仍有效，暂未发现认领 | 先读贡献指南 |
| 🟡 建议确认 | 有认领意向、范围不清、证据不全或已过期 | 询问维护者还需要做什么 |
| 🔵 有人参与 | 已有负责人、已确认认领或有正在处理的 PR | 先询问是否需要协作 |
| ⚪ 暂不推荐 | 已关闭、锁定或有其他明确限制 | 默认从候选中移除 |

**绿色推荐不保证任务空闲。** 系统只检查部分公开任务和评论，单独的 `help wanted` 标签不足以判定任务适合新人。核查超过 36 小时会撤下推荐。[Cloudflare 定时器](../../scheduler/)计划在每小时第 15 分钟触发 [GitHub 全量刷新](https://github.com/NeverBeforr/first-issue-radar/actions/workflows/refresh.yml)，第 25 分钟检查是否漏触发，第 35 分钟核对网站数据。实际运行可能延迟，快照超过 90 分钟未更新会显示提醒。截图展示的是当时的一个批次。

**重新核查一条任务。** 页面顶部显示全站快照的生成时间，详情里分别显示该任务的全量核查时间和手动复查时间。点击「重新核查」即可读取 GitHub 上的公开状态、负责人、讨论和相关 PR。线上通过 Cloudflare Pages 代查，ZIP 版直接访问 GitHub。两种方式均匿名只读，可能受到限流。成功结果最多复用 30 秒，只影响本页。新增推荐仍由全量采集决定。

## 本地运行

从[最新正式版](https://github.com/NeverBeforr/first-issue-radar/releases/latest)下载以 `-static.zip` 结尾的文件。可用同名的 `.zip.sha256` 文件核对下载内容。

完整解压，在 `first-issue-radar` 目录中用 Python 3.12 或更高版本运行 `python start.py`，然后访问 [127.0.0.1:4185](http://127.0.0.1:4185/)。压缩包已包含构建好的界面，无需安装 Node.js、登录 GitHub 或配置密钥。读取最新任务需要联网。

<details>
<summary><strong>从源码构建，或自行采集数据</strong></summary>

需要 Node.js 22.12+、npm、Python 3.12+ 和 Git。在 Bash 或 PowerShell 7.4+ 中执行以下命令。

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

打开 [127.0.0.1:4184](http://127.0.0.1:4184/)。恢复命令要求目标数据目录为空。若希望自行更新，先登录 GitHub CLI，然后运行 `python -m collector` 并重新构建。SQLite 数据库留在本机，[数据分支](https://github.com/NeverBeforr/first-issue-radar/tree/pulse-data)只保存通过校验的公开字段。

```sh
python -m unittest discover -s tests -v
npm test
npm run typecheck
```

保持预览运行，另开终端执行 `npx playwright install chromium` 和 `npm run test:browser`。使用 `npm run release:static` 生成静态版 ZIP 和校验文件。

</details>

## 数据从哪里来

[仓库清单](../../config/source.json) → [采集公开任务](../../collector/) → [核查参与信号](../../collector/rules.py) → [校验快照](../../scripts/snapshot.py) → [Cloudflare Pages](https://first-issue-radar.pages.dev/)

- [采样范围与上限](../../config/README.md) · [数据与部署](../operations.md)
- 如果发现状态错误，请[提交反馈](https://github.com/NeverBeforr/first-issue-radar/issues/new)，附原始 Issue 以及能改变判断的公开评论或 PR 链接。

## 致谢

项目参考 [DeepSource 的 Good First Issue](https://github.com/DeepSourceCorp/good-first-issue/tree/b401201fd9fb9805895f98daf134c4ca4327abe8) 的初始仓库清单、标签和仓库卡片。First Issue Radar 独立维护，沿用 [MIT 许可](../../LICENSE)。外部项目与 Issue 摘录归各自作者所有。
