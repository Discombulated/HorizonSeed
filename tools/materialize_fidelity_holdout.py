"""Materialize the frozen selection using pinned external annotations.

Requires Pillow and internet access. Writes source material to a new local
directory. Review dataset terms before redistribution.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen
from PIL import Image


def sha(data): return hashlib.sha256(data).hexdigest()


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('selection', type=Path); ap.add_argument('annotations', type=Path)
    ap.add_argument('output', type=Path)
    a=ap.parse_args()
    sel=json.loads(a.selection.read_text(encoding='utf-8')); raw=a.annotations.read_bytes()
    if sha(raw) != sel['annotation_sha256']: raise ValueError('annotation hash mismatch')
    data={d['page_info']['image_path']:d for d in json.loads(raw)}
    a.output.mkdir(parents=True,exist_ok=False)
    base=f"https://huggingface.co/datasets/opendatalab/OmniDocBench/resolve/{sel['dataset_revision']}/"
    cases=[]
    for i,c in enumerate(sel['cases']):
        name=c['image_path']; img=urlopen(base+'images/'+quote(name)).read()
        p=a.output/f'{i:02d}.png'; p.write_bytes(img)
        pdf=a.output/f'{i:02d}.pdf'
        with Image.open(p) as im: im.convert('RGB').save(pdf,resolution=150)
        blocks=sorted((b for b in data[name]['layout_dets'] if not b.get('ignore') and b.get('text')
                       and isinstance(b.get('order'),(int,float))),key=lambda b:b['order'])
        ref='\n'.join(b['text'] for b in blocks)
        (a.output/f'{i:02d}.reference.txt').write_text(ref,encoding='utf-8',newline='')
        cases.append({'index':i,'image_path':name,'image_sha256':sha(img),'reference_sha256':sha(ref.encode()),
                      'pdf_sha256':sha(pdf.read_bytes()),'blocks':len(blocks)})
    (a.output/'selection.json').write_text(json.dumps({**sel,'cases':cases},indent=2),encoding='utf-8')


if __name__ == '__main__': main()
