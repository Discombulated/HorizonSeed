"""Prepare the fixed external extraction sample. Requires Pillow and internet.

Downloads annotations and images to a new local directory. Review the dataset
terms before redistributing any source material.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
from PIL import Image

REV = 'aa1ee96d106dbe53d0ae59474d75c6e6d9b53fec'
ANNOTATION_SHA = 'a45cd84b04ad8b793e775089640e6b681209abea33ead54c1828ddca35fae496'
BASE = f'https://huggingface.co/datasets/opendatalab/OmniDocBench/resolve/{REV}/'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    raw = urlopen(BASE + 'OmniDocBench.json').read()
    if sha(raw) != ANNOTATION_SHA:
        raise ValueError('annotation hash mismatch')
    data = json.loads(raw)
    chosen = []
    for layout in ('single_column', 'double_column'):
        candidates = [d for d in data if d['page_info']['page_attribute'].get('language') == 'english'
                      and d['page_info']['page_attribute'].get('data_source') == 'academic_literature'
                      and d['page_info']['page_attribute'].get('layout') == layout
                      and sum(len(b.get('text') or '') for b in d['layout_dets'] if not b.get('ignore')) >= 500]
        chosen.extend(sorted(candidates, key=lambda d: d['page_info']['image_path'])[:4])
    if len(chosen) != 8:
        raise ValueError('expected eight cases')
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = {'dataset_revision': REV, 'annotation_sha256': ANNOTATION_SHA,
                'selection': 'First 4 English academic_literature pages with >=500 annotated text characters by image_path per single_column and double_column',
                'cases': []}
    for i, d in enumerate(chosen):
        name = d['page_info']['image_path']
        image = urlopen(BASE + 'images/' + quote(name)).read()
        image_path = args.output / f'{i:02d}.png'
        image_path.write_bytes(image)
        with Image.open(image_path) as im:
            im.convert('RGB').save(args.output / f'{i:02d}.pdf', resolution=150)
        blocks = sorted((b for b in d['layout_dets'] if not b.get('ignore') and b.get('text')
                         and isinstance(b.get('order'), (int, float))), key=lambda b: b['order'])
        ref = '\n'.join(b['text'] for b in blocks)
        (args.output / f'{i:02d}.reference.txt').write_text(ref, encoding='utf-8', newline='')
        manifest['cases'].append({'index': i, 'image_path': name, 'image_sha256': sha(image),
                                  'pdf_sha256': sha((args.output / f'{i:02d}.pdf').read_bytes()),
                                  'reference_sha256': sha(ref.encode()), 'blocks': len(blocks)})
    (args.output / 'selection.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
