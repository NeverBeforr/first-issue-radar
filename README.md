# Pulse

**从真实的 GitHub Issue 开始第一次开源贡献。**

Pulse 把任务、维护者的回复和关联 PR 放在同一个页面，帮助你在花时间搭环境之前，判断一条任务是否还适合参与。支持中文和英文、明暗主题、可分享筛选和本地收藏。

[数据与部署](docs/operations.md) · [推荐仓库或报告误判](https://github.com/NeverBeforr/pulse/issues/new) · [参与开发](CONTRIBUTING.md) · [MIT 许可](LICENSE)

## 怎么用

- **先找任务**　选仓库主语言、技术方向、类型、难度、发布时间和参与状态。输入仓库名、标题、标签或编号搜索。点开任务查看核查证据，跳到 GitHub 确认最新情况。按 `/` 搜索，按 Esc 关闭弹窗。
- **先选项目**　浏览仓库，比较贡献指南、最近推送与采样中维护者实际回应，再查看该仓任务。任务和仓库都可以收藏，数据只在当前浏览器中保存。
- **与人分享**　复制带有筛选条件或任务定位的链接。对方无需登录、安装或提供密钥。留言、认领与提 PR 仍在 GitHub 完成。

| 状态 | 判定含义 |
|---|---|
| 推荐参与 | 有新人依据且核查新鲜、完整，已查范围未发现明确占用 |
| 建议确认 | 有认领意向、冲突、难度不明、核查过期或证据不足 |
| 有人参与 | 已有负责人、明确认领或正在处理的关联 PR |
| 暂不推荐 | 已关闭、锁定等情况，移出默认候选 |

收录范围和数量受分页、接口和仓库配额限制，详见 [配置](config/source.json)。难度只按仓库标签或可核实线索判断。仓库主语言不一定是任务实际改动语言。翻译和首次贡献任务可能另有资格要求。推荐不能保证无人参与或 PR 会被接受。

## 本地运行

需要 Node.js 22.12+、npm 和 Python 3.12+。前端使用 Nuxt 3、Vue 3、TypeScript 和 Tailwind CSS。采集器使用 Python 标准库、SQLite 和 GitHub CLI。

```sh
npm ci --ignore-scripts --no-audit --no-fund
git fetch origin pulse-data
git show FETCH_HEAD:snapshot.json > snapshot.json
python scripts/snapshot.py restore snapshot.json
npm run generate
npm run preview
```

访问 [本地预览](http://127.0.0.1:4184/)。以上命令从公开数据分支读取已有快照，适合全新克隆。若要采集新的公开数据，先确认 `gh auth status`，再运行 `python -m collector`，重建后刷新。日常开发可运行 `npm run dev`。对外部署仅使用静态产物与 Pages 函数。

## 验证

```sh
python -m unittest discover -s tests -v
npm test
npm run typecheck
npm run generate
```

保持本地预览运行，在另一个终端执行 `npx playwright install chromium` 和 `npm run test:browser`。浏览器测试使用构建快照，检查实际目标链接但不替用户向 GitHub 发送请求。

## 来源

参考 [DeepSourceCorp/good-first-issue](https://github.com/DeepSourceCorp/good-first-issue/tree/b401201fd9fb9805895f98daf134c4ca4327abe8) 的标签筛选、仓库清单与卡片。Pulse 扩展了多仓库核查、过期处理、匿名浏览和数据恢复，独立维护。保留 DeepSource Corp. 的 MIT 许可。任务标题、摘录及第三方内容归原作者所有，完整上下文以 GitHub 原文为准。
