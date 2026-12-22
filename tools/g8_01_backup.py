#!/usr/bin/env python3
"""Online encrypted SQLite backup, verification, and restore tool for G8-01.

Uses SQLite's online backup API (sqlite3.Connection.backup) into a short-lived
temporary snapshot, then encrypts with PBKDF2-HMAC-SHA256 (>= 200,000 iters)
and AES-256-GCM with the entire header bound as AAD.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import secrets
import sqlite3
import struct
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

MAGIC = b"ZPBK1"
FORMAT_VERSION = 1
MIN_ITERATIONS = 200_000
DEFAULT_ITERATIONS = 210_000
MIN_KEY_BYTES = 16
SALT_LEN = 16
NONCE_LEN = 12
TAG_LEN = 16
HEADER_STRUCT = struct.Struct(">5sBI16s12s")
SQLITE_HEADER = b"SQLite format 3\x00"


class BackupError(RuntimeError):
    """Safe error type whose message never leaks key material."""


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def _write_private_bytes(path: Path, data: bytes) -> None:
    """Create a new file atomically with 0o600 permissions to avoid umask windows."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    fd = os.open(str(path), flags, 0o600)
    try:
        handle = os.fdopen(fd, "wb")
    except Exception:
        os.close(fd)
        path.unlink(missing_ok=True)
        raise
    try:
        with handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
    except Exception:
        path.unlink(missing_ok=True)
        raise


def _load_key_material(key_env: str) -> bytes:
    env_name = (key_env or "ZIPING_BACKUP_KEY").strip()
    if not env_name:
        raise BackupError("密钥环境变量名不能为空。")
    raw = os.environ.get(env_name, "")
    cleaned = raw.rstrip("\r\n")
    key_bytes = cleaned.encode("utf-8")
    if len(key_bytes) < MIN_KEY_BYTES:
        raise BackupError(
            f"环境变量 {env_name} 缺失或长度不足 {MIN_KEY_BYTES} 字节，拒绝执行。"
        )
    return key_bytes


def _derive_aes_key(key_material: bytes, salt: bytes, iterations: int) -> bytes:
    if iterations < MIN_ITERATIONS:
        raise BackupError(f"密钥派生迭代次数不得低于 {MIN_ITERATIONS}。")
    kdf = PBKDF2HMAC(
        algorithm=hashes.SHA256(),
        length=32,
        salt=salt,
        iterations=iterations,
    )
    return kdf.derive(key_material)


def _check_sqlite_integrity(db_path: Path) -> None:
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute("PRAGMA integrity_check").fetchall()
    except sqlite3.DatabaseError as exc:
        raise BackupError("SQLite 数据库完整性检查失败。") from exc
    finally:
        conn.close()
    if rows != [("ok",)]:
        raise BackupError("SQLite PRAGMA integrity_check 未返回 ok。")


def _snapshot_sqlite(source_db: Path) -> bytes:
    if not source_db.is_file():
        raise BackupError(f"源数据库文件不存在：{source_db}")
    with tempfile.TemporaryDirectory(prefix="zpbk-snap-") as tmp_dir:
        snap_path = Path(tmp_dir) / "snapshot.sqlite3"
        src = sqlite3.connect(str(source_db))
        dst = sqlite3.connect(str(snap_path))
        try:
            src.backup(dst)
            dst.commit()
        except sqlite3.DatabaseError as exc:
            raise BackupError("SQLite 在线热备快照导出失败。") from exc
        finally:
            dst.close()
            src.close()
        _check_sqlite_integrity(snap_path)
        data = snap_path.read_bytes()
        if not data.startswith(SQLITE_HEADER):
            raise BackupError("快照文件头不符合 SQLite 格式。")
        return data


def _encrypt_payload(
    plaintext: bytes,
    key_material: bytes,
    *,
    iterations: int = DEFAULT_ITERATIONS,
) -> tuple[bytes, dict[str, Any]]:
    if iterations < MIN_ITERATIONS:
        raise BackupError(f"迭代次数不得低于 {MIN_ITERATIONS}。")
    salt = secrets.token_bytes(SALT_LEN)
    nonce = secrets.token_bytes(NONCE_LEN)
    header = HEADER_STRUCT.pack(MAGIC, FORMAT_VERSION, iterations, salt, nonce)
    aes_key = _derive_aes_key(key_material, salt, iterations)
    ciphertext = AESGCM(aes_key).encrypt(nonce, plaintext, header)
    return header + ciphertext, {
        "format": MAGIC.decode("ascii"),
        "version": FORMAT_VERSION,
        "iterations": iterations,
        "plaintext_bytes": len(plaintext),
        "encrypted_bytes": len(header) + len(ciphertext),
    }


def _decrypt_and_verify_bytes(blob: bytes, key_material: bytes) -> tuple[bytes, dict[str, Any]]:
    if len(blob) < HEADER_STRUCT.size + TAG_LEN:
        raise BackupError("备份文件过短或格式已损坏。")
    header = blob[: HEADER_STRUCT.size]
    ciphertext = blob[HEADER_STRUCT.size :]
    magic, version, iterations, salt, nonce = HEADER_STRUCT.unpack(header)
    if magic != MAGIC:
        raise BackupError("备份文件魔数不匹配，不是有效的 ZPBK1 加密备份。")
    if version != FORMAT_VERSION:
        raise BackupError(f"不支持的备份格式版本：{version}。")
    if iterations < MIN_ITERATIONS:
        raise BackupError(f"备份头迭代次数异常（<{MIN_ITERATIONS}），拒绝解密。")
    aes_key = _derive_aes_key(key_material, salt, iterations)
    try:
        plaintext = AESGCM(aes_key).decrypt(nonce, ciphertext, header)
    except InvalidTag as exc:
        raise BackupError("备份解密或完整性认证失败（密钥错误或密文已被篡改）。") from exc
    if not plaintext.startswith(SQLITE_HEADER):
        raise BackupError("解密内容不是有效的 SQLite 数据库文件。")
    return plaintext, {
        "format": magic.decode("ascii"),
        "version": version,
        "iterations": iterations,
        "plaintext_bytes": len(plaintext),
    }


def _verify_sidecar_sha256(backup_path: Path, actual_sha256: str) -> bool:
    sidecar = Path(str(backup_path) + ".sha256")
    if not sidecar.is_file():
        return False
    line = sidecar.read_text(encoding="utf-8").strip().splitlines()
    if not line:
        raise BackupError("配套 .sha256 校验文件为空。")
    expected = line[0].split()[0].strip().upper()
    if expected != actual_sha256:
        raise BackupError("备份文件 SHA-256 与配套 .sha256 校验文件不一致。")
    return True


def _prune_old_backups(out_dir: Path, retain: int) -> list[str]:
    if retain < 1:
        raise BackupError("--retain 必须为大于等于 1 的整数。")
    backups = sorted(
        out_dir.glob("*.zpbk"),
        key=lambda path: (path.stat().st_mtime_ns, path.name),
    )
    removed: list[str] = []
    excess = len(backups) - retain
    for old_path in backups[: max(0, excess)]:
        old_path.unlink(missing_ok=True)
        Path(str(old_path) + ".sha256").unlink(missing_ok=True)
        removed.append(old_path.name)
    return removed


def backup_database(
    db_path: Path,
    out_dir: Path,
    *,
    key_env: str = "ZIPING_BACKUP_KEY",
    retain: int = 14,
    iterations: int = DEFAULT_ITERATIONS,
) -> dict[str, Any]:
    key_material = _load_key_material(key_env)
    if retain < 1:
        raise BackupError("--retain 必须为大于等于 1 的整数。")
    out_dir.mkdir(parents=True, exist_ok=True)

    plaintext = _snapshot_sqlite(db_path)
    encrypted, meta = _encrypt_payload(plaintext, key_material, iterations=iterations)
    digest = _sha256_bytes(encrypted)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    name = f"{db_path.stem}-{stamp}-{secrets.token_hex(3)}.zpbk"
    target = out_dir / name
    tmp_path = out_dir / f".{name}.tmp-{os.getpid()}-{secrets.token_hex(2)}"
    try:
        _write_private_bytes(tmp_path, encrypted)
        os.replace(tmp_path, target)
    finally:
        tmp_path.unlink(missing_ok=True)

    sidecar = Path(str(target) + ".sha256")
    tmp_sidecar = out_dir / f".{sidecar.name}.tmp-{os.getpid()}-{secrets.token_hex(2)}"
    try:
        _write_private_bytes(tmp_sidecar, f"{digest}  {target.name}\n".encode("utf-8"))
        os.replace(tmp_sidecar, sidecar)
    finally:
        tmp_sidecar.unlink(missing_ok=True)

    pruned = _prune_old_backups(out_dir, retain)
    return {
        "ok": True,
        "action": "backup",
        "backup": str(target),
        "sha256_file": str(sidecar),
        "sha256": digest,
        "pruned": pruned,
        "retain": retain,
        **meta,
    }


def verify_backup(
    backup_path: Path,
    *,
    key_env: str = "ZIPING_BACKUP_KEY",
) -> dict[str, Any]:
    key_material = _load_key_material(key_env)
    if not backup_path.is_file():
        raise BackupError(f"备份文件不存在：{backup_path}")
    blob = backup_path.read_bytes()
    actual_sha256 = _sha256_bytes(blob)
    sidecar_checked = _verify_sidecar_sha256(backup_path, actual_sha256)
    plaintext, meta = _decrypt_and_verify_bytes(blob, key_material)
    with tempfile.TemporaryDirectory(prefix="zpbk-verify-") as tmp_dir:
        check_db = Path(tmp_dir) / "verify.sqlite3"
        _write_private_bytes(check_db, plaintext)
        _check_sqlite_integrity(check_db)
    return {
        "ok": True,
        "action": "verify",
        "backup": str(backup_path),
        "sha256": actual_sha256,
        "sidecar_checked": sidecar_checked,
        "integrity_check": "ok",
        **meta,
    }


def restore_backup(
    backup_path: Path,
    dest_path: Path,
    *,
    force: bool = False,
    key_env: str = "ZIPING_BACKUP_KEY",
) -> dict[str, Any]:
    key_material = _load_key_material(key_env)
    if not backup_path.is_file():
        raise BackupError(f"备份文件不存在：{backup_path}")
    if dest_path.exists() and not force:
        raise BackupError(
            f"目标文件已存在且未指定 --force，拒绝覆盖：{dest_path}"
        )
    blob = backup_path.read_bytes()
    actual_sha256 = _sha256_bytes(blob)
    sidecar_checked = _verify_sidecar_sha256(backup_path, actual_sha256)
    plaintext, meta = _decrypt_and_verify_bytes(blob, key_material)

    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_dest = dest_path.parent / f".{dest_path.name}.restore-{os.getpid()}-{secrets.token_hex(3)}"
    try:
        _write_private_bytes(tmp_dest, plaintext)
        _check_sqlite_integrity(tmp_dest)
        if force:
            Path(str(dest_path) + "-wal").unlink(missing_ok=True)
            Path(str(dest_path) + "-shm").unlink(missing_ok=True)
        os.replace(tmp_dest, dest_path)
    finally:
        tmp_dest.unlink(missing_ok=True)

    _check_sqlite_integrity(dest_path)
    return {
        "ok": True,
        "action": "restore",
        "backup": str(backup_path),
        "dest": str(dest_path),
        "sha256": actual_sha256,
        "sidecar_checked": sidecar_checked,
        "integrity_check": "ok",
        **meta,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="子平命盘 G8-01 SQLite 在线加密热备、校验与恢复工具"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_backup = sub.add_parser("backup", help="执行 SQLite 在线热备并加密输出")
    p_backup.add_argument("--db", required=True, type=Path, help="源 SQLite 数据库路径")
    p_backup.add_argument("--out-dir", required=True, type=Path, help="加密备份输出目录")
    p_backup.add_argument("--retain", type=int, default=14, help="保留最近 N 份备份（默认 14）")
    p_backup.add_argument(
        "--iterations",
        type=int,
        default=DEFAULT_ITERATIONS,
        help=f"PBKDF2 迭代次数（默认 {DEFAULT_ITERATIONS}，下限 {MIN_ITERATIONS}）",
    )
    p_backup.add_argument(
        "--key-env",
        default="ZIPING_BACKUP_KEY",
        help="读取备份密钥的环境变量名（默认 ZIPING_BACKUP_KEY）",
    )

    p_verify = sub.add_parser("verify", help="校验备份魔数、SHA-256、AES-GCM 认证与库完整性")
    p_verify.add_argument("--backup", required=True, type=Path, help="待校验的 .zpbk 备份文件")
    p_verify.add_argument(
        "--key-env",
        default="ZIPING_BACKUP_KEY",
        help="读取备份密钥的环境变量名（默认 ZIPING_BACKUP_KEY）",
    )

    p_restore = sub.add_parser("restore", help="解密并恢复备份到目标 SQLite 路径")
    p_restore.add_argument("--backup", required=True, type=Path, help="待恢复的 .zpbk 备份文件")
    p_restore.add_argument("--dest", required=True, type=Path, help="恢复目标 .sqlite3 路径")
    p_restore.add_argument("--force", action="store_true", help="允许覆盖已存在的目标文件")
    p_restore.add_argument(
        "--key-env",
        default="ZIPING_BACKUP_KEY",
        help="读取备份密钥的环境变量名（默认 ZIPING_BACKUP_KEY）",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "backup":
            result = backup_database(
                args.db,
                args.out_dir,
                key_env=args.key_env,
                retain=args.retain,
                iterations=args.iterations,
            )
        elif args.command == "verify":
            result = verify_backup(args.backup, key_env=args.key_env)
        elif args.command == "restore":
            result = restore_backup(
                args.backup,
                args.dest,
                force=args.force,
                key_env=args.key_env,
            )
        else:
            raise BackupError(f"未知子命令：{args.command}")
    except BackupError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    except Exception:  # noqa: BLE001
        print(
            json.dumps({"ok": False, "error": "备份工具执行失败。"}, ensure_ascii=False),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
