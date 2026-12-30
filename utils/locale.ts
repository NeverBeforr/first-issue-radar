const dictionary: Record<string, string> = {
  推荐参与: 'Recommended', 建议确认: 'Check first', 有人参与: 'In progress', 暂不推荐: 'Unavailable',
  首次贡献: 'First contribution', 入门: 'Beginner', 进阶: 'Advanced', 暂未判断: 'Unrated',
  代码开发: 'Code', 测试验证: 'Testing', 工程配置: 'Tooling', 文档编写: 'Documentation', 翻译与内容: 'Translation & content', 工作未明: 'Unclassified',
  询问任务状态: 'Availability question', 表达参与意向: 'Interest expressed', 申请认领: 'Claim requested',
  维护者确认认领: 'Claim confirmed by a maintainer', 报告开发进展: 'Work in progress', 参与者退出: 'Contributor withdrew',
  维护者重新开放: 'Reopened by a maintainer', 疑似已解决: 'Possibly resolved', 部分实现: 'Partial implementation',
  '关联 PR 进行中': 'Linked PR in progress', '关联 PR 仍为草稿': 'Linked draft PR', 'PR 提及此任务': 'Mentioned in PR',
  '可能相关的 PR': 'Possibly related PR', 'PR 已合并': 'PR merged', 'PR 已关闭，未合并': 'PR closed without merging',
  '此后超 90 天未识别到新进展': 'No progress detected for over 90 days since this update',
  '参与核查结果有冲突，请回到原文确认。': 'Conflicting signals. Confirm availability on GitHub.',
  '近期 PR 反查未查完': 'Recent open PRs were not fully checked',
  'PR 引用来源未查完': 'PR references were not fully checked',
  '关联 PR 未查完': 'Linked PRs were not fully checked',
  'PR 时间线未查完': 'The PR timeline was not fully checked',
  'GitHub 时间线未查完': 'The GitHub timeline was not fully checked',
  'GitHub 上的任务已变化，请先核对最新讨论': 'This issue has changed on GitHub. Read the latest discussion first.',
  '发现新的认领留言，请先确认是否仍可参与': 'A new comment mentions a claim. Check whether the issue is still available.',
  '参与状态已变化，等待下次全量核查': 'Availability has changed. Wait for the next full refresh.',
  '原任务已不再开放': 'The original issue is no longer open.',
  '仓库尚待分诊或设计确认，请先询问维护者': 'Triage or design approval is pending. Ask a maintainer first.',
  '任务说明不足，请先确认具体改动和验收方式': 'The scope is unclear. Confirm the expected changes and acceptance criteria.',
  '需要特定设备或前置改动，请先核实开发条件': 'Check the required hardware or prerequisite changes before starting.',
  文档: 'Docs', 测试: 'Tests', 示例: 'Examples', 增强: 'Enhancement', 其他: 'Other', 未知: 'Unknown',
  'Python 工具': 'Python tools', 'AI 与数据': 'AI & data', 'Web 开发': 'Web development',
  开发工具: 'Developer tools', 基础设施: 'Infrastructure',
  '仓库标记为进阶或高难度': 'Marked as advanced or difficult',
  '没有明确的入门标签': 'No beginner label',
  '任务超过一年未更新，请先确认是否仍适用': 'No updates in over a year. Check that the task is still relevant.',
  '请先核对原文的母语要求': 'Confirm the native language requirement in the original issue',
  '等待需求确认，请先咨询维护者': 'Requirements are not confirmed. Check with the maintainers.',
  '评论中有无法复现或疑似已修复的反馈，请先核实': 'A reply suggests this may be fixed or difficult to reproduce. Please verify first.',
  '评论显示仅完成部分工作，请核实剩余范围': 'Comments indicate partial progress. Verify what is left.',
  '本次仓库更新失败，请前往原文核实': 'Repository refresh failed. Check the original issue.',
  '核查已超过 36 小时，请重新确认': 'Last checked over 36 hours ago. Verify again.',
  '维护者明确暂停接受贡献': 'Maintainers have paused contributions',
  '维护者明确确认已合并的 PR 完整修复此问题': 'A maintainer confirmed that the merged PR resolved this issue',
  '维护者在评论中确认了认领': 'A maintainer confirmed a claim in the discussion',
  '评论中有认领或退出信号，请核实最新进展': 'A claim or withdrawal was mentioned. Check the latest discussion.',
  '维护者已重新开放认领': 'A maintainer reopened the issue to contributors',
  '已查评论中未识别到认领信号': 'No claim detected in the comments checked',
  '相关 PR 已关闭且未合并': 'Linked PR closed without merging',
  '未发现关联的开放 PR': 'No linked open PR found',
  'GitHub 已分配负责人': 'Assigned on GitHub',
  '未发现已分配的负责人': 'No assignee found',
  '仓库已归档': 'Repository archived',
  'Issue 已关闭': 'Issue closed',
  '讨论已锁定': 'Discussion locked',
  'Issue 开放或锁定状态未确认': 'Issue status not verified',
  '仓库标签显示正在开发或审查，请先确认进度': 'The repository labels indicate development or review is underway.',
  '有新人标签，未发现负责人、认领信号或进行中的关联 PR': 'Beginner label present. No assignee, claim or active PR found.',
  '仓库更新失败，保留上次核查结果。请到 GitHub 确认。': 'Refresh failed. Confirm the previous findings on GitHub.',
  '核查时间已过期或缺失，请到 GitHub 确认最新状态。': 'This check is stale or missing. Confirm the latest status on GitHub.',
  '部分信息未查完，请回到原文确认。': 'Some checks are incomplete. Confirm on GitHub.'
}

export function translate(value: string): string {
  if (!value) return 'Unknown'
  if (Object.hasOwn(dictionary, value)) return dictionary[value]!
  if (value.includes('。')) return value.split('。').filter(Boolean).map(s => translate(s).replace(/\.$/, '')).join('. ')
  if (value.endsWith('，请先确认任务难度')) return translate(value.split('，')[0]!) + '. Confirm the difficulty first.'
  if (value.startsWith('仓库标签 ')) return 'Label: ' + value.slice(5)
  const pr = value.match(/PR #\d+/)?.[0]
  if (pr && value.includes('可能在处理同一任务')) return pr + ' may address this issue. Verify its scope.'
  if (pr && value.includes('只涉及部分工作')) return pr + ' covers only part of the work. Check what remains.'
  if (pr && value.includes('正在处理')) return (value.includes('草稿') ? 'Draft ' : '') + pr + ' in progress'
  if (pr && value.includes('已合并')) return pr + ' merged. Check what was covered.'
  if (pr && value.includes('提及')) return pr + ' mentions the issue. Check its scope.'
  if (value.includes('未查完')) return 'Incomplete check'
  return /[\u4e00-\u9fff]/.test(value) ? 'Please check the source on GitHub.' : value
}

export function usePulseLocale() {
  const locale = useState<'zh' | 'en'>('locale', () => 'zh')
  const t = (zh: string, en: string) => locale.value === 'en' ? en : zh
  const text = (value: string) => locale.value === 'en' ? translate(value) : value
  const absolute = (value?: string | null) => value && Number.isFinite(Date.parse(value))
    ? new Date(value).toLocaleString(t('zh-CN', 'en-GB'), { hour12: false }) : t('未核实', 'Not verified')
  function ago(value: string, now: number, alwaysRelative = false) {
    const minutes = Math.floor((now - Date.parse(value)) / 60000)
    if (!Number.isFinite(minutes) || minutes < -1) return t('时间未知','Unknown')
    if (minutes < 1) return t('刚刚','just now')
    if (minutes < 60) return minutes + t(' 分钟前','m ago')
    if (minutes < 1440) return Math.floor(minutes / 60) + t(' 小时前','h ago')
    const days = Math.floor(minutes / 1440)
    return alwaysRelative || days < 31 ? days + t(' 天前','d ago') : new Date(value).toLocaleDateString(t('zh-CN','en-GB'))
  }
  return { locale, t, text, ago, absolute }
}
