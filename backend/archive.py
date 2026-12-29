import io
import stat
import unicodedata
import zipfile
import zlib
from pathlib import PurePosixPath

from flask import abort

MB = 1024**2


def read_archive(data):
    files = {}
    seen = set()
    total = 0
    if len(data) > 10 * MB or not data.startswith(b"PK"):
        abort(400, "Choose a ZIP archive of at most 10 MB")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            if not 0 < len(z.filelist) <= 500:
                abort(400, "ZIP must contain 1 to 500 entries")
            for entry in z.infolist():
                name = unicodedata.normalize(
                    "NFC", entry.orig_filename.removesuffix("/")
                )
                parts = name.split("/")
                if (
                    len(name) > 220
                    or any(c in "\\:" or not c.isprintable() for c in name)
                    or any(
                        p in ("", ".", "..") or p.endswith((" ", ".")) for p in parts
                    )
                ):
                    abort(400, "Unsafe file path")
                key = name.casefold()
                if key in seen:
                    abort(400, "Duplicate ZIP path")
                seen.add(key)
                mode = stat.S_IFMT(entry.external_attr >> 16)
                if (
                    mode not in (0, stat.S_IFDIR if entry.is_dir() else stat.S_IFREG)
                    or entry.flag_bits & 1
                ):
                    abort(
                        400,
                        "Links, special files and encrypted entries are unsupported",
                    )
                total += entry.file_size
                if (
                    total > 24 * MB
                    or entry.file_size > 2 * MB
                    or entry.file_size > max(1, entry.compress_size) * 150
                ):
                    abort(400, "Archive exceeds extraction limits")
                if entry.compress_type not in [0, 8]:
                    abort(400, "Use ZIP store or deflate compression")
                if entry.is_dir():
                    continue
                if any(
                    p.lower()
                    in (".git", ".venv", "venv", "node_modules", ".env", "__pycache__")
                    or p.lower().startswith(".env.")
                    for p in parts
                ) or PurePosixPath(name).suffix.lower() in (
                    ".pem",
                    ".key",
                    ".exe",
                    ".so",
                    ".dll",
                    ".pyc",
                    ".pyd",
                    ".db",
                    ".sqlite",
                    ".sqlite3",
                    ".zip",
                    ".pth",
                ):
                    abort(
                        400,
                        "Remove environments, caches, databases, private keys, archives and compiled files before uploading",
                    )
                content = z.read(entry)
                if len(content) != entry.file_size:
                    abort(400, "Invalid entry size")
                files[name] = content
    except (
        zipfile.BadZipFile,
        EOFError,
        ValueError,
        NotImplementedError,
        RuntimeError,
        zlib.error,
        OverflowError,
        OSError,
    ):
        abort(400, "Damaged or unsupported ZIP")
    if not any(f.endswith(".py") for f in files):
        abort(422, "A Python project with .py source files is required")
    paths = {f.casefold() for f in files}
    if any(
        parent.as_posix().casefold() in paths
        for f in files
        for parent in PurePosixPath(f).parents
    ):
        abort(400, "Conflicting file and folder paths")
    if (
        all("/" in f for f in files)
        and len({f.split("/")[0] for f in files}) == 1
        and not any(f.count("/") == 1 and f.endswith("/__init__.py") for f in files)
    ):
        files = {k.split("/", 1)[1]: v for k, v in files.items()}
    return files
