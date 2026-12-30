"""Rebuild the six listening tests and compare their foreground parts."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np
from scipy.io import wavfile

HERE = Path(__file__).resolve().parent
AUDIT = HERE.parent / 'skills/programmatic-music/scripts/phrase_audit.py'
BUILD = HERE.parent / 'build'
TAKES = {'chase': (18, 27), 'ragtime': (17, 42), 'switchback': (37, 96)}


def preview(wav, target):
    """Encode a listening copy on macOS and extract waveform heights."""
    rate, samples = wavfile.read(wav)
    blocks = np.array_split(samples.astype(float), 144)
    heights = np.sqrt([np.mean(chunk ** 2) for chunk in blocks])
    with tempfile.TemporaryDirectory() as work:
        path = Path(work) / target.name
        subprocess.run(['afconvert', '-f', 'm4af', '-d', 'aac', '-b', '192000',
                        str(wav), str(path)], check=True)
        target.write_bytes(path.read_bytes())
    return dict(duration=round(len(samples) / rate, 4),
                peaks=np.rint(heights / heights.max() * 100).astype(int).tolist())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previews', action='store_true',
                        help='Replace the listening copies and waveform data using macOS afconvert')
    args = parser.parse_args()
    BUILD.mkdir(exist_ok=True)
    waves = {}
    for cue, seeds in TAKES.items():
        reports = []
        for seed in seeds:
            base = f'{cue}-{seed}'
            subprocess.run([sys.executable, str(HERE / f'{cue}.py'), '--seed', str(seed),
                            '--out', str(BUILD / base)], check=True)
            reports.append(str(BUILD / f'{base}.json'))
            if args.previews:
                waves[base] = preview(BUILD / f'{base}.wav', HERE / 'listen' / f'{base}.m4a')
        subprocess.run([sys.executable, str(AUDIT), *reports], check=True)
    if args.previews:
        (HERE / 'listen/waves.js').write_text('const waves = ' + json.dumps(waves) + '\n')


if __name__ == '__main__':
    main()
