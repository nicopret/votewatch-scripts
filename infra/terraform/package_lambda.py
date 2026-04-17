import base64
import hashlib
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path


def read_query():
    return json.load(sys.stdin)


def fail(message):
    print(json.dumps({"error": message}))
    raise SystemExit(1)


def build_source_code_hash(repo_root: Path, handler_path: Path, lib_path: Path, requirements: Path) -> str:
    digest = hashlib.sha256()

    inputs = [handler_path]
    if requirements.exists():
        inputs.append(requirements)
    inputs.extend(path for path in sorted(lib_path.rglob("*")) if path.is_file())

    for file_path in inputs:
        digest.update(str(file_path.relative_to(repo_root)).replace("\\", "/").encode("utf-8"))
        digest.update(b"\0")
        digest.update(file_path.read_bytes())
        digest.update(b"\0")

    return base64.b64encode(digest.digest()).decode("utf-8")


def package_lambda(handler_path: Path, build_dir: Path, output_path: Path, requirements: Path):
    repo_root = handler_path.parents[2]
    lib_path = repo_root / "lib"
    if not handler_path.exists():
        fail(f"Lambda handler not found: {handler_path}")
    if handler_path.name != "handler.py":
        fail(f"Lambda handler filename must be handler.py: {handler_path}")
    if not lib_path.exists():
        fail(f"Shared library directory not found: {lib_path}")

    if build_dir.exists():
        shutil.rmtree(build_dir)
    build_dir.mkdir(parents=True, exist_ok=True)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    shutil.copy2(handler_path, build_dir / "handler.py")
    shutil.copytree(lib_path, build_dir / "lib", dirs_exist_ok=True)

    if requirements.exists():
        command = [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-r",
            str(requirements),
            "--target",
            str(build_dir),
            "--upgrade",
        ]
        try:
            subprocess.run(command, check=True, capture_output=True, text=True)
        except subprocess.CalledProcessError as exc:
            details = exc.stderr.strip() or exc.stdout.strip() or str(exc)
            fail(f"Failed to install Lambda dependencies: {details}")

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in sorted(build_dir.rglob("*")):
            if file_path.is_file():
                archive.write(file_path, file_path.relative_to(build_dir))

    return {
        "output_path": str(output_path),
        "source_code_hash": build_source_code_hash(repo_root, handler_path, lib_path, requirements),
    }


def main():
    query = read_query()
    handler_path = Path(query["handler_path"]).resolve()
    build_dir = Path(query["build_dir"]).resolve()
    output_path = Path(query["output_path"]).resolve()
    requirements = Path(query["requirements"]).resolve()

    print(json.dumps(package_lambda(handler_path, build_dir, output_path, requirements)))


if __name__ == "__main__":
    main()
