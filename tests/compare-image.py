#!/usr/bin/env -S python3 -B
"""Compare matched generated PNGs; pixel metrics do not certify semantic quality."""
import sys
sys.dont_write_bytecode = True
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image


def compare(reference, candidate):
    records=[]
    for size in (512,1024):
        for index in (1,2,3):
            name=f'{size}-{index}.png'
            left=reference/name
            right=candidate/name
            with Image.open(left) as image:
                image.load()
                a=np.asarray(image.convert('RGB'),dtype=np.float64)
            with Image.open(right) as image:
                image.load()
                b=np.asarray(image.convert('RGB'),dtype=np.float64)
            if a.shape!=b.shape or a.shape!=(size,size,3):
                raise ValueError(f'Unexpected dimensions: {name}')
            mse=float(np.mean((a-b)**2))
            records.append({'name':name,'reference_sha256':hashlib.sha256(left.read_bytes()).hexdigest(),
                'candidate_sha256':hashlib.sha256(right.read_bytes()).hexdigest(),
                'identical':bool(np.array_equal(a,b)), 'mae':float(np.mean(np.abs(a-b))),
                'psnr_db':float(10*np.log10(255**2/mse)) if mse else None,
                'candidate_pixel_std':float(b.std())})
    return {'reference':str(reference),'candidate':str(candidate),'records':records,
            'note':'Pixel similarity is meaningful for unchanged conditioning; encoder replacement can legitimately change composition. Semantic review is separate.'}


if __name__=='__main__':
    if len(sys.argv)!=3:
        raise SystemExit('Usage: compare-image.py REFERENCE_DIRECTORY CANDIDATE_DIRECTORY')
    print(json.dumps(compare(Path(sys.argv[1]),Path(sys.argv[2])),indent=2))
