#!/usr/bin/env python3
"""Build a filtered Tachimanga/Mihon index.pb from upstream Keiyoushi repo.

Zero third-party dependencies (Python 3.9+ stdlib only).
Preserves Keiyoushi's signingKeyFingerprint and raw extension protobuf entries verbatim.
"""

from __future__ import annotations

import argparse
import datetime
import gzip
import json
import pathlib
import ssl
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = (
    "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"
)


def read_varint(buf: bytes, pos: int) -> tuple[int, int]:
    val = 0
    shift = 0
    while True:
        b = buf[pos]
        pos += 1
        val |= (b & 0x7F) << shift
        if not (b & 0x80):
            return val, pos
        shift += 7


def encode_varint(val: int) -> bytes:
    if val < 0:
        raise ValueError("Negative varint not supported")
    out = bytearray()
    while True:
        b = val & 0x7F
        val >>= 7
        if val:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def encode_field(fn: int, wt: int, val) -> bytes:
    tag = encode_varint((fn << 3) | wt)
    if wt == 0:
        return tag + encode_varint(val)
    if wt in (1, 5):
        return tag + val
    if wt == 2:
        raw = val.encode("utf-8") if isinstance(val, str) else val
        return tag + encode_varint(len(raw)) + raw
    raise ValueError(f"Unsupported wire type {wt}")


def parse_proto(buf: bytes) -> list[tuple[int, int, object]]:
    pos = 0
    n = len(buf)
    fields: list[tuple[int, int, object]] = []
    while pos < n:
        tag, pos = read_varint(buf, pos)
        fn = tag >> 3
        wt = tag & 7
        if wt == 0:
            val, pos = read_varint(buf, pos)
        elif wt == 1:
            val = buf[pos : pos + 8]
            pos += 8
        elif wt == 2:
            ln, pos = read_varint(buf, pos)
            val = buf[pos : pos + ln]
            pos += ln
        elif wt == 5:
            val = buf[pos : pos + 4]
            pos += 4
        else:
            raise ValueError(f"Unsupported wire type {wt} at offset {pos}")
        fields.append((fn, wt, val))
    return fields


def decode_extension(raw_ext: bytes) -> dict:
    sub = parse_proto(raw_ext)
    info = {
        "name": "",
        "pkg": "",
        "version": "",
        "apk_url": "",
        "jar_url": "",
        "icon_url": "",
        "base_urls": [],
    }
    for fn, wt, val in sub:
        if fn == 1 and wt == 2:
            info["name"] = val.decode("utf-8", errors="replace")
        elif fn == 2 and wt == 2:
            info["pkg"] = val.decode("utf-8", errors="replace")
        elif fn == 3 and wt == 2:
            for ufn, uwt, uval in parse_proto(val):
                if uwt == 2:
                    s = uval.decode("utf-8", errors="replace")
                    if s.endswith(".apk"):
                        info["apk_url"] = s
                    elif s.endswith(".jar"):
                        info["jar_url"] = s
                    elif ufn == 2:
                        info["icon_url"] = s
        elif fn == 6 and wt == 2:
            info["version"] = val.decode("utf-8", errors="replace")
        elif fn == 8 and wt == 2:
            for sfn, swt, sval in parse_proto(val):
                if sfn in (4, 5) and swt == 2:
                    u = sval.decode("utf-8", errors="replace").strip()
                    if u.startswith("http") and u not in info["base_urls"]:
                        info["base_urls"].append(u)
    return info


def fetch_upstream(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
    return gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw


def head_ok(url: str, ctx: ssl.SSLContext) -> tuple[bool, str]:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=10, context=ctx) as resp:
            return True, str(resp.status)
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:
        return False, str(e)[:60]


def verify_output(pb_path: pathlib.Path, expected_fp: str, expected_pkgs: list[str]) -> None:
    raw = pb_path.read_bytes()
    if raw[:2] != b"\x1f\x8b":
        raise RuntimeError("Output index.pb is not gzip-compressed")
    decoded = gzip.decompress(raw)
    top = parse_proto(decoded)
    fp = ""
    ext_bytes = b""
    for fn, wt, val in top:
        if fn == 3 and wt == 2:
            fp = val.decode("utf-8")
        elif fn == 101 and wt == 2:
            ext_bytes = val
    if fp != expected_fp:
        raise RuntimeError(f"Signing fingerprint mismatch: {fp} != {expected_fp}")
    ext_entries = parse_proto(ext_bytes)
    actual_pkgs = [decode_extension(v)["pkg"] for fn, wt, v in ext_entries if fn == 1 and wt == 2]
    if actual_pkgs != expected_pkgs:
        raise RuntimeError(f"Extension list mismatch: got {len(actual_pkgs)}, expected {len(expected_pkgs)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Build custom filtered Keiyoushi index.pb")
    parser.add_argument("--config", default="sources.json", help="Path to whitelist JSON")
    parser.add_argument("--output", default="index.pb", help="Output index.pb path")
    parser.add_argument("--manifest", default="SOURCES.md", help="Generated Markdown summary")
    parser.add_argument("--check", action="store_true", help="Verify APK/JAR download links via HTTP HEAD")
    args = parser.parse_args()

    base_dir = pathlib.Path(__file__).resolve().parent
    cfg_path = (base_dir / args.config) if not pathlib.Path(args.config).is_absolute() else pathlib.Path(args.config)
    out_path = (base_dir / args.output) if not pathlib.Path(args.output).is_absolute() else pathlib.Path(args.output)
    md_path = (base_dir / args.manifest) if not pathlib.Path(args.manifest).is_absolute() else pathlib.Path(args.manifest)

    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    upstream_url = cfg["upstream_url"]
    repo_name = cfg.get("repo_name", "Custom CN Manga")
    repo_short = cfg.get("repo_short_name", "CNM")

    # Preserve configured order
    ordered_items: list[tuple[str, str, str]] = []
    seen_pkgs: set[str] = set()
    for cat, entries in cfg["categories"].items():
        for item in entries:
            pkg = item["pkg"].strip()
            if pkg not in seen_pkgs:
                seen_pkgs.add(pkg)
                ordered_items.append((cat, pkg, item.get("label", "")))

    print(f"Fetching upstream: {upstream_url}")
    pb_data = fetch_upstream(upstream_url)
    top_fields = parse_proto(pb_data)

    upstream_fp = ""
    ext_container = b""
    for fn, wt, val in top_fields:
        if fn == 3 and wt == 2:
            upstream_fp = val.decode("utf-8")
        elif fn == 101 and wt == 2:
            ext_container = val

    if not upstream_fp or not ext_container:
        print("ERROR: Failed to locate signingKeyFingerprint or extensions in upstream index.pb", file=sys.stderr)
        return 1

    ext_map: dict[str, tuple[bytes, dict]] = {}
    for fn, wt, val in parse_proto(ext_container):
        if fn == 1 and wt == 2:
            info = decode_extension(val)
            ext_map[info["pkg"]] = (val, info)

    kept_bytes = bytearray()
    kept_infos: list[tuple[str, str, dict]] = []
    missing_pkgs: list[str] = []

    for cat, pkg, label in ordered_items:
        if pkg in ext_map:
            raw_ext, info = ext_map[pkg]
            kept_bytes.extend(encode_field(1, 2, raw_ext))
            kept_infos.append((cat, label, info))
        else:
            missing_pkgs.append(pkg)

    if missing_pkgs:
        print(f"WARNING: {len(missing_pkgs)} package(s) not found upstream: {missing_pkgs}", file=sys.stderr)

    # Rebuild top-level protobuf preserving original signingKeyFingerprint and metadata
    rebuilt_top = bytearray()
    for fn, wt, val in top_fields:
        if fn == 1 and wt == 2:
            rebuilt_top.extend(encode_field(1, 2, repo_name))
        elif fn == 2 and wt == 2:
            rebuilt_top.extend(encode_field(2, 2, repo_short))
        elif fn == 101 and wt == 2:
            rebuilt_top.extend(encode_field(101, 2, bytes(kept_bytes)))
        else:
            rebuilt_top.extend(encode_field(fn, wt, val))

    # Deterministic gzip mtime=0 so Git diffs stay clean when content is unchanged
    compressed = gzip.compress(bytes(rebuilt_top), compresslevel=9, mtime=0)
    out_path.write_bytes(compressed)

    # Round-trip decode verification
    verify_output(out_path, upstream_fp, [info["pkg"] for _, _, info in kept_infos])
    print(
        f"OK: Generated {out_path} ({len(compressed)} bytes gzip, {len(kept_infos)} extensions, "
        f"fp={upstream_fp[:12]}...)"
    )

    # Optional APK/JAR link check
    link_ok_count = 0
    link_total = 0
    if args.check:
        ctx = ssl.create_default_context()
        urls = []
        for _, _, info in kept_infos:
            if info["apk_url"]:
                urls.append((info["pkg"], "APK", info["apk_url"]))
            if info["jar_url"]:
                urls.append((info["pkg"], "JAR", info["jar_url"]))
        link_total = len(urls)
        failed = []
        with ThreadPoolExecutor(max_workers=16) as pool:
            futs = {pool.submit(head_ok, u, ctx): (pkg, kind, u) for pkg, kind, u in urls}
            for fut in as_completed(futs):
                pkg, kind, u = futs[fut]
                ok, status = fut.result()
                if ok:
                    link_ok_count += 1
                else:
                    failed.append((pkg, kind, status, u))
        print(f"Link check: {link_ok_count}/{link_total} APK/JAR URLs reachable")
        if failed:
            for pkg, kind, status, u in failed:
                print(f"  FAIL {pkg} [{kind}]: {status} ({u})", file=sys.stderr)
            return 2

    # Generate human-readable manifest
    now_utc = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# {repo_name}",
        "",
        f"- 最近生成时间：{now_utc}",
        f"- 包含插件数：{len(kept_infos)} 个（上游：`{upstream_url}`）",
        f"- 签名指纹（原样保留 Keiyoushi）：`{upstream_fp}`",
        "",
    ]
    current_cat = None
    for cat, label, info in kept_infos:
        if cat != current_cat:
            current_cat = cat
            lines.append(f"## {cat}")
            lines.append("")
            lines.append("| 名称 | 说明 | 版本 | 包名 |")
            lines.append("|---|---|---|---|")
        lines.append(f"| {info['name']} | {label} | v{info['version']} | `{info['pkg']}` |")
    lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"OK: Wrote manifest {md_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
