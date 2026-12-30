# Choosing repositories

[The source list](source.json) maps public GitHub repositories to the categories shown by the website. A repository's main language comes from GitHub. It may differ from the language of a particular fix.

To propose a project, [open an issue](https://github.com/NeverBeforr/first-issue-radar/issues/new) with the repository URL, contribution guide, labels for newcomers, and one suitable open issue. Check that the project accepts contributions and has a license.

| Setting | Effect |
| --- | --- |
| `days_active` | Skip projects whose last push is older than 90 days. |
| `labels` | Fetch each label separately and take the union. A `help wanted` label alone does not establish beginner suitability. |
| `pages_per_label` | At most 4 pages of 30 items per label. A truncated search is marked in metadata. |
| `detail_limit` | Recheck up to 10 candidates per repository, prioritizing newcomer labels. |
| `detail_overrides` | Override a specific repository's budget, currently 20 for Nextcloud Server. |

After a local configuration change, run `python -m collector`. Check `public/data/metadata.json` for skipped repositories, failed checks, and truncation before relying on totals. Production refreshes also run the [publication checks](../scripts/snapshot.py). Do not put credentials or private repositories in this file.
