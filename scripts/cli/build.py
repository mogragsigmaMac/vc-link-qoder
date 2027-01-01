#!/usr/bin/env python3
"""Build and test the standalone vcl client, never the server or vcl-admin."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import sysconfig
import tempfile
import tomllib
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CLI = ROOT / "backend/vcl/adapters/cli"
VERSION = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())["project"][
    "version"
]
EMBED_URL = "https://www.python.org/ftp/python/3.14.11/python-3.14.11-embed-amd64.zip"
EMBED_SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def client_source(directory: Path) -> None:
    package = directory / "vcl/adapters/cli"
    package.mkdir(parents=True)
    for parent in (package.parent, package.parent.parent):
        (parent / "__init__.py").touch()
    for name in ("__init__", "client", "common", "main", "qa"):
        shutil.copyfile(CLI / f"{name}.py", package / f"{name}.py")
    (directory / "start.py").write_text(
        "from vcl.adapters.cli.main import run\nrun()\n", encoding="utf-8"
    )


def dependencies(work: Path, *target: str) -> None:
    requirements = work / "requirements.txt"
    subprocess.run(
        [
            "uv",
            "--no-config",
            "export",
            "--frozen",
            "--no-emit-project",
            "--output-file",
            requirements,
        ],
        cwd=HERE,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    subprocess.run(
        [
            "uv",
            "--no-config",
            "pip",
            "install",
            "--only-binary",
            ":all:",
            "--require-hashes",
            "--link-mode",
            "copy",
            "-r",
            requirements,
            *target,
        ],
        cwd=work,
        check=True,
    )


def build_mac(work: Path, bundle: Path) -> None:
    python = work / "env/bin/python"
    subprocess.run(
        ["uv", "--no-config", "venv", "--python", sys.executable, work / "env"],
        cwd=work,
        check=True,
    )
    dependencies(work, "--python", str(python))
    source = work / "source"
    client_source(source)
    subprocess.run(
        [
            python,
            "-I",
            "-m",
            "PyInstaller",
            "--onefile",
            "--noupx",
            "--name",
            "vcl",
            "--log-level",
            "WARN",
            "--paths",
            source,
            source / "start.py",
        ],
        cwd=work,
        env={**os.environ, "PYINSTALLER_CONFIG_DIR": str(work / "pyi")},
        check=True,
    )
    executable = bundle / "vcl"
    shutil.copy2(work / "dist/vcl", executable)
    subprocess.run(["codesign", "--verify", executable], check=True)
    listing = subprocess.check_output(
        [python.parent / "pyi-archive_viewer", "-lr", executable], text=True
    )
    if "vcl.adapters.cli.main" not in listing or any(
        name in listing
        for name in (
            "vcl.adapters.admin",
            "vcl.adapters.api",
            "vcl.db",
            "psycopg",
            "sqlalchemy",
        )
    ):
        raise RuntimeError("Unexpected client module inventory")
    licenses = bundle / "licenses"
    licenses.mkdir()
    shutil.copyfile(
        Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", licenses / "Python.txt"
    )
    site = python.parents[1] / "lib/python3.14/site-packages"
    for info in site.glob("*.dist-info"):
        for item in info.glob("*"):
            if item.name.lower().startswith(("licen", "copying")):
                dest = licenses / info.stem / item.name
                dest.parent.mkdir(parents=True, exist_ok=True)
                if item.is_dir():
                    shutil.copytree(item, dest)
                else:
                    shutil.copyfile(item, dest)


def build_windows(work: Path, bundle: Path, embed: Path | None) -> None:
    if embed is None:
        embed = work / "python-embed.zip"
        subprocess.run(
            [
                "curl",
                "--fail",
                "--silent",
                "--show-error",
                "--output",
                embed,
                "--max-time",
                "120",
                EMBED_URL,
            ],
            check=True,
        )
    if digest(embed) != EMBED_SHA256:
        raise RuntimeError("Windows embedded runtime SHA-256 mismatch")
    runtime = bundle / "_runtime"
    with zipfile.ZipFile(embed) as archive:
        archive.extractall(runtime)
    packages = runtime / "packages"
    dependencies(
        work,
        "--target",
        str(packages),
        "--python-platform",
        "x86_64-pc-windows-msvc",
        "--python-version",
        "3.14",
    )
    for directory in (packages / "bin", packages / "Scripts"):
        if directory.is_dir():
            shutil.rmtree(directory)
    (runtime / "python314._pth").write_text(
        "python314.zip\n.\npackages\n", encoding="ascii"
    )
    client_source(runtime)
    (bundle / "vcl.cmd").write_text(
        '@echo off\n"%~dp0_runtime\\python.exe" -I -B "%~dp0_runtime\\start.py" %*\nexit /b %errorlevel%\n',
        encoding="ascii",
        newline="\r\n",
    )
    if not (packages / "pydantic_core/_pydantic_core.cp314-win_amd64.pyd").is_file():
        raise RuntimeError("Missing Windows x64 extension")


def smoke(archive: Path, work: Path, windows: bool) -> None:
    check = work / "smoke"
    with zipfile.ZipFile(archive) as package:
        package.extractall(check)
    program = check / "vcl" / ("vcl.cmd" if windows else "vcl")
    if not windows:
        program.chmod(0o755)
    home = work / "empty-home"
    home.mkdir()
    env = {
        **os.environ,
        "VCL_API_KEY": "",
        "VCL_BASE_URL": "http://127.0.0.1:1",
        "HOME": str(home),
        "USERPROFILE": str(home),
        "NO_COLOR": "1",
    }
    for args, code in [(["--help"], 0), (["auth", "whoami", "--json"], 3)]:
        result = subprocess.run(
            [program, *args],
            cwd=home,
            env=env,
            capture_output=True,
            timeout=120,
            check=False,
            text=True,
        )
        if result.returncode != code:
            raise RuntimeError(
                f"vcl {args} exited {result.returncode}: {result.stderr}"
            )
        if code == 0 and "VC Link CLI" not in result.stdout:
            raise RuntimeError("Unrecognized vcl --help")
        if (
            code == 3
            and json.loads(result.stdout)["error"]["code"] != "UNAUTHENTICATED"
        ):
            raise RuntimeError("Unexpected error on empty profile")
        print(f"vcl {' '.join(args)}: exit {code} OK")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--windows-candidate",
        action="store_true",
        help="cross-build only; no native smoke",
    )
    parser.add_argument(
        "--embed",
        type=Path,
        help="existing official Windows embedded ZIP (checksum checked)",
    )
    parser.add_argument(
        "--output", type=Path, required=True, help="destination for ZIP and JSON"
    )
    args = parser.parse_args()
    if sys.version_info[:2] != (3, 14):
        parser.error("use CPython 3.14")
    windows = args.windows_candidate or sys.platform == "win32"
    native = sys.platform == "win32" and platform.machine().lower() in (
        "amd64",
        "x86_64",
    )
    if not (native or sys.platform == "darwin" or args.windows_candidate):
        parser.error(
            "native macOS or Windows x64 required; use --windows-candidate to cross-build"
        )
    system = "Windows" if windows else "macOS"
    arch = "x86_64" if windows else platform.machine()
    stem = f"vcl-{VERSION}-{system.lower()}-{arch}"
    out = args.output.resolve()
    if args.windows_candidate and out.is_relative_to(ROOT / "frontend/public"):
        parser.error(
            "untested cross-builds cannot go in the public downloads directory"
        )
    out.mkdir(parents=True, exist_ok=True)
    target, manifest = out / f"{stem}.zip", out / f"{stem}.json"
    if target.exists() or manifest.exists():
        parser.error("output already exists; choose a fresh directory")
    with tempfile.TemporaryDirectory(prefix="vcl-release-") as temp:
        work = Path(temp)
        bundle = work / "vcl"
        bundle.mkdir()
        shutil.copyfile(HERE / "install.txt", bundle / "README.txt")
        if windows:
            build_windows(work, bundle, args.embed)
        else:
            build_mac(work, bundle)
        archive = work / target.name
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as package:
            for item in sorted(bundle.rglob("*")):
                if item.is_file():
                    package.write(item, item.relative_to(work))
        if args.windows_candidate:
            print("CANDIDATE ONLY: Windows runtime not tested")
        else:
            smoke(archive, work, windows)
        data = {
            "kind": "cli",
            "native_smoke": not args.windows_candidate,
            "name": "vcl",
            "version": VERSION,
            "platform": system,
            "arch": arch,
            "filename": target.name,
            "url": f"/downloads/cli/{target.name}",
            "bytes": archive.stat().st_size,
            "sha256": digest(archive),
        }
        with target.open("xb") as f, archive.open("rb") as source:
            shutil.copyfileobj(source, f)
        with manifest.open("x", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        print(json.dumps(data))


if __name__ == "__main__":
    main()
