#!/usr/bin/env python3
"""Build a slim, production-ready deployment bundle outside the Git repository.

Includes ONLY:
- server/app/** and server/rules/** (excluding __pycache__, *.pyc, *.sqlite3, *.db, *.log, .env)
- deploy/wave5b-prod/*
- tools/g8_01_backup.py
- 4 lightweight runtime corpus items (5 files) from zhiming-data/g8-04-corpus-v2/

Refuses to write inside the Git repository, enforces hard exclusion assertions
and a 60 MB unpacked ceiling, emits a relative-path BUNDLE_MANIFEST.json, and
supports --self-check to verify cold production startup from an unpacked copy.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

MAX_BUNDLE_BYTES = 60 * 1024 * 1024
DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CORPUS_ROOT = DEFAULT_REPO_ROOT / "zhiming-data" / "g8-04-corpus-v2"

LIGHTWEIGHT_CORPUS_FILES = (
    "manifests/corpus-v2-manifest.json",
    "segments/segments.jsonl",
    "citations/citations.jsonl",
    "attribution/ATTRIBUTION.md",
    "attribution/NOTICE.jsonl",
)

FORBIDDEN_DIR_SEGMENTS = frozenset(
    {
        "docs",
        "tests",
        "facsimiles",
        "sample-audits",
        "normalized",
        "quarantine",
        "rendered",
        "raw",
        ".git",
        "__pycache__",
    }
)
FORBIDDEN_SUFFIXES = (
    ".pyc",
    ".pyo",
    ".sqlite",
    ".sqlite3",
    ".db",
    "-wal",
    "-shm",
    ".log",
    ".djvu",
    ".tif",
    ".tiff",
    ".tar",
    ".tar.gz",
    ".zip",
)


class BundleError(RuntimeError):
    """Raised when bundle validation or self-check fails."""


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _is_excluded_runtime_file(rel_posix: str) -> bool:
    lower = rel_posix.lower()
    parts = [part.lower() for part in rel_posix.split("/") if part]
    if any(part in FORBIDDEN_DIR_SEGMENTS for part in parts):
        return True
    if lower.startswith("deploy/t1026") or lower.startswith("server/systemd/"):
        return True
    if parts:
        filename = parts[-1]
        if not filename.endswith(".env.example") and (
            filename == ".env"
            or filename.startswith(".env.")
            or filename.endswith(".env")
        ):
            return True
    if lower.endswith(FORBIDDEN_SUFFIXES):
        return True
    return False


def assert_bundle_clean(entries: list[dict[str, Any]], total_bytes: int) -> None:
    if total_bytes <= 0:
        raise BundleError("瘦身部署包内容为空。")
    if total_bytes >= MAX_BUNDLE_BYTES:
        raise BundleError(
            f"瘦身部署包体积超限：{total_bytes} bytes >= {MAX_BUNDLE_BYTES} bytes。"
        )
    seen: set[str] = set()
    for item in entries:
        rel = str(item.get("path") or "")
        if not rel or ":" in rel or "\\" in rel or rel.startswith("/"):
            raise BundleError(f"清单包含非法或绝对路径：{rel}")
        parts = rel.split("/")
        if ".." in parts or "." in parts:
            raise BundleError(f"清单包含非法相对跳转：{rel}")
        if rel in seen:
            raise BundleError(f"清单包含重复路径：{rel}")
        seen.add(rel)
        if _is_excluded_runtime_file(rel):
            raise BundleError(f"硬排除断言失败，命中禁止打包内容：{rel}")


def _copy_entry(src: Path, dst_root: Path, rel_posix: str) -> dict[str, Any]:
    if not src.is_file():
        raise BundleError(f"缺少必需生产文件：{src}")
    if _is_excluded_runtime_file(rel_posix):
        raise BundleError(f"试图写入被禁止的文件：{rel_posix}")
    dst = dst_root / Path(*rel_posix.split("/"))
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return {
        "path": rel_posix,
        "bytes": dst.stat().st_size,
        "sha256": _sha256_file(dst),
    }


def _collect_server_files(repo_root: Path) -> list[tuple[Path, str]]:
    collected: list[tuple[Path, str]] = []
    for sub in ("app", "rules"):
        base = repo_root / "server" / sub
        if not base.is_dir():
            raise BundleError(f"缺少必需服务端目录：{base}")
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(repo_root).as_posix()
            if _is_excluded_runtime_file(rel):
                continue
            collected.append((path, rel))
    return collected


def build_bundle(
    out_dir: Path,
    *,
    repo_root: Path = DEFAULT_REPO_ROOT,
    corpus_root: Path = DEFAULT_CORPUS_ROOT,
    create_archive: bool = True,
) -> dict[str, Any]:
    repo_resolved = repo_root.resolve()
    out_resolved = out_dir.resolve()
    if out_resolved == repo_resolved or out_resolved.is_relative_to(repo_resolved):
        raise BundleError(
            "安全纪律拒绝：--out-dir 必须位于 Git 仓库目录之外，严禁把部署包写入仓库内。"
        )
    if not corpus_root.is_dir():
        raise BundleError(f"语料根目录不存在：{corpus_root}")

    bundle_dir = out_resolved / "bundle"
    if bundle_dir.exists():
        shutil.rmtree(bundle_dir)
    bundle_dir.mkdir(parents=True, exist_ok=True)

    entries: list[dict[str, Any]] = []

    # 1. Production runtime code, frontend assets, and rules under server/
    for src, rel in _collect_server_files(repo_resolved):
        entries.append(_copy_entry(src, bundle_dir, rel))

    # 2. Wave 5B production deployment templates
    deploy_dir = repo_resolved / "deploy" / "wave5b-prod"
    if not deploy_dir.is_dir():
        raise BundleError(f"缺少生产模板目录：{deploy_dir}")
    for path in sorted(deploy_dir.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(repo_resolved).as_posix()
        if _is_excluded_runtime_file(rel):
            continue
        entries.append(_copy_entry(path, bundle_dir, rel))

    # 3. Encrypted backup tool
    backup_tool = repo_resolved / "tools" / "g8_01_backup.py"
    entries.append(_copy_entry(backup_tool, bundle_dir, "tools/g8_01_backup.py"))

    # 4. Exactly the 4 lightweight corpus items (5 files)
    for rel_item in LIGHTWEIGHT_CORPUS_FILES:
        src = corpus_root / Path(*rel_item.split("/"))
        dst_rel = f"zhiming-data/g8-04-corpus-v2/{rel_item}"
        entries.append(_copy_entry(src, bundle_dir, dst_rel))

    entries.sort(key=lambda row: row["path"])
    total_bytes = sum(row["bytes"] for row in entries)
    assert_bundle_clean(entries, total_bytes)

    manifest_payload = {
        "schema": "ziping-prod-bundle-v1",
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "max_bytes_limit": MAX_BUNDLE_BYTES,
        "corpus_files": [
            f"zhiming-data/g8-04-corpus-v2/{item}" for item in LIGHTWEIGHT_CORPUS_FILES
        ],
        "excluded_rules": [
            "docs/",
            "tests/",
            "deploy/T1026*",
            "server/systemd/",
            "facsimiles/",
            "sample-audits/",
            "normalized/",
            "quarantine/",
            "rendered/",
            "raw/",
            ".git/",
            "__pycache__/",
            "*.pyc",
            "*.sqlite3/*.db/*.log/.env/.env.*/*.env (except *.env.example)",
        ],
        "files": entries,
    }
    manifest_path = bundle_dir / "BUNDLE_MANIFEST.json"
    manifest_path.write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    archive_path: Path | None = None
    archive_bytes = 0
    if create_archive:
        archive_path = out_resolved / "ziping-prod-bundle.tar.gz"
        with tarfile.open(archive_path, "w:gz") as tar:
            for item in entries:
                file_path = bundle_dir / Path(*item["path"].split("/"))
                tar.add(file_path, arcname=item["path"], recursive=False)
            tar.add(manifest_path, arcname="BUNDLE_MANIFEST.json", recursive=False)
        archive_bytes = archive_path.stat().st_size

    return {
        "ok": True,
        "bundle_dir": str(bundle_dir),
        "manifest_path": str(manifest_path),
        "archive_path": str(archive_path) if archive_path else None,
        "file_count": len(entries),
        "total_bytes": total_bytes,
        "total_mb": manifest_payload["total_mb"],
        "archive_bytes": archive_bytes,
        "archive_mb": round(archive_bytes / (1024 * 1024), 2) if archive_bytes else 0.0,
    }


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_get(opener: urllib.request.OpenerDirector, url: str) -> tuple[int, dict[str, str], bytes]:
    req = urllib.request.Request(url, method="GET")
    try:
        with opener.open(req, timeout=10) as resp:
            headers = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), headers, resp.read()
    except urllib.error.HTTPError as err:
        headers = {k.lower(): v for k, v in err.headers.items()}
        return int(err.code), headers, err.read()


def self_check_bundle(build_result: dict[str, Any]) -> dict[str, Any]:
    archive_raw = build_result.get("archive_path")
    bundle_dir = Path(build_result["bundle_dir"])
    with tempfile.TemporaryDirectory(prefix="ziping-bundle-selfcheck-") as tmp_root:
        tmp = Path(tmp_root)
        unpacked = tmp / "unpacked"
        unpacked.mkdir(parents=True, exist_ok=True)
        if archive_raw:
            archive_path = Path(archive_raw)
            with tarfile.open(archive_path, "r:gz") as tar:
                members = tar.getmembers()
                for member in members:
                    if not member.isfile():
                        continue
                    if member.name != "BUNDLE_MANIFEST.json" and _is_excluded_runtime_file(member.name):
                        raise BundleError(f"压缩包包含被禁止文件：{member.name}")
                    if ":" in member.name or "\\" in member.name or member.name.startswith("/") or ".." in member.name.split("/"):
                        raise BundleError(f"压缩包成员路径非法：{member.name}")
                tar.extractall(unpacked, filter="data")
        else:
            shutil.copytree(bundle_dir, unpacked, dirs_exist_ok=True)

        manifest_file = unpacked / "BUNDLE_MANIFEST.json"
        if not manifest_file.is_file():
            raise BundleError("解包后缺少 BUNDLE_MANIFEST.json。")
        manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        assert_bundle_clean(manifest["files"], int(manifest["total_bytes"]))
        for entry in manifest["files"]:
            target = unpacked / Path(*entry["path"].split("/"))
            if not target.is_file():
                raise BundleError(f"解包缺失文件：{entry['path']}")
            if _sha256_file(target) != entry["sha256"]:
                raise BundleError(f"解包文件 SHA-256 不一致：{entry['path']}")

        serve_py = unpacked / "server" / "app" / "serve.py"
        corpus_manifest = (
            unpacked
            / "zhiming-data"
            / "g8-04-corpus-v2"
            / "manifests"
            / "corpus-v2-manifest.json"
        )
        port = _find_free_port()
        env = os.environ.copy()
        env.update(
            {
                "PYTHONUTF8": "1",
                "NO_PROXY": "localhost,127.0.0.1",
                "ZIPING_ENV": "production",
                "ZIPING_BIND_HOST": "127.0.0.1",
                "G8_01_HASH_KEY": secrets.token_hex(32),
                "G8_01_DB_PATH": str(tmp / "coldstart.sqlite3"),
                "CODEX_ACCESS_LOG": str(tmp / "coldstart-access.log"),
                "G8_04_CORPUS_MANIFEST": str(corpus_manifest),
            }
        )
        env.pop("ENABLE_LOCAL_BRIDGE", None)

        proc = subprocess.Popen(
            [sys.executable, str(serve_py), str(port)],
            cwd=str(serve_py.parent),
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        base = f"http://127.0.0.1:{port}"
        try:
            deadline = time.monotonic() + 15.0
            ready = False
            while time.monotonic() < deadline:
                if proc.poll() is not None:
                    stderr_out = (proc.stderr.read() if proc.stderr else "").strip()
                    raise BundleError(
                        f"冷启动 serve.py 提前退出（rc={proc.returncode}）：{stderr_out}"
                    )
                try:
                    status, _, _ = _http_get(opener, base + "/preview/g6c/")
                    if status == 200:
                        ready = True
                        break
                except Exception:  # noqa: BLE001
                    time.sleep(0.2)
            if not ready:
                raise BundleError("冷启动 serve.py 超时未就绪。")

            s_home, h_home, b_home = _http_get(opener, base + "/preview/g6c/")
            if s_home != 200 or "隐私与免责声明" not in b_home.decode("utf-8"):
                raise BundleError(f"/preview/g6c/ 校验失败：status={s_home}")
            for required_header in (
                "x-content-type-options",
                "x-frame-options",
                "referrer-policy",
                "permissions-policy",
                "content-security-policy",
                "strict-transport-security",
            ):
                if required_header not in h_home:
                    raise BundleError(f"/preview/g6c/ 缺少安全头：{required_header}")

            s_priv, _, b_priv = _http_get(opener, base + "/preview/g6c/privacy")
            priv_text = b_priv.decode("utf-8")
            if s_priv != 200 or "隐私与免责声明" not in priv_text or "文化参考" not in priv_text:
                raise BundleError(f"/preview/g6c/privacy 校验失败：status={s_priv}")

            s_corpus, _, b_corpus = _http_get(opener, base + "/api/g8-04/corpus/summary")
            corpus_json = json.loads(b_corpus.decode("utf-8"))
            if (
                s_corpus != 200
                or corpus_json.get("available") is not True
                or corpus_json.get("segments_count") != 4732
                or corpus_json.get("citations_count") != 405
            ):
                raise BundleError(f"/api/g8-04/corpus/summary 校验失败：{corpus_json}")

            s_bridge, _, _ = _http_get(opener, base + "/bridge/health")
            if s_bridge != 404:
                raise BundleError(f"生产态 /bridge/health 应返回 404，实测 {s_bridge}")

            return {
                "ok": True,
                "home_status": s_home,
                "privacy_status": s_priv,
                "corpus_status": s_corpus,
                "corpus_available": corpus_json.get("available"),
                "segments_count": corpus_json.get("segments_count"),
                "citations_count": corpus_json.get("citations_count"),
                "bridge_status": s_bridge,
            }
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait(timeout=5)
            if proc.stdout:
                proc.stdout.close()
            if proc.stderr:
                proc.stderr.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="子平命盘 Wave 5B 去大样本瘦身生产部署包构建与冷启动自检工具"
    )
    parser.add_argument(
        "--out-dir",
        required=True,
        type=Path,
        help="输出目录（必须位于 Git 仓库之外）",
    )
    parser.add_argument(
        "--repo-root",
        type=Path,
        default=DEFAULT_REPO_ROOT,
        help="项目主仓根目录（默认自动定位）",
    )
    parser.add_argument(
        "--data-root",
        type=Path,
        default=DEFAULT_CORPUS_ROOT,
        help="古籍语料根目录（默认自动定位 zhiming-data/g8-04-corpus-v2）",
    )
    parser.add_argument(
        "--no-archive",
        action="store_true",
        help="仅输出瘦身目录，不生成 .tar.gz 压缩包",
    )
    parser.add_argument(
        "--self-check",
        action="store_true",
        help="在独立临时目录解包并以 production 模式拉起 serve.py 实测冷启动",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = build_bundle(
            args.out_dir,
            repo_root=args.repo_root,
            corpus_root=args.data_root,
            create_archive=not args.no_archive,
        )
        if args.self_check:
            result["self_check"] = self_check_bundle(result)
    except BundleError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001
        print(
            json.dumps({"ok": False, "error": "瘦身部署包构建失败。"}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
