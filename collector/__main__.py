"""python -m collector：读取 config/source.json，更新 SQLite 和同批静态数据。"""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

from .github import FetchError
from .batch import combine, refresh, validate

ROOT = Path(__file__).resolve().parents[1]


def save(root, repo, issues, scope):
    return persist(root, combine({repo["full_name"]: (repo, issues, scope)}))


def persist(root, data):
    validate(data)
    issues = data["issues.json"]["items"]
    out = root / "public" / "data"
    state = root / ".local" / "collector"
    state.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    batch = data["metadata.json"]["batch_id"]
    with closing(sqlite3.connect(state / "pulse.db")) as db, TemporaryDirectory(dir=state) as folder:
        stage = Path(folder)
        db.execute("CREATE TABLE IF NOT EXISTS batches (id TEXT PRIMARY KEY, metadata TEXT, repo TEXT)")
        db.execute("CREATE TABLE IF NOT EXISTS issues (id TEXT PRIMARY KEY, batch TEXT, payload TEXT)")
        replaced = []
        try:
            with db:
                db.execute("INSERT INTO batches VALUES (?,?,?)",
                           (batch, json.dumps(data["metadata.json"]), json.dumps(data["repositories.json"])))
                db.executemany("INSERT OR REPLACE INTO issues VALUES (?,?,?)",
                               ((i["id"], batch, json.dumps(i)) for i in issues))
                saved = db.execute("SELECT payload FROM issues WHERE batch=? ORDER BY rowid", (batch,))
                if [json.loads(r[0]) for r in saved] != issues:
                    raise ValueError("入库核对失败。")
                for name, payload in data.items():
                    (stage / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                                              encoding="utf8", newline="\n")
                    target = out / name
                    if target.exists():
                        (stage / ("old-" + name)).write_bytes(target.read_bytes())
                # 元数据最后替换，读方必须核对 batch_id。
                for name in data:
                    (stage / name).replace(out / name)
                    replaced.append(name)
        except Exception:
            for name in reversed(replaced):
                previous = stage / ("old-" + name)
                if previous.exists():
                    previous.replace(out / name)
                else:
                    (out / name).unlink(missing_ok=True)
            raise
    return data["metadata.json"]


def restore(root):
    """本机读取最后成功批次，临时执行机从同一套已公开 JSON 恢复。"""
    db_file = root / ".local" / "collector" / "pulse.db"
    folder = root / "public" / "data"
    for source in ("sqlite", "snapshot"):
        try:
            if source == "sqlite":
                if not db_file.is_file():
                    continue
                with closing(sqlite3.connect(db_file)) as db:
                    row = db.execute("SELECT id,metadata,repo FROM batches ORDER BY rowid DESC LIMIT 1").fetchone()
                    if not row:
                        continue
                    batch, meta, repos = row
                    issues = db.execute("SELECT payload FROM issues WHERE batch=? ORDER BY rowid", (batch,))
                    data = {"metadata.json": json.loads(meta), "repositories.json": json.loads(repos),
                            "issues.json": {"batch_id": batch, "items": [json.loads(x[0]) for x in issues]}}
            else:
                if not folder.exists():
                    continue
                data = {key: json.loads((folder / key).read_text(encoding="utf-8"))
                        for key in ("metadata.json", "issues.json", "repositories.json")}
            validate(data)
            result = {}
            for repo in data["repositories.json"]["items"]:
                rows = [i for i in data["issues.json"]["items"] if i["repo_id"] == repo["id"]]
                result[repo.get("source", repo["full_name"])] = repo, rows
            return result, source
        except (OSError, ValueError, KeyError, TypeError, AttributeError, sqlite3.Error):
            print(f"{source} 历史快照不可用，不混用不同批次", file=sys.stderr)
    return {}, "cold"


def main():
    config = json.loads((ROOT / "config" / "source.json").read_text(encoding="utf8"))
    previous, source = restore(ROOT)
    print("上批来源", source, flush=True)
    metadata = persist(ROOT, refresh(config, previous, source))
    print(json.dumps(metadata, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (FetchError, ValueError, KeyError, OSError, sqlite3.Error) as exc:
        print("采集失败，请核对 gh 登录、配额、配置和本地存储。", type(exc).__name__, file=sys.stderr)
        sys.exit(1)
