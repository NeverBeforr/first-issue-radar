"""Decide whether to collect inside the existing workflow concurrency group."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import os


def due(metadata, now):
    # Slots are [HH:15, HH+1:15), including across midnight. This also covers
    # a delayed dispatch which starts after a newer run has published.
    generated = datetime.fromisoformat(metadata["generated_at"].replace("Z", "+00:00"))
    if not generated.tzinfo or not now.tzinfo or generated > now + timedelta(minutes=5):
        raise ValueError("Invalid time in previous snapshot")
    start = (now.astimezone(timezone.utc) - timedelta(minutes=15)).replace(
        minute=15, second=0, microsecond=0)
    return generated < start


def main():
    meta = json.loads(Path("public/data/metadata.json").read_text(encoding="utf8"))
    collect = due(meta, datetime.now(timezone.utc))
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf8") as output:
        print("collect=" + str(collect).lower(), file=output)
    print("Collecting new snapshot" if collect else "Already published in this hourly window")


if __name__ == "__main__":
    main()
