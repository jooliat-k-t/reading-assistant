"""Keep book PDFs in Supabase Storage, so they survive a redeploy.

The local uploads/ folder is only a cache: Render wipes it on every deploy,
Supabase keeps the original. If SUPABASE_URL is not set, everything stays local.
"""
import uuid
from pathlib import Path

import httpx

import config

TIMEOUT_SECONDS = 60.0  # a 50 MB upload on a slow connection needs time


def is_enabled() -> bool:
    return bool(config.SUPABASE_URL and config.SUPABASE_SECRET_KEY)


def _object_url(book_id: str) -> str:
    # e.g. https://abcd.supabase.co/storage/v1/object/books/3f2a....pdf
    return f"{config.SUPABASE_URL}/storage/v1/object/{config.SUPABASE_BUCKET}/{book_id}.pdf"


def _auth_headers() -> dict[str, str]:
    key = config.SUPABASE_SECRET_KEY
    return {"apikey": key, "Authorization": f"Bearer {key}"}


def _is_not_found(response: httpx.Response) -> bool:
    """True only when Supabase means "this file does not exist".

    Supabase answers 400 (or 404) with a JSON body. Only "NoSuchKey" means the file
    is missing. "NoSuchBucket" means a wrong bucket name OR a wrong key, a setup
    mistake that must raise an error, not look like a missing file.
    """
    if response.status_code not in (400, 404):
        return False
    try:
        body = response.json()
    except ValueError:                       # body is not JSON
        return False
    return isinstance(body, dict) and body.get("code") == "NoSuchKey"


def upload_pdf(book_id: str, path: Path) -> None:
    """Copy a local PDF to the bucket. Raises httpx.HTTPError if it fails."""
    if not is_enabled():
        return
    response = httpx.post(
        _object_url(book_id),
        headers={**_auth_headers(), "Content-Type": "application/pdf", "x-upsert": "true"},
        content=path.read_bytes(),
        timeout=TIMEOUT_SECONDS,
    )
    response.raise_for_status()


def download_pdf(book_id: str, path: Path) -> bool:
    """Save the bucket's copy to path. Returns False if the bucket has no such file."""
    if not is_enabled():
        return False
    response = httpx.get(_object_url(book_id), headers=_auth_headers(), timeout=TIMEOUT_SECONDS)
    if _is_not_found(response):
        return False
    response.raise_for_status()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Write to a unique temp name first, then rename: a half-written PDF is never used,
    # and two downloads of the same book at once can't mix their bytes.
    partial = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
    try:
        partial.write_bytes(response.content)
        partial.replace(path)
    finally:
        partial.unlink(missing_ok=True)   # only left over if something failed
    return True


def delete_pdf(book_id: str) -> None:
    """Remove the bucket's copy. Already gone counts as success."""
    if not is_enabled():
        return
    response = httpx.delete(_object_url(book_id), headers=_auth_headers(), timeout=TIMEOUT_SECONDS)
    if not _is_not_found(response):
        response.raise_for_status()


if __name__ == "__main__":
    # Self-test: upload, download and delete a tiny file. Run: python storage.py
    import tempfile

    if not is_enabled():
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SECRET_KEY in backend/.env first.")
    with tempfile.TemporaryDirectory() as folder:
        original = Path(folder) / "original.pdf"
        original.write_bytes(b"%PDF-1.4 storage self-test")
        upload_pdf("selftest", original)
        copy = Path(folder) / "copy.pdf"
        same = download_pdf("selftest", copy) and copy.read_bytes() == original.read_bytes()
        print("uploaded and downloaded:", same)
        delete_pdf("selftest")
        print("deleted:", not download_pdf("selftest", copy))
