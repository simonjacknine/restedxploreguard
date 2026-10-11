"""Build an installable, reproducible LoreGuard ZIP using only the standard library."""
from pathlib import Path
import argparse
import hashlib
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / "RestedXPLoreGuard"


def build(output_dir: Path) -> Path:
    toc = ADDON / "RestedXPLoreGuard.toc"
    content = toc.read_text(encoding="utf-8")
    version = re.search(r"^## Version: ([\d.]+)$", content, re.M).group(1)
    runtime = [line.strip() for line in content.splitlines()
               if line.strip() and not line.startswith("#")]
    names = [toc.name, *runtime, "README.md", "THIRD-PARTY-NOTICES.md", "LICENSE"]
    for name in names:
        if not (ADDON / name).is_file():
            raise FileNotFoundError(ADDON / name)
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"RestedXPLoreGuard-{version}-Forever.zip"
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(names):
            info = zipfile.ZipInfo(f"RestedXPLoreGuard/{name}", (2026, 10, 11, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, (ADDON / name).read_bytes())
    with zipfile.ZipFile(target) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {f"RestedXPLoreGuard/{name}" for name in names}
        for name in names:
            assert archive.read(f"RestedXPLoreGuard/{name}") == (ADDON / name).read_bytes()
    print(f"Built and verified: {target}")
    print(f"SHA256: {hashlib.sha256(target.read_bytes()).hexdigest()}")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "dist")
    build(parser.parse_args().output_dir)
