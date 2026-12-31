# Hourly refresh scheduler

A dedicated Cloudflare Worker calls the existing GitHub Actions workflow. It exposes no HTTP handler or public route. The website and local viewer never receive the dispatch credential.

| Minute past the hour (UTC) | Action |
| --- | --- |
| 15 | Check for an active main-branch refresh or a run created in the current slot. Dispatch to main only if neither exists. |
| 25 | Check again. Compensate once if a run is missing. Never resend immediately after an ambiguous response. |
| 35 | Verify the published metadata against the actual Pages response. A mismatch is a failed check, never a reason to collect again. |

The GitHub run list is the first guard. A second guard in the workflow serializes publication and checks the latest validated snapshot before spending API quota. The window starts at the most recent quarter past the hour, including across midnight. A manual run follows the same rule. A failed run is logged for investigation, not repeatedly retried. An already running job can still be delayed by GitHub.

## Deployment

1. Use a separate Worker with UTC Cron Triggers and no public URLs. This project targets NeverBeforr/first-issue-radar. Forks must replace all fixed GitHub and Pages destinations in the scheduler, collector workflow, site and tests before deploying.
2. Store a fine-grained GitHub token as a **Secret** named `GH_DISPATCH_TOKEN` on this Worker only. Restrict it to the single target repository, Actions read/write and default metadata. Keep it out of Pages, source files, logs and command arguments. Rotate it before expiry. The token is used only on the two fixed GitHub Actions endpoints. It does not collect issues or publish snapshots.
3. Run `node --test tests/scheduler.test.mjs`, `python -m unittest discover -s tests -p test_refresh.py` and `wrangler deploy --config scheduler/wrangler.jsonc --dry-run` from the project root. Use Wrangler 4. Confirm that the secret is bound and the main workflow accepts dispatch before cutting over.
4. Deploy with `wrangler deploy --config scheduler/wrangler.jsonc`. Check that the only trigger is `15,25,35 * * * *`. Allow up to 15 minutes for propagation. Verify the new Worker against the existing dispatch endpoint before disabling the old GitHub schedule. Avoid running two primary clocks.
5. Check Workers Cron Events or `wrangler tail first-issue-radar-scheduler` for the scheduled timestamp, dispatch outcome and run ID. GitHub shows both manual and Cloudflare-triggered runs as workflow_dispatch. Verify that the published data and the Pages endpoint agree on the batch. During a 48-hour observation, distinguish missing triggers, queue delays, failed runs, stale source data and site cache lag.

## Failure modes

- An untrusted redirect, missing credential, invalid run list or network failure stops that invocation. Check the run list before any retry. A 401 or 403 warrants checking token expiry, selected repository and Actions permissions.
- Check the collection and publication steps when the source is stale. When only the website is stale, compare upstream caching and the two batch IDs. Never run the collector again just to invalidate a cache.
- The free tier has limited CPU per invocation. Keep collection in GitHub Actions. The scheduler reads only the metadata prefix from the packed data branch and validates the complete public site response. Review CPU usage and failure counts after deploying.
- To roll back, remove the Cloudflare Cron trigger first and confirm it is inactive. Restore the previous GitHub schedule on main, keep the manual entry and validate the next run. No rewrite of data history is required.

[Cloudflare Cron Triggers](https://developers.cloudflare.com/workers/configuration/cron-triggers/) · [GitHub workflow dispatch API](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event)
