"""Compare text-layer readers. Agreement is not adjudicated accuracy.

Requires PyMuPDF and RapidFuzz. OCR pages are excluded and reported separately.
"""
import argparse
import hashlib
import json
from pathlib import Path
import unicodedata
import pymupdf
from rapidfuzz.distance import Levenshtein


def norm(s):
    return ' '.join(unicodedata.normalize('NFC', s).split())


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('pdf', type=Path); ap.add_argument('run', type=Path); ap.add_argument('output', type=Path)
    a = ap.parse_args()
    raw = a.pdf.read_bytes()
    manifest = json.loads((a.run/'source-manifest.json').read_text(encoding='utf-8'))
    if hashlib.sha256(raw).hexdigest() != manifest['pdf_sha256']:
        raise ValueError('PDF hash mismatch')
    text = (a.run/'source-text.txt').read_bytes().decode('utf-8')
    if hashlib.sha256(text.encode()).hexdigest() != manifest['text_sha256']:
        raise ValueError('text hash mismatch')
    pages=text.split('\f'); rows=[]; ocr=[]
    with pymupdf.open(stream=raw, filetype='pdf') as doc:
        for row in manifest['pages']:
            i=row['page']-1
            if row['method'] != 'pdftotext':
                ocr.append(i+1); continue
            ref=norm(doc[i].get_text(sort=True)); pred=norm(pages[i])
            rows.append({'page':i+1,'reference_characters':len(ref),
                         'character_edits':Levenshtein.distance(ref,pred)})
    n=sum(r['reference_characters'] for r in rows); e=sum(r['character_edits'] for r in rows)
    result={'purpose':'reader agreement only; PyMuPDF is not ground truth',
            'pymupdf_version':pymupdf.VersionBind,'pdf_sha256':manifest['pdf_sha256'],
            'excluded_ocr_pages':ocr,'pages':rows,'reference_characters':n,
            'character_edits':e,'relative_character_distance':e/n if n else None}
    with a.output.open('x',encoding='utf-8') as f: json.dump(result,f,indent=2)
    print({'pages':len(rows),'character_edits':e,'reference_characters':n})


if __name__ == '__main__': main()
