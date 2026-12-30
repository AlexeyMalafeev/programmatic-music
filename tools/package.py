"""Build the installable skill and the optional listening collection separately."""
import json
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/programmatic-music'
EXAMPLES = ROOT / 'examples'
PLAYER = EXAMPLES / 'listen'
FEATURED = {'chase': (18, 27), 'ragtime': (17, 42)}


def package(dest):
    dest.mkdir(parents=True, exist_ok=True)
    metadata = (SKILL / 'SKILL.md').read_text().split('---', 2)[1]
    version = re.search(r'^  version: "(\d+\.\d+\.\d+)"$', metadata, re.M).group(1)
    install = dest / f'programmatic-music-{version}.zip'
    collection = dest / f'programmatic-music-examples-{version}.zip'

    # Keep recordings and demo dependencies out of the installation.
    with ZipFile(install, 'w', ZIP_DEFLATED) as archive:
        for pattern in ('LICENSE', 'SKILL.md', 'agents/openai.yaml', 'references/*.md', 'scripts/*.py'):
            for path in sorted(SKILL.glob(pattern)):
                archive.write(path, path.relative_to(SKILL.parent))

    waves = json.loads((PLAYER / 'waves.js').read_text().removeprefix('const waves = '))
    selected = {}
    folder = 'programmatic-music-examples'
    with ZipFile(collection, 'w', ZIP_DEFLATED) as archive:
        archive.write(ROOT / 'LICENSE', f'{folder}/LICENSE')
        archive.write(PLAYER / 'index.html', f'{folder}/index.html')
        archive.write(EXAMPLES / 'requirements.txt', f'{folder}/source/requirements.txt')
        for cue, seeds in FEATURED.items():
            archive.write(EXAMPLES / f'{cue}.py', f'{folder}/source/{cue}.py')
            for seed in seeds:
                name = f'{cue}-{seed}'
                selected[name] = waves[name]
                archive.write(PLAYER / f'{name}.m4a', f'{folder}/{name}.m4a')
        archive.writestr(f'{folder}/waves.js', 'const waves = ' + json.dumps(selected) + '\n')
    return install, collection


if __name__ == '__main__':
    for output in package(ROOT / 'build'):
        print(output)
