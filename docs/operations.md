# 数据与发布

## 快照如何产生

1. 采集器通过 GitHub CLI 查询 [仓库清单](../config/source.json)。九个候选标签取并集，单标签最多 4 页，每页 30 条。仓库超过 90 天没有推送时跳过。GitHub 的 Issues 连接按节点 ID 去重，查询不含 Pull Request 对象。
2. 每仓先查最多 10 条。预筛降低已有指派、开放关闭型 PR 和同模板候选的优先级。绿色编程任务少于 3 条时每次递补最多 5 条，单仓上限 30 条，每轮合计不超过 500 条详情。重新读取负责人、最近 60 条评论、最多 20 条直接关联 PR、最近 60 条交叉引用。只保留清洗过的公开摘要、依据和 GitHub 链接。无法判明、缺页或任务超过一年未更新时，不给绿色推荐。超过 36 小时的核查在浏览器内降级。
3. 每次复查入选候选及 PR，按稳定 ID 比较增减。优先从本机 SQLite 恢复。新执行机可以用已公开快照恢复，缺历史时明确冷启动。单仓失败会标注历史记录和原核查时间，确认不再公开的仓库不沿用。异常空批、全源失败和校验失败不得发布。
4. 三份 JSON 共用批次 ID。执行 `python scripts/snapshot.py pack snapshot.json` 只打包校验通过的字段。当前公用刷新要求至少 50 条完整核查记录。公开数据分支 `pulse-data` 只保留版本化的 snapshot.json，便于复核和回退。不要添加数据库、访问凭据、原始 API 响应和浏览器数据。

## 参与依据和工作内容

- 工作内容单独标记为代码、测试、工程配置、文档、翻译与内容、未明确。仅前三种计入编程实践。默认在同一状态下先显示编程任务，按复现、原文文件线索和贡献指南排序并轮换仓库。每次筛选后在同仓、同状态和同工作类型中折叠识别出的重复模板。计数保留每一条，展开后恢复完整顺序。仓库主语言不能保证该任务使用这种语言。
- 按评论时间和参与者区分意向、请求、明确分配、进展和退出。个人退出或超过 90 天没有进展不能释放其他人的任务。只把事件类型、时间和原始链接写入参与记录，最多展示 8 项。无法识别所有语言、未公开的认领或编辑过的评论。推荐表示在核查时未发现冲突，仍需阅读原文。
- 除 GitHub 关联与交叉引用外，每仓补查最近更新的最多 100 个开放 PR。明确关闭目标的开放 PR 包括草稿，视作有人参与。部分实现、一般引用、合并待核实或至少两项相似线索只提示确认。线索来自公开标题和描述中的文件名、标识符、报错、相同参与者等，未下载代码。目标仓库发生查询错误时禁止直接判绿。
- 维护者已经确认的认领优先于个人留言。没有正式分配的意向、疑似已解决、待分诊或设计未定时，建议先确认。已关闭但未合并的 PR 本身不阻止推荐。受采样上限、版本时间差和自然语言歧义影响，个别机会仍会漏掉。

## 网站与刷新

前端为 Nuxt 静态构建，访客无需 GitHub 或 Cloudflare 账号。Cloudflare Pages 将 `/api/v2/snapshot` 交给[新版函数](../functions/api/v2/snapshot.js)。[旧接口](../functions/api/snapshot.js) `/api/snapshot` 从同一批次中移除 `work_type`、`template_key`、`events` 以兼容旧查看器。两个接口均从固定的公开地址读取单个 JSON，不透传请求头、不处理访客输入。部署包排除历史 data 目录，其余请求直接读取静态文件。主站为 [first-issue-radar.pages.dev](https://first-issue-radar.pages.dev/)，本地预览直接使用三份静态文件。数据分支更新可能受上游和边缘缓存影响，核验时比较批次号。

GitHub Actions [刷新流程](../.github/workflows/refresh.yml) 每天 UTC 00:00（北京时间 08:00）计划执行，也可手动触发。实际时间受 GitHub 调度和限流影响。采集使用平台内置的只读令牌。单独的写入任务只把校验后的快照提交到数据分支，不接收 PR 输入。工作流无需 Cloudflare 密钥，访客端无需 GitHub 密钥。GitHub 对长期无活动的公共仓库可能暂停定时任务。

维护者在有权限的开发机上运行以下命令。首次使用自己的仓库时，请同步修改函数内固定来源、工作流仓库名、界面外链和 CI 快照地址，先建立带有已核验 snapshot.json 的 pulse-data 分支。只在使用者自己的账户内授权和部署。

```powershell
python -m collector
python scripts/snapshot.py pack snapshot.json
npm run generate
python scripts/snapshot.py verify snapshot.json
python scripts/pages.py
wrangler pages deploy .output/pages --project-name first-issue-radar --branch main
```

使用 Wrangler 4 和兼容的 Node 版本，在项目根目录部署，以便打包 functions 目录。每次更改界面或函数需重新部署。常规每日采集无需重新部署网页。仅上传 `.output/pages` 和 Pages 函数，保持 `_routes.json` 中的固定路径，避免静态资源消耗函数请求。注意账户免费额度，未配置付费扩容。

## 兼容旧域名

`first-issue-radar` 和 `pulse-oss` 是两个独立 Pages 项目。在仓库根目录运行部署命令，确保 Wrangler 能同时找到 `functions/api/snapshot.js`。先在两个预览站验证首页、任务深链接和两版接口，再分别部署生产版本。两个站点均应先更新函数再发布新字段。旧快照缺失工作类型时可浏览全部，编程筛选不猜测未知内容。

```powershell
wrangler pages deploy legacy-pages --project-name pulse-oss --branch main
```

[旧站规则](../legacy-pages/_redirects) 将普通网页以 HTTP 302 转到新站并保留路径与查询参数，便于回退。旧站的 [函数路由](../legacy-pages/_routes.json) 让 `https://pulse-oss.pages.dev/api/snapshot` 继续由同一个 Pages Function 直接返回 JSON，兼容拒绝跟随跳转的 v0.1.0 查看器。旧站不得部署到新站，否则会造成自跳转。切换后禁用客户端自动跟随，核对旧网页的 Location 及旧接口的 200 响应；如有异常，先恢复旧站上一版完整部署。

浏览器按来源隔离 localStorage，因此旧域名保存的收藏、语言和主题不会自动同步到新域名。未上传这些数据。GitHub 仓库、`pulse-data` 分支与每日采集流程继续沿用。

## GitHub Release

在通过构建与快照检查后运行 `python scripts/release.py release`。ZIP 只打包预构建页面、许可、使用说明和本地查看器，不包含已采集数据。解压后在 `first-issue-radar` 目录运行 `python start.py`，访问 `http://127.0.0.1:4185/`。需要 Python 3.12+ 和网络，用户无需提供密钥。若站点接口不可用，查看器只会再尝试项目的公开数据分支。无法取得有效快照时显示错误。

## 故障处理与验收

- 上次公开批次无法恢复、内容过少或未能验证时，刷新工作流应失败，旧批次不被覆盖。排查配额、上游返回、权限与清单后手动重新运行。线上接口不可用时提示重试，禁止回退到建站时已经下架的数据。
- 回退数据时在数据分支用新的提交恢复上一份核验通过的文件，回滚前重新检查所有仓库的公开性与下架记录，排除已下架的条目。保留时间戳，不强推。回退界面时在 Cloudflare Pages 恢复上一份生产部署，再确认主域、深链接、接口版本和批次。若需要暂停刷新，单独禁用刷新工作流。
- 全新目录复核可先下载一份公开快照并运行 `python scripts/snapshot.py restore snapshot.json`，再运行构建及 verify。恢复要求目标不存在。
- 未登录环境打开首页、一个仓库、一个具体 Issue；核对原始链接、推荐状态和检查时间。手动更新后再次核对 `/api/v2/snapshot`、`/api/snapshot` 和数据分支的批次及条数。手动成功无法代替定时触发证据。
- 公众可以在 GitHub 的 [工作流记录](https://github.com/NeverBeforr/first-issue-radar/actions) 查看结果。反馈误判时请提供公开证据链接，避免粘贴敏感内容。
