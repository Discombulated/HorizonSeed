"""Check source-file identity and split separation for evaluation manifests.

Each case needs source_file, source_sha256, page (1-based), and split.
Paths are relative to the manifest. This checks byte identity; equivalent PDFs
with different bytes require separate provenance review.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re


def verify(manifest, root):
    errors, splits, seen_pages = [], {}, set()
    for i, case in enumerate(manifest.get('cases', [])):
        digest = case.get('source_sha256'); name = case.get('source_file')
        page, split = case.get('page'), case.get('split')
        if (not isinstance(digest, str) or not re.fullmatch('[0-9a-f]{64}', digest)
            or not isinstance(name, str) or not name or type(page) is not int or page < 1
            or split not in ('development', 'validation', 'holdout')):
            errors.append({'case': i, 'reason': 'missing_or_invalid_source_identity'}); continue
        path = root / name
        if not path.is_file():
            errors.append({'case': i, 'reason': 'source_file_unavailable'}); continue
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            errors.append({'case': i, 'reason': 'source_hash_mismatch'}); continue
        splits.setdefault(digest, set()).add(split)
        key = (digest, page, split)
        if key in seen_pages: errors.append({'case': i, 'reason': 'duplicate_page'})
        seen_pages.add(key)
    if not manifest.get('cases'): errors.append({'reason': 'empty_manifest'})
    for digest, groups in splits.items():
        if len(groups) > 1: errors.append({'source_sha256': digest, 'reason': 'cross_split_document', 'splits': sorted(groups)})
    return {'pass': not errors, 'errors': errors, 'verified_documents': len(splits)}


def main():
    ap=argparse.ArgumentParser(description=__doc__); ap.add_argument('manifest', type=Path)
    a=ap.parse_args(); result=verify(json.loads(a.manifest.read_text(encoding='utf-8')), a.manifest.parent)
    print(json.dumps(result, indent=2)); raise SystemExit(0 if result['pass'] else 1)


if __name__ == '__main__': main()
