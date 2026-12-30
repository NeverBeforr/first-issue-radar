# 参与 First Issue Radar

可以通过 [Issues](https://github.com/NeverBeforr/first-issue-radar/issues) 提交仓库推荐、误判或界面问题。请只提供公开链接，不要粘贴令牌、私有仓库、邮箱或日志中的个人数据。

- 推荐收录时，说明仓库、主语言、贡献指南、新人标签和一条具体任务。
- 纠正误判时，附原始 Issue 及对应的分配、评论或 PR 链接，并说明你看到的状态和核查时间。不要替其他人认领任务。
- 代码改动请先阅读 [README](README.md) 和 [数据及部署](docs/operations.md)。规则变更请附一条会误判的最小输入和一条应该保留的对照，不提交原始评论副本。
- 前端变更要验证 390px 和 1440px 的关键路径，兼顾两种语言、明暗主题及键盘浏览。运行 Python 测试、npm test、类型检查及生产构建。提交变更时注明没有实际验证的部分。

项目采用 [MIT](LICENSE) 许可。仓库引用的外部内容归各自作者所有。

## Contributing in English

[Suggest a project or report a misclassification](https://github.com/NeverBeforr/first-issue-radar/issues/new). Include the public issue URL, what the site showed, and the comment or pull request that changes the decision. Leave out personal information, access tokens and private logs.

For a new source, check [the sampling rules](config/README.md). For a code change, add a minimal failing example and a positive control, then run the checks in the [README](README.md). For interface changes, verify keyboard navigation and both languages at 390px and 1440px. Report anything you couldn't test.
