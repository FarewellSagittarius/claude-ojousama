"""Grade all clips from archived ungraded sources. Optional --out DIR stages a review.
python scripts/tone.py [--check] [--clips] [--out DIR] [name ...]
"""
import argparse
import json
import shutil
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
import palette

R = Path(__file__).resolve().parents[1]
A = R / 'assets/clips'


def originals(rel):
    flat = rel.replace('/', '__')
    for sub in ['blink_src/'+rel, 'relight_bak/'+flat, 'tone_bak/'+flat]:
        source = R/'outputs'/sub
        if source.exists():
            return source
    source.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(A/rel, source)
    return source


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('names', nargs='*')
    ap.add_argument('--out', type=Path, default=A)
    ap.add_argument('--check', action='store_true')
    ap.add_argument('--clips', action='store_true')
    ap.add_argument('--jobs', type=int, default=2)
    args = ap.parse_args()
    loops = json.loads((A/'clips.json').read_text('utf-8'))
    trans = json.loads((A/'trans/trans.json').read_text('utf-8'))
    names = set(args.names)
    unknown = names - loops.keys() - trans.keys()
    if unknown:
        ap.error(f'Unknown clips: {unknown}')

    def render(key):
        meta = trans[key] if key in trans else loops[key]
        rel = ('trans/' if key in trans else '')+key+'.webm'
        dst = args.out/rel
        if args.check:
            frames = palette.decode(dst, meta)
            v = np.array([palette.measure(f, round(meta['scale_vs_sprite']*460))[1] for f in frames])
            face = v[:, :3] @ palette.W
            print(f'{key:28} hair {np.nanmedian(v[:,3]):5.1f} face {np.nanmedian(face):5.1f} '
                  f'range {np.nanpercentile(face,95)-np.nanpercentile(face,5):4.1f}', flush=True)
            return
        frames = palette.decode(originals(rel), meta)
        if meta.get('world') and meta.get('matte') != 'crop':      # old full-canvas mattes only
            from walk_edges import restore
            frames = restore(key, frames, meta)
        elif meta.get('world'):                                     # crop mattes: only the teal hair shadows
            from walk_edges import cool_hair
            frames = cool_hair(frames)
        tmp = dst.with_suffix('.tmp.webm')
        graded = palette.grade(frames, meta, key)
        if key not in trans and not key.startswith('act_') and not meta.get('world'):
            graded = palette.hair_lock(graded)      # loops: hair mean held at the keyframe's (12-15, ponder)
        palette.encode(tmp, graded, meta['fps'])
        tmp.replace(dst)
        print(key, flush=True)

    keys = [k for k in [*loops, *trans] if
            (not args.clips or k in trans or k.startswith('act_')) and
            (not names or k in names or (not args.check and
             (names.intersection(k.split('__')) or ('idle' in names and k.startswith('act_')))))]
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(render, keys))


if __name__ == '__main__':
    main()
