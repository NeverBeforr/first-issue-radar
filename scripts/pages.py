"""Prepare the static shell only. A historical data/ directory must never be deployed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil


def prepare(root):
    output = root / ".output"
    build = output / "public"
    target = output / "pages"
    if target.exists():
        raise FileExistsError("Run npm run generate to create a fresh build before packaging")
    with TemporaryDirectory(dir=output) as tmp:
        staging = Path(tmp) / "pages"
        staging.mkdir()
        for name in ("_routes.json", "_headers", "pulse.svg", "LICENSE.txt", "index.html", "404.html", "200.html"):
            shutil.copyfile(build / name, staging / name)
        for src in (build / "_nuxt").rglob("*"):
            if src.is_file():
                if src.suffix not in {".css", ".js", ".json", ".svg", ".woff", ".woff2"} or src.is_symlink():
                    raise ValueError("Unexpected client asset")
                dst = staging / src.relative_to(build)
                dst.parent.mkdir(exist_ok=True, parents=True)
                shutil.copyfile(src, dst)
        if not list(staging.glob("_nuxt/*.js")):
            raise ValueError("Missing client assets")
        staging.rename(target)
    return target


if __name__ == "__main__":
    print("Pages bundle:", prepare(Path(__file__).resolve().parents[1]))
