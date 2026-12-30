# Choosing repositories

[The source list](source.json) maps public GitHub repositories to the categories shown by the website. A repository's main language comes from GitHub. It may differ from the language of a particular fix.

To propose a project, [open an issue](https://github.com/NeverBeforr/first-issue-radar/issues/new) with the repository URL, contribution guide, labels for newcomers, and one suitable open issue. Check that the project accepts contributions and has a license.

| Setting | Effect |
| --- | --- |
| `days_active` | Skip projects whose last push is older than 90 days. |
| `labels` | Fetch each label separately and take the union. A `help wanted` label alone does not establish beginner suitability. |
| `pages_per_label` | At most 4 pages of 30 items per label. A truncated search is marked in metadata. |
| `detail_limit` | Begin with up to 10 candidates per repository. Use public assignments, open closing PRs, labels, freshness and titles to prioritize inspection. |
| `batch_size` | Revisit repositories in groups of up to 5 issues. Prioritize repositories with fewer recommended coding tasks. |
| `target_practice` | Stop requesting extra details once a repository offers 3 recommended coding tasks, tests or tooling changes. |
| `max_details_per_repo` | Check up to 30 issues per repository. |
| `daily_budget` | Request details for up to 500 issues per run. This is a limit on selected issues, independent of GitHub API points. |
| `recent_pr_limit` | Also compare up to 100 open PRs ordered by update time. An incomplete lookup prevents new recommendations from this repository. |

The list includes small projects with concrete tests and fixes as well as established ecosystems. Check recent outside contributions, current activity, a license and task instructions before adding sources. Review example tasks after collection. A label or a high star count alone does not demonstrate mentoring quality.

After a local configuration change, run `python -m collector`. Check `public/data/metadata.json` for skipped repositories, failed checks, and truncation before relying on totals. Production refreshes also run the [publication checks](../scripts/snapshot.py). Do not put credentials or private repositories in this file.
