"""Build a versioned local viewer from the reviewed Pages shell."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "first-issue-radar"

GUIDE = """# First Issue Radar

Extract the entire archive. In this folder, run python start.py with Python 3.12+
and open http://127.0.0.1:4185/ in a browser. Stop with Ctrl+C. If the port is
busy, run python start.py --port 4190 and open http://127.0.0.1:4190/ instead.

This local viewer requires internet access for current public issues. It uses
the public Pages endpoint, then the GitHub data branch if necessary. No issue
history, GitHub login, API key, Node.js or package installation is required.
If neither source has a recent, valid batch, check your network and click Retry.
Cloudflare schedules scans at 15 minutes past each hour. A delay warning appears after 90 minutes. Recheck reads GitHub's
public API directly from this browser. Anonymous requests may be rate-limited.
For the hosted site, visit https://first-issue-radar.pages.dev/.

完整解压后，在本目录用 Python 3.12 或更高版本运行 python start.py。
浏览器打开 http://127.0.0.1:4185/，按 Ctrl+C 停止。端口被占用时可运行
python start.py --port 4190，再访问 http://127.0.0.1:4190/。

每小时第 15 分钟计划全量扫描，90 分钟未更新时提示延迟。单条重新核查由浏览器直接读取 GitHub 公开接口，可能受到限流。
查看最新任务需要联网，优先访问公开站点接口，必要时读取 GitHub 公开数据分支。
无需登录、密钥或安装其他依赖。包内没有历史任务。若两个来源都无有效新批次，
请检查网络和数据更新后重试。也可直接使用 https://first-issue-radar.pages.dev/。
"""


def build(root, out):
    version = json.loads((root / "package.json").read_text(encoding="utf-8"))["version"]
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-zA-Z0-9.-]+)?", version):
        raise ValueError("Unexpected package version")
    pages = root / ".output/pages"
    selected = {
        "start.py": root / "scripts/serve_release.py",
        "snapshot.py": root / "scripts/snapshot.py",
        "LICENSE": root / "LICENSE",
        "site/index.html": pages / "index.html",
        "site/LICENSE.txt": pages / "LICENSE.txt",
        "site/pulse.svg": pages / "pulse.svg",
    }
    for p in (pages / "_nuxt").rglob("*"):
        if p.is_dir():
            continue
        path = p.relative_to(pages).as_posix()
        if not re.fullmatch(r"_nuxt/(?:[\w-]+/)*[\w.-]+\.(?:js|css|svg|woff2?)|"
                            r"_nuxt/builds/(?:latest|meta/[\w-]+)\.json", path):
            raise ValueError("Unexpected client asset: " + path)
        selected["site/" + path] = p
    if not any(name.endswith(".js") for name in selected):
        raise ValueError("No compiled client found. Generate and prepare the Pages shell first.")
    files = {"README.md": GUIDE.encode()}
    for name, path in selected.items():
        if path.is_symlink() or path.resolve() != path.absolute():
            raise ValueError("Refusing a redirected release path")
        files[name] = path.read_bytes()
    buf = BytesIO()
    with ZipFile(buf, "w") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"{NAME}/{name}")
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED)
    out.mkdir(parents=True, exist_ok=True)
    target = out / f"{NAME}-v{version}-static.zip"
    checksum = target.with_suffix(".zip.sha256")
    if target.is_symlink() or checksum.is_symlink():
        raise ValueError("Refusing a redirected output path")
    payload = buf.getvalue()
    target.write_bytes(payload)
    checksum.write_text(f"{sha256(payload).hexdigest()}  {target.name}\n", encoding="ascii", newline="\n")
    return target, checksum


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path, help="Output directory for ZIP and SHA-256")
    print(*build(ROOT, parser.parse_args().out), sep="\n")
