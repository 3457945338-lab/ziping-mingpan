#!/usr/bin/env python3
"""Start a local demo of Ziping Mingpan with a temporary database and random key."""
from __future__ import annotations

import os
import secrets
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
APP = ROOT / "server" / "app"


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8787
    with tempfile.TemporaryDirectory(prefix="ziping-demo-") as tmp:
        tmp_path = Path(tmp)
        os.environ.setdefault("ZIPING_ENV", "production")
        os.environ.setdefault("ZIPING_BIND_HOST", "127.0.0.1")
        os.environ.setdefault("ENABLE_LOCAL_BRIDGE", "0")
        os.environ.setdefault("G8_01_HASH_KEY", secrets.token_hex(32))
        os.environ.setdefault("G8_01_DB_PATH", str(tmp_path / "demo.sqlite3"))
        os.environ.setdefault("CODEX_ACCESS_LOG", str(tmp_path / "access.log"))
        os.environ.setdefault("RELVIEW_PUBLIC_BASE_URL", f"http://127.0.0.1:{port}")
        os.environ.setdefault("RELVIEW_PUBLIC_INDEXING", "0")
        os.environ.setdefault(
            "G8_04_CORPUS_MANIFEST",
            str(
                ROOT
                / "zhiming-data"
                / "g8-04-corpus-v2"
                / "manifests"
                / "corpus-v2-manifest.json"
            ),
        )
        sys.path.insert(0, str(APP))
        import serve_entry  # noqa: E402

        sys.argv = [str(APP / "serve_entry.py"), str(port)]
        try:
            serve_entry.main()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
