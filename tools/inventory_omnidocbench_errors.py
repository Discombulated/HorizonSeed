"""Categorize exposed-page discrepancies without treating them as adjudicated.

Requires RapidFuzz. Input extraction files are produced by the earlier run.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from rapidfuzz.distance import Levenshtein


def norm(s):
    return ' '.join(unicodedata.normalize('NFC', s).split())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('annotations', type=Path)
    ap.add_argument('sample', type=Path)
    ap.add_argument('output', type=Path)
    a = ap.parse_args()
    selection = json.loads((a.sample/'selection.json').read_text(encoding='utf-8'))
    raw = a.annotations.read_bytes()
    if hashlib.sha256(raw).hexdigest() != selection['annotation_sha256']:
        raise ValueError('annotation hash mismatch')
    data = {d['page_info']['image_path']: d for d in json.loads(raw)}
    rows = []
    for case in selection['cases']:
        i = case['index']; page = data[case['image_path']]
        blocks = sorted((b for b in page['layout_dets'] if not b.get('ignore')
                         and b.get('text') and isinstance(b.get('order'), (int, float))),
                        key=lambda b: b['order'])
        ref = norm(' '.join(b['text'] for b in blocks))
        pred = norm((a.sample/f'{i:02d}.extracted.txt').read_text(encoding='utf-8'))
        edits = Counter(op.tag for op in Levenshtein.editops(ref, pred))
        positions = []
        for b in blocks:
            pos = pred.find(norm(b['text']))
            if pos >= 0: positions.append(pos)
        inversions = sum(x > y for j,x in enumerate(positions) for y in positions[j+1:])
        rows.append({'index': i, 'image_path': case['image_path'],
                     'character_edits': dict(edits), 'reference_characters': len(ref),
                     'annotated_block_types': dict(Counter(b['category_type'] for b in page['layout_dets'])),
                     'text_blocks': len(blocks), 'exact_blocks_found': len(positions),
                     'unmatched_text_blocks': len(blocks)-len(positions),
                     'exact_block_order_inversions': inversions,
                     'qualifier_blocks': sum(bool(re.search(r'\b(if|unless|except|provided that|subject to)\b', b['text'], re.I)) for b in blocks),
                     'nontext_annotation_types': dict(Counter(b['category_type'] for b in page['layout_dets'] if not b.get('text')))})
    with a.output.open('x', encoding='utf-8') as out:
        json.dump({'scope':'exposed diagnostic only', 'method':'NFC whitespace; character edit operations from reference to OCR; exact block matches are order indicators only', 'pages':rows}, out, indent=2)


if __name__ == '__main__': main()
