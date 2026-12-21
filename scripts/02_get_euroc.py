#!/usr/bin/env python3
"""Download one EuRoC sequence without fetching the whole 12 GB archive.

The EuRoC dataset is now hosted by the ETH Research Collection only as one
zip per environment (machine_hall.zip is 12.7 GB). A zip keeps its central
directory at the end, so with HTTP range requests we can list the archive
and copy out only the members we need:

* <SEQ>.bag   (ROS 1 bag, ~1.6 GB for MH_05): downloaded in parallel chunks,
  resumable (chunks already on disk are skipped).
* ground truth: data.csv is read from the ASL-format <SEQ>.zip inside the outer
  zip (only that member is fetched if the inner zip is uncompressed;
  for machine_hall.zip it is deflated, so the 0.8 GB ASL zip is fetched).

Usage:
    python3 02_get_euroc.py --list
    python3 02_get_euroc.py --seq MH_05_difficult --out ~/datasets/euroc
"""
import argparse
import os
import shutil
import struct
import sys
import time
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor

MACHINE_HALL_URL = ("https://www.research-collection.ethz.ch/bitstreams/"
                    "7b2419c1-62b5-4714-b7f8-485e5fe3e5fe/download")
GT_MEMBER = "mav0/state_groundtruth_estimate0/data.csv"


def http_range(url, start, end, retries=5):
    """Bytes [start, end] inclusive."""
    for k in range(retries):
        try:
            req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if len(data) == end - start + 1:
                return data
        except Exception as e:  # network hiccup: retry
            print(f"\nretry {k + 1} for {start}-{end}: {e}", file=sys.stderr)
        time.sleep(2 * (k + 1))
    raise IOError(f"failed to fetch bytes {start}-{end}")


class HttpRangeFile:
    """Seekable read-only file over HTTP ranges, optionally a sub-window."""

    def __init__(self, url, base=0, size=None):
        if size is None:
            # HEAD returns no Content-Length here; a 1-byte range GET returns
            # "Content-Range: bytes 0-0/<total>".
            req = urllib.request.Request(url, headers={"Range": "bytes=0-0"})
            with urllib.request.urlopen(req) as r:
                url = r.geturl()
                cr = r.headers.get("Content-Range")
                if r.status != 206 or not cr:
                    sys.exit("server does not support HTTP range requests")
                size = int(cr.rsplit("/", 1)[1])
        self.url, self.base, self.size, self.pos = url, base, size, 0

    def seekable(self):
        return True

    def seek(self, off, whence=0):
        self.pos = {0: off, 1: self.pos + off, 2: self.size + off}[whence]
        return self.pos

    def tell(self):
        return self.pos

    def read(self, n=-1):
        if n is None or n < 0:
            n = self.size - self.pos
        n = min(n, self.size - self.pos)
        if n <= 0:
            return b""
        data = http_range(self.url, self.base + self.pos, self.base + self.pos + n - 1)
        self.pos += len(data)
        return data


def data_offset(f, info):
    """Absolute offset of a member's (compressed) data inside the archive."""
    f.seek(info.header_offset)
    hdr = f.read(30)
    name_len, extra_len = struct.unpack("<HH", hdr[26:30])
    return info.header_offset + 30 + name_len + extra_len


def parallel_download(f, start, length, dest, workers=6, chunk=8 << 20):
    """Download archive bytes [start, start+length) to dest, resumable."""
    parts_dir = dest + ".parts"
    os.makedirs(parts_dir, exist_ok=True)
    n = (length + chunk - 1) // chunk
    done = [0]

    def job(i):
        p = os.path.join(parts_dir, f"{i:06d}")
        a = start + i * chunk
        b = min(start + length, a + chunk) - 1
        if not (os.path.exists(p) and os.path.getsize(p) == b - a + 1):
            data = http_range(f.url, f.base + a, f.base + b)
            with open(p + ".tmp", "wb") as o:
                o.write(data)
            os.replace(p + ".tmp", p)
        done[0] += 1
        print(f"\r{os.path.basename(dest)}: {done[0]}/{n} chunks", end="", flush=True)

    with ThreadPoolExecutor(workers) as ex:
        list(ex.map(job, range(n)))
    print()
    with open(dest, "wb") as o:
        for i in range(n):
            with open(os.path.join(parts_dir, f"{i:06d}"), "rb") as p:
                shutil.copyfileobj(p, o)
    shutil.rmtree(parts_dir)


def fetch_member(f, info, dest, workers):
    if os.path.exists(dest) and os.path.getsize(dest) == info.file_size:
        print(f"skip (exists) {dest}")
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    off = data_offset(f, info)
    raw = dest + ".raw"
    parallel_download(f, off, info.compress_size, raw, workers)
    if info.compress_type == zipfile.ZIP_STORED:
        os.replace(raw, dest)
    elif info.compress_type == zipfile.ZIP_DEFLATED:
        d = zlib.decompressobj(-15)
        with open(raw, "rb") as i, open(dest, "wb") as o:
            for blk in iter(lambda: i.read(16 << 20), b""):
                o.write(d.decompress(blk))
            o.write(d.flush())
        os.remove(raw)
    else:
        sys.exit(f"unsupported compression {info.compress_type}")
    assert os.path.getsize(dest) == info.file_size, "size mismatch"
    print(f"ok {dest} ({info.file_size / 1e6:.1f} MB)")


def fetch_groundtruth(f, inner_info, dest, workers):
    """Get data.csv out of the ASL zip that sits inside the outer zip.

    If the inner zip is stored uncompressed, only data.csv is read via ranges.
    In machine_hall.zip it is deflate-compressed (cannot be random-accessed),
    so the whole ASL zip (~0.8 GB for MH_05) is downloaded and data.csv is
    extracted from it.
    """
    if os.path.exists(dest):
        print(f"skip (exists) {dest}")
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    if inner_info.compress_type == zipfile.ZIP_STORED:
        src = HttpRangeFile(f.url, base=f.base + data_offset(f, inner_info),
                            size=inner_info.file_size)
    else:
        local = os.path.join(os.path.dirname(dest).split("/asl/")[0],
                             os.path.basename(inner_info.filename))
        fetch_member(f, inner_info, local, workers)
        src = local
    with zipfile.ZipFile(src).open(GT_MEMBER) as s, open(dest, "wb") as o:
        shutil.copyfileobj(s, o)
    print(f"ok {dest}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default=MACHINE_HALL_URL)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--seq", default="MH_05_difficult")
    ap.add_argument("--out", default=os.path.expanduser("~/datasets/euroc"))
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--full-asl", action="store_true",
                    help="also download the whole ASL zip (images as PNG)")
    a = ap.parse_args()

    f = HttpRangeFile(a.url)
    print(f"archive size: {f.size / 1e9:.2f} GB")
    zf = zipfile.ZipFile(f)
    if a.list:
        for i in zf.infolist():
            print(f"{i.file_size / 1e6:10.1f} MB  type={i.compress_type}  {i.filename}")
        return
    members = {os.path.basename(i.filename): i for i in zf.infolist()
               if f"/{a.seq}/" in i.filename}
    out = os.path.join(a.out, a.seq)
    fetch_member(f, members[f"{a.seq}.bag"], os.path.join(out, f"{a.seq}.bag"), a.workers)
    fetch_groundtruth(f, members[f"{a.seq}.zip"],
                      os.path.join(out, "asl", GT_MEMBER), a.workers)
    if a.full_asl:
        fetch_member(f, members[f"{a.seq}.zip"], os.path.join(out, f"{a.seq}.zip"), a.workers)


if __name__ == "__main__":
    main()
