"""Behaviour checks for the examples. Install examples/requirements.txt first."""
from contextlib import redirect_stdout
import io
from itertools import pairwise
import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'skills/programmatic-music/scripts'))
sys.path.insert(0, str(ROOT / 'examples'))
import chase
import phrase_audit
import ragtime
import switchback


class ScoreTests(unittest.TestCase):
    def test_form_and_variation_in_each_family(self):
        # Compare the actual scored parts after removing uniform tempo and key changes.
        for make in (lambda s: chase.audit(chase.plan(s)),
                     lambda s: ragtime.Rag(s).write().audit,
                     lambda s: [part for _, part in switchback.plan(s)]):
            signatures = set()
            for seed in range(64):
                stream = make(seed)
                self.assertEqual(stream, make(seed))
                events = [phrase_audit.phrase(p, i) for i, p in enumerate(stream)]
                signatures.add(tuple(p['Rhythm + intervals'] for p in events))
                self.assertGreater(len({p['Rhythm'] for p in events}), 1)
                self.assertGreater(len({p['Contour'] for p in events if p['Contour']}), 1)
            self.assertGreater(len(signatures), 8)

    def test_pursuit_handoff_and_return(self):
        route = [('pursuit', 2), ('overdrive', 4), ('pursuit', 2), ('escape', 2)]
        score = chase.plan(18, route)
        self.assertEqual([(p.state, p.visit) for p in score], [
            ('pursuit', 0), ('overdrive', 0), ('overdrive', 1), ('pursuit', 1), ('escape', 0)])
        for prev, nxt in pairwise(score):
            self.assertEqual(prev.next_state, nxt.state)
            for cell in [prev.lead, prev.bass, prev.keys]:
                self.assertTrue(all(t >= 0 and d > 0 and t + d <= 32 for t, d, _ in cell))
        with self.assertRaises(ValueError):
            chase.plan(18, [('pursuit', 3)])

    def test_ragtime_stop_is_in_both_hands(self):
        for seed in (17, 42):
            rag = ragtime.Rag(seed).write()
            with redirect_stdout(io.StringIO()):
                attacks, duration = rag.perform()
            gaps = []
            latest_release = 0
            for (at, _, gate, _), following in pairwise(attacks):
                latest_release = max(latest_release, at + gate)
                gaps.append((following[0] - latest_release, at))
            gap, start = max(gaps)
            self.assertGreater(gap, 1.5)
            self.assertTrue(duration/3 < start < duration * .8)
            self.assertTrue(all(21 <= note <= 108 for _, note, _, _ in attacks))

    def test_arcade_loop(self):
        for seed in (37, 96):
            score = switchback.plan(seed)
            self.assertEqual(score[0][1]['pitches'], score[24][1]['pitches'])
            self.assertEqual(score[0][1]['pitches'][0] - score[-1][1]['pitches'][-1], 1)
            mix = switchback.render(seed, score)
            self.assertEqual(mix.shape, (48 * switchback.SR, 2))
            self.assertTrue(0.2 < abs(mix).max() < 1)
            # Match the first 30 ms of each drum against the mix on all 128 beats.
            # Round absolute times since a beat lasts 16,537.5 samples at 44.1 kHz.
            mono = mix.mean(axis=1)
            kit = switchback.drums(seed)
            for beat in range(128):
                start = round(beat * switchback.SR * 60 / 160)
                instrument = 'snare' if beat % 2 else 'kick'
                hit = kit[instrument][:round(.03 * switchback.SR)]
                gain = (mono[start:start + len(hit)] @ hit) / (hit @ hit)
                self.assertGreater(gain, .2, f'Seed {seed}, beat {beat + 1}, {instrument}')

            step = abs(mix[-1] - mix[0]).max()
            self.assertLess(step, np.quantile(abs(np.diff(mix, axis=0)), .9))


if __name__ == '__main__':
    unittest.main()
