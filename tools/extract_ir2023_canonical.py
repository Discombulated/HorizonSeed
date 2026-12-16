#!/usr/bin/env python3
"""IR2023 canonical extraction using the exact NDS legacy Poppler method.

Method, matching the historical NDS extractor:
  pdftotext -layout -enc UTF-8, split on form feed, OCR pages with fewer
  than 40 stripped characters (pdftoppm 250 DPI + tesseract --psm 3 -l eng),
  join page strings with a blank line. No whitespace/Unicode normalisation.

Character counts and offsets are Unicode code-point counts/offsets into the
decoded UTF-8 text. No final newline is added or stripped; the ending is
exactly the end of the last page string and is recorded in the manifest.

Fail-closed: refuses canonical labelling unless PDF hash and recorded
environment versions match. --preliminary-no-ocr requires --preliminary.
Status vocabulary: FAILED, PRELIMINARY_NOT_CANONICAL, CANONICAL_CANDIDATE.
INDEPENDENTLY_REPRODUCED and FROZEN_CANONICAL are later human decisions,
never emitted by this script.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import locale
import os
import platform
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

EXPECTED_PDF_SHA256 = "50ac84def02a5cb9a488253a3f67af9a431de6f1580bc0766bf8726ad3c8ec5b"
EXPECTED_PDF_PAGES = 63
EXPECTED_PYTHON = "3.12.16"
EXPECTED_PACKAGES = {
    "poppler-utils": "26.01.0-2ubuntu0.3",
    "tesseract-ocr": "5.5.0-1build1",
    "tesseract-ocr-eng": "1:4.1.0-2build1",
}
MIN_PAGE_CHARS = 40
EXPECTED_OS_ID = "ubuntu"
EXPECTED_OS_VERSION_ID = "26.04"
EXPECTED_TOOL_VERSION_SUBSTRINGS = {
    "pdftotext": "26.01.0",
    "tesseract": "5.5.0",
}
ENCODING = "utf-8"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def run_text(cmd: list[str], timeout: int) -> str:
    return subprocess.run(
        cmd, check=True, capture_output=True, text=True,
        encoding=ENCODING, errors="strict", timeout=timeout,
    ).stdout


def package_version(name: str) -> str | None:
    result = subprocess.run(
        ["dpkg-query", "-W", "-f=${Version}", name],
        capture_output=True, text=True, encoding=ENCODING, timeout=30,
    )
    return result.stdout.strip() if result.returncode == 0 else None


def tool_version(cmd: list[str]) -> str | None:
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding=ENCODING,
            errors="replace", timeout=30,
        )
        text = (result.stdout + result.stderr).strip().splitlines()
        return text[0] if text else None
    except Exception:
        return None


def os_release() -> dict:
    data = {}
    try:
        for line in Path("/etc/os-release").read_text(encoding=ENCODING).splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                data[k] = v.strip().strip('"')
    except Exception:
        pass
    return data


def pdf_page_count(pdf_path: Path) -> int:
    for line in run_text(["pdfinfo", str(pdf_path)], 30).splitlines():
        if line.startswith("Pages:"):
            return int(line.split(":", 1)[1].strip())
    raise RuntimeError("pdfinfo did not report a page count")


def extract(pdf_path: Path, preliminary_no_ocr: bool):
    stdout = run_text(
        ["pdftotext", "-layout", "-enc", "UTF-8", str(pdf_path), "-"], 180)
    page_count = pdf_page_count(pdf_path)
    raw_pages = stdout.split("\f")
    raw_split_count = len(raw_pages)
    pages = list(raw_pages)
    trailing_empty_dropped = False
    if len(pages) > page_count and not pages[-1].strip():
        pages = pages[:-1]
        trailing_empty_dropped = True
    if len(pages) != page_count:
        raise RuntimeError(
            f"form-feed split anomaly: raw_splits={raw_split_count} "
            f"after_trailing_drop={len(pages)} pdf_pages={page_count}; "
            "refusing silent pad/truncate")
    split_audit = {
        "raw_form_feed_split_count": raw_split_count,
        "trailing_empty_split_dropped": trailing_empty_dropped,
        "page_count_after_split": len(pages),
        "pdf_pages": page_count,
    }

    ocr_audit: list[dict] = []
    with tempfile.TemporaryDirectory(prefix="ir2023-ocr-") as tmp:
        tmpdir = Path(tmp)
        for page_no, page_text in enumerate(pages, 1):
            stripped = len(page_text.strip())
            if stripped >= MIN_PAGE_CHARS:
                continue
            record = {
                "pdf_page": page_no,
                "reason": f"stripped text-layer chars {stripped} < {MIN_PAGE_CHARS}",
                "original_text_layer_chars": len(page_text),
                "original_text_layer_stripped_chars": stripped,
                "original_text_layer_sha256": sha256_bytes(page_text.encode(ENCODING)),
                "ocr_attempted": False,
                "ocr_chars": None,
                "ocr_stripped_chars": None,
                "ocr_sha256": None,
                "replacement_performed": False,
                "temp_image_name": f"page-{page_no}.png",
                "temp_image_sha256": None,
                "temp_image_retained": False,
            }
            if preliminary_no_ocr:
                record["reason"] += "; OCR skipped in preliminary-no-ocr mode"
                ocr_audit.append(record)
                continue
            prefix = tmpdir / f"page-{page_no}"
            image_path = prefix.with_suffix(".png")
            if image_path.exists():
                raise RuntimeError(f"temporary image already exists: {image_path.name}")
            run_text(
                ["pdftoppm", "-f", str(page_no), "-l", str(page_no),
                 "-r", "250", "-singlefile", "-png", str(pdf_path), str(prefix)], 90)
            record["temp_image_sha256"] = sha256_bytes(image_path.read_bytes())
            ocr = run_text(
                ["tesseract", str(image_path), "stdout", "--psm", "3", "-l", "eng"], 90)
            record.update({
                "ocr_attempted": True,
                "ocr_chars": len(ocr),
                "ocr_stripped_chars": len(ocr.strip()),
                "ocr_sha256": sha256_bytes(ocr.encode(ENCODING)),
            })
            if ocr.strip():
                pages[page_no - 1] = ocr
                record["replacement_performed"] = True
            ocr_audit.append(record)
    # TemporaryDirectory deletion removes PNGs; hashes above are the audit trail.
    return pages, ocr_audit, split_audit


def write_failed(out_dir: Path, reason: str, context: dict) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "status": "FAILED",
        "reason": reason,
        "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
        **context,
    }
    (out_dir / "ir2023-extraction-failed-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding=ENCODING)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", required=True)
    parser.add_argument("--out-dir", required=True)
    parser.add_argument("--preliminary", action="store_true",
                        help="smoke test only; output is NOT canonical")
    parser.add_argument("--preliminary-no-ocr", action="store_true",
                        help="requires --preliminary; skip OCR in smoke tests")
    parser.add_argument("--overwrite", action="store_true",
                        help="allow overwriting existing output artefacts")
    args = parser.parse_args()

    out_dir = Path(args.out_dir)
    started = datetime.now(timezone.utc).isoformat()
    script_sha = sha256_bytes(Path(__file__).read_bytes())
    base_context = {
        "started_at_utc": started,
        "script_sha256": script_sha,
        "argv": sys.argv,
        "workflow_identity": {
            k: os.environ.get(k) for k in (
                "GITHUB_WORKFLOW", "GITHUB_WORKFLOW_REF", "GITHUB_WORKFLOW_SHA",
                "GITHUB_SHA", "GITHUB_REF", "GITHUB_REPOSITORY",
                "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
        },
        "character_unit": "unicode_code_points",
    }
    if args.preliminary_no_ocr and not args.preliminary:
        reason = "--preliminary-no-ocr requires --preliminary; refusing canonical run without OCR"
        write_failed(out_dir, reason, base_context)
        print(f"FAILED: {reason}", file=sys.stderr)
        return 4

    pdf_path = Path(args.pdf)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "ir2023-preliminary" if args.preliminary else "ir2023-canonical-legacy-poppler"
    text_path = out_dir / f"{stem}.txt"
    manifest_path = out_dir / f"{stem}-manifest.json"
    if not args.overwrite and (text_path.exists() or manifest_path.exists()):
        reason = f"output artefacts already exist in {out_dir}; refusing overwrite"
        write_failed(out_dir, reason, base_context)
        print(f"FAILED: {reason}", file=sys.stderr)
        return 5

    try:
        pdf_sha = sha256_bytes(pdf_path.read_bytes())
    except Exception as exc:
        reason = f"preflight failed reading PDF: {type(exc).__name__}: {exc}"
        write_failed(out_dir, reason, base_context)
        print(f"FAILED: {reason}", file=sys.stderr)
        return 6
    if pdf_sha != EXPECTED_PDF_SHA256:
        reason = f"PDF hash mismatch: expected={EXPECTED_PDF_SHA256} actual={pdf_sha}"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 2

    try:
        pages_count = pdf_page_count(pdf_path)
    except Exception as exc:
        reason = f"preflight failed in pdfinfo page-count check: {type(exc).__name__}: {exc}"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 6
    if pages_count != EXPECTED_PDF_PAGES:
        reason = f"PDF page count mismatch: expected={EXPECTED_PDF_PAGES} actual={pages_count}"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 2

    python_version = platform.python_version()
    packages = {name: package_version(name) for name in EXPECTED_PACKAGES}
    osr = os_release()
    pdftotext_v = tool_version(["pdftotext", "-v"])
    tesseract_v = tool_version(["tesseract", "--version"])
    environment_match = (
        python_version == EXPECTED_PYTHON
        and packages == EXPECTED_PACKAGES
        and osr.get("ID") == EXPECTED_OS_ID
        and osr.get("VERSION_ID") == EXPECTED_OS_VERSION_ID
        and pdftotext_v is not None
        and EXPECTED_TOOL_VERSION_SUBSTRINGS["pdftotext"] in pdftotext_v
        and tesseract_v is not None
        and EXPECTED_TOOL_VERSION_SUBSTRINGS["tesseract"] in tesseract_v)
    if not environment_match and not args.preliminary:
        reason = (f"environment mismatch: python={python_version} "
                  f"expected={EXPECTED_PYTHON}; packages={packages} "
                  f"expected={EXPECTED_PACKAGES}")
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 3

    try:
        pages, ocr_audit, split_audit = extract(pdf_path, args.preliminary_no_ocr)
    except Exception as exc:
        reason = f"extraction failed: {type(exc).__name__}: {exc}"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 6

    document_text = "\n\n".join(pages)
    text_bytes = document_text.encode(ENCODING)
    text_sha = sha256_bytes(text_bytes)
    ocr_replaced = {r["pdf_page"] for r in ocr_audit if r["replacement_performed"]}

    offsets = []
    cursor = 0
    for page_no, page in enumerate(pages, 1):
        offsets.append({
            "pdf_page": page_no,
            "printed_page_label": None,
            "printed_page_label_verified": False,
            "printed_page_mapping_method": "not_verified; no fixed-offset derivation",
            "start_char": cursor,
            "end_char_exclusive": cursor + len(page),
            "page_chars": len(page),
            "page_sha256": sha256_bytes(page.encode(ENCODING)),
            "ocr_fallback_used": page_no in ocr_replaced,
            "separator_after": "\n\n" if page_no < len(pages) else "",
        })
        cursor += len(page) + (2 if page_no < len(pages) else 0)
    if cursor != len(document_text):
        reason = f"page offset accounting mismatch: {cursor} != {len(document_text)}"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 6

    text_path.write_bytes(text_bytes)
    if sha256_bytes(text_path.read_bytes()) != text_sha:
        reason = "manifest hash does not bind to emitted text bytes"
        write_failed(out_dir, reason, {**base_context, "pdf_sha256": pdf_sha})
        print(f"FAILED: {reason}", file=sys.stderr)
        return 6

    manifest = {
        "status": "PRELIMINARY_NOT_CANONICAL" if args.preliminary else "CANONICAL_CANDIDATE",
        "document": "Integrated Review Refresh 2023 (CP 811)",
        "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "script_sha256": script_sha,
        "argv": sys.argv,
        "workflow_identity": {
            k: os.environ.get(k) for k in (
                "GITHUB_WORKFLOW", "GITHUB_WORKFLOW_REF", "GITHUB_WORKFLOW_SHA",
                "GITHUB_SHA", "GITHUB_REF", "GITHUB_REPOSITORY",
                "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT")
        },
        "character_unit": "unicode_code_points",
        "offset_unit": "unicode_code_points_into_decoded_utf8_text",
        "final_newline_present": document_text.endswith("\n"),
        "ending_rule": "no final newline added or stripped; text ends exactly at end of last page string",
        "pdf_sha256": pdf_sha,
        "pdf_pages": pages_count,
        "method": "pdftotext -layout -enc UTF-8; form-feed page split; "
                  "OCR pages with <40 stripped chars via pdftoppm 250 DPI + "
                  "tesseract --psm 3 -l eng; join pages with blank line; "
                  "no whitespace/Unicode normalisation",
        "nds_basis": {
            "source_commit": "9370e3f33005af93ccb45b863e93a2e7dd31e310",
            "extractor_blob": "3f280ff01a9582c975fbd512ca646556551d445b",
            "canonical_chars": 63020,
            "canonical_sha256": "42863194f97078939b05e76f9f8e4c8cac831c7d660702991efaf762959b20cb",
        },
        "environment": {
            "os": platform.platform(),
            "runner_image_version": os.environ.get("ImageVersion"),
            "runner_os_image": os.environ.get("ImageOS"),
            "python": python_version,
            "expected_python": EXPECTED_PYTHON,
            "packages": packages,
            "expected_packages": EXPECTED_PACKAGES,
            "environment_match": environment_match,
            "os_release": osr,
            "expected_os": {"ID": EXPECTED_OS_ID, "VERSION_ID": EXPECTED_OS_VERSION_ID},
            "pdftotext_version": pdftotext_v,
            "tesseract_version": tesseract_v,
            "expected_tool_version_substrings": EXPECTED_TOOL_VERSION_SUBSTRINGS,
            "locale": locale.getlocale(),
            "subprocess_encoding": ENCODING,
        },
        "split_audit": split_audit,
        "ocr_pages": sorted(ocr_replaced),
        "ocr_audit": ocr_audit,
        "temp_image_policy": "deterministic page-<n>.png names in a temporary "
                             "directory; SHA-256 recorded per OCR page; "
                             "images deleted after OCR, not retained",
        "preliminary_no_ocr": bool(args.preliminary_no_ocr),
        "canonical_text_file": text_path.name,
        "canonical_text_chars": len(document_text),
        "canonical_text_bytes": len(text_bytes),
        "canonical_text_sha256": text_sha,
        "page_offsets": offsets,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding=ENCODING)
    print(json.dumps({k: manifest[k] for k in (
        "status", "pdf_sha256", "ocr_pages", "canonical_text_chars",
        "canonical_text_sha256")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
