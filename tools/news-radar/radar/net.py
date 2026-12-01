"""Network access: one place for TLS certificates, retries, decompression and snapshots.

macOS python.org builds ship without a certificate store, which broke last30days
(SSL: CERTIFICATE_VERIFY_FAILED). Using the certifi bundle fixes that without
changing any system setting.
"""
import gzip
import ssl
import time
import urllib.request
import zlib
from pathlib import Path

try:
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
    CERT_SOURCE = "certifi"
except ImportError:  # falls back to the system store; doctor reports it
    _CTX = ssl.create_default_context()
    CERT_SOURCE = "system"

UA = "Mozilla/5.0 (Macintosh) news-radar/0.1 (personal research, low volume)"


class FetchError(Exception):
    pass


def fetch(url, timeout=45, retries=1):
    """Return the response body as bytes, decompressed. Raises FetchError."""
    last = None
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=timeout, context=_CTX) as r:
                body = r.read()
                enc = (r.headers.get("Content-Encoding") or "").lower()
            if enc == "gzip" or body[:2] == b"\x1f\x8b":
                body = gzip.decompress(body)
            elif enc == "deflate":
                body = zlib.decompress(body)
            return body
        except Exception as e:  # network errors vary by platform; report them, never crash the run
            last = e
            if attempt < retries:
                time.sleep(2)
    raise FetchError(f"{type(last).__name__}: {str(last)[:160]}")


def save_snapshot(snap_dir, name, body):
    """Evidence vault: keep the exact bytes each claim was read from."""
    snap_dir = Path(snap_dir)
    snap_dir.mkdir(parents=True, exist_ok=True)
    path = snap_dir / name
    path.write_bytes(body)
    return str(path)


def fetch_curl(url, timeout=45):
    """For servers that send an incomplete certificate chain (hnx.vn): Python's certifi store rejects them, but the
    Mac's own curl (system keychain) completes the chain. Still verifies the certificate; nothing is switched off."""
    import subprocess
    try:
        r = subprocess.run(["/usr/bin/curl", "-sSL", "--fail", "-m", str(timeout), "-A", UA, url],
                           capture_output=True, timeout=timeout + 10)
    except Exception as e:
        raise FetchError(f"{type(e).__name__}: {str(e)[:160]}")
    if r.returncode != 0:
        raise FetchError(f"curl {r.returncode}: {r.stderr.decode('utf-8', 'replace')[:160]}")
    return r.stdout
