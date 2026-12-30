import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from tools.package import package, ROOT, SKILL


class ReleaseTest(unittest.TestCase):
    def test_both_downloads_include_the_repository_licence(self):
        licence = (ROOT / 'LICENSE').read_bytes()
        self.assertIn(b'MIT License', licence)
        self.assertIn('license: MIT', (SKILL / 'SKILL.md').read_text().split('---', 2)[1].splitlines())
        with TemporaryDirectory() as dest:
            install, examples = package(Path(dest))
            with ZipFile(install) as archive:
                self.assertEqual(archive.read('programmatic-music/LICENSE'), licence)
            with ZipFile(examples) as archive:
                self.assertEqual(archive.read('programmatic-music-examples/LICENSE'), licence)

    def test_skill_is_complete_and_contains_no_recordings(self):
        with TemporaryDirectory() as dest:
            install, examples = package(Path(dest))
            with ZipFile(install) as archive:
                expected = {str(p.relative_to(SKILL.parent)) for p in SKILL.rglob('*')
                            if p.is_file() and '__pycache__' not in p.parts and not p.name.startswith('.')}
                self.assertEqual(set(archive.namelist()), expected)
                self.assertIn('programmatic-music/SKILL.md', expected)
                self.assertTrue(all(Path(name).suffix in {'.md', '.py', '.yaml'} for name in expected - {'programmatic-music/LICENSE'}))
            with ZipFile(examples) as archive:
                folder = 'programmatic-music-examples/'
                names = {name.removeprefix(folder) for name in archive.namelist()}
                waves = json.loads(archive.read(folder + 'waves.js').decode().removeprefix('const waves = '))
                self.assertEqual(set(waves), {'chase-18', 'chase-27', 'ragtime-17', 'ragtime-42'})
                self.assertEqual(names, {'LICENSE', 'index.html', 'waves.js', 'source/requirements.txt',
                                         'source/chase.py', 'source/ragtime.py',
                                         *(name + '.m4a' for name in waves)})
                self.assertIsNone(archive.testzip())
