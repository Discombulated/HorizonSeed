"""Evaluate Poppler/OCR on the prepared sample. Requires RapidFuzz.

This compares text-bearing annotated blocks only. It does not measure policy
interpretation or certify independent adjudication of every annotation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import unicodedata
from rapidfuzz.distance import Levenshtein
from pdf_text_extraction import extract_pdf_text


def normalize(text):
    return ' '.join(unicodedata.normalize('NFC', text).split())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('sample', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    selection = json.loads((args.sample / 'selection.json').read_text(encoding='utf-8'))
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in selection['cases']:
            i = case['index']
            ref_bytes = (args.sample / f'{i:02d}.reference.txt').read_bytes()
            if hashlib.sha256(ref_bytes).hexdigest() != case['reference_sha256']:
                raise ValueError(f'reference hash mismatch: {i}')
            if hashlib.sha256((args.sample / f'{i:02d}.png').read_bytes()).hexdigest() != case['image_sha256']:
                raise ValueError(f'image hash mismatch: {i}')
            if hashlib.sha256((args.sample / f'{i:02d}.pdf').read_bytes()).hexdigest() != case['pdf_sha256']:
                raise ValueError(f'PDF hash mismatch: {i}')
            ref = normalize(ref_bytes.decode('utf-8'))
            result = extract_pdf_text(args.sample / f'{i:02d}.pdf', Path(tmp) / 'text.txt', document_id=f'case-{i}')
            pred = normalize(result['document_text'])
            rows.append({'index': i, 'image_path': case['image_path'], 'reference_characters': len(ref),
                         'character_edits': Levenshtein.distance(ref, pred), 'reference_words': len(ref.split()),
                         'word_edits': Levenshtein.distance(ref.split(), pred.split()),
                         'ocr_pages': result['ocr_pages'], 'manifest_complete': result['source_manifest']['complete']})
    totals = {k: sum(r[k] for r in rows) for k in ('reference_characters', 'character_edits', 'reference_words', 'word_edits')}
    totals['cer'] = totals['character_edits'] / totals['reference_characters']
    totals['wer'] = totals['word_edits'] / totals['reference_words']
    report = {'dataset_revision': selection['dataset_revision'], 'annotation_sha256': selection['annotation_sha256'],
              'selection': selection['selection'], 'input': 'raster PDF reconstructed from dataset images',
              'reference': 'external OmniDocBench text-bearing nonignored blocks in annotated order',
              'normalization': 'NFC and whitespace collapse', 'cases': rows, 'totals': totals}
    with args.output.open('x', encoding='utf-8') as out:
        json.dump(report, out, indent=2)
    print(json.dumps(totals))


if __name__ == '__main__':
    main()
