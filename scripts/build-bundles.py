"""Build deterministic, credential-free Skill archives and validate local CLI releases."""

import hashlib
import io
import json
import re
import tempfile
import zipfile
from pathlib import Path

FRONT = Path(__file__).resolve().parents[1] / "frontend"
DOWNLOADS = FRONT / "public/downloads"


def publish(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_bytes() == content:
        return
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as out:
        out.write(content)
    staged = Path(out.name)
    staged.chmod(0o644)
    staged.replace(path)


def skill(name: str) -> dict:
    source = (FRONT / "src/skills" / name / "SKILL.md").read_bytes()
    if not source.startswith(f"---\nname: {name}\ndescription: ".encode()) or re.search(
        rb"vcl_[A-Za-z0-9]{8}_[\w-]{43}", source
    ):
        raise ValueError(f"Invalid metadata or embedded credential: {name}")
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        entry = zipfile.ZipInfo(f"{name}/SKILL.md")
        entry.create_system = 3
        entry.external_attr = 0o100644 << 16
        archive.writestr(entry, source, compress_type=zipfile.ZIP_DEFLATED)
    data = output.getvalue()
    filename = f"{name}.zip"
    publish(DOWNLOADS / "skills" / filename, data)
    return {
        "kind": "skill",
        "name": name,
        "version": "1.1.0" if name == "vc-link" else "1.0.0",
        "platform": "all",
        "arch": "all",
        "filename": filename,
        "url": f"/downloads/skills/{filename}",
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def cli(sidecar: Path) -> dict:
    item = json.loads(sidecar.read_text(encoding="utf-8"))
    filename = item["filename"]
    if (
        not re.fullmatch(r"vcl-[a-zA-Z0-9_.-]+\.zip", filename)
        or item.get("native_smoke") is not True
        or item["kind"] != "cli"
        or item["name"] != "vcl"
        or item["platform"] not in ("macOS", "Windows")
        or item["arch"] not in {"x86_64", "arm64"}
        or filename != f"vcl-{item['version']}-{item['platform'].lower()}-{item['arch']}.zip"
        or sidecar.name != filename.replace(".zip", ".json")
        or not item["version"]
        or item["url"] != f"/downloads/cli/{filename}"
    ):
        raise ValueError(f"Invalid CLI metadata: {sidecar.name}")
    path = sidecar.with_name(filename)
    if path.is_symlink() or not zipfile.is_zipfile(path) or path.stat().st_size != item["bytes"]:
        raise ValueError(f"Missing or incomplete archive: {filename}")
    with path.open("rb") as handle:
        digest = hashlib.sha256()
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest() != item["sha256"]:
        raise ValueError(f"Checksum mismatch: {filename}")
    return item


if __name__ == "__main__":
    bundles = [skill(n) for n in ("vc-link", "vc-link-pm", "vc-link-dev", "vc-link-qa")]
    directory = DOWNLOADS / "cli"
    for archive in directory.glob("*.zip"):
        if not archive.with_suffix(".json").is_file():
            raise ValueError(f"CLI archive without a release manifest: {archive.name}")
    bundles.extend(cli(p) for p in sorted(directory.glob("*.json")))
    publish(FRONT / "src/generated/bundles.json", json.dumps(bundles, indent=2).encode() + b"\n")
    print("Downloads:", ", ".join(b["filename"] for b in bundles))
