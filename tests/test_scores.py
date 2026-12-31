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
import lantern
import phrase_audit
import pocket
import ragtime
import switchback


class ScoreTests(unittest.TestCase):
    def test_form_and_variation_in_each_family(self):
        # Compare the actual scored parts after removing uniform tempo and key changes.
        for make in (lambda s: chase.audit(chase.plan(s)),
                     lambda s: ragtime.Rag(s).write().audit,
                     lambda s: [part for _, part in switchback.plan(s)],
                     lambda s: pocket.audit(pocket.plan(s)),
                     lambda s: lantern.audit(lantern.plan(s))):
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

    def test_funk_backbeat_survives_break(self):
        for seed, lead, start in ((82, 'brass', 12), (41, 'clav', 8)):
            score = pocket.plan(seed)
            self.assertEqual([i for i, b in enumerate(score) if b.section == 'Break'],
                             list(range(start, start + 4)))
            self.assertEqual(score[4].lead, lead)
            self.assertEqual(score[4].melody, score[20].melody)
            self.assertEqual(score[0].bass, score[start].bass)
            mix = pocket.render(seed, score)
            self.assertEqual(mix.shape, (60 * pocket.SR, 2))
            self.assertTrue(0.2 < abs(mix).max() < 1)
            kit = pocket.kit(np.random.default_rng(seed))
            # The rim replaces the snare on two and four, still 9 ms behind the beat.
            mono = mix.mean(axis=1)
            for i, bar in enumerate(score):
                hit = kit['rim' if bar.section == 'Break' else 'snare'][:round(.03 * pocket.SR)]
                for beat in (1, 3):
                    at = round(((i * 4 + beat) * .6 + .009) * pocket.SR)
                    self.assertGreater(mono[at:at + len(hit)] @ hit / (hit @ hit), .15)

    def test_chamber_pulse_handover(self):
        for seed, wind, solo in ((25, 'flute', 'flute'), (34, 'clarinet', 'harp')):
            score = lantern.plan(seed)
            self.assertEqual([b.solo for b in score[4:24:8]], [wind, solo, 'flute'])
            self.assertEqual([b.pulse for b in score], ['harp'] * 12 + ['pizz'] * 8 + ['harp'] * 8)
            mix = lantern.render(seed, score)
            self.assertEqual(mix.shape, (58 * lantern.SR, 2))
            self.assertTrue(0.2 < abs(mix).max() < 1)
            # Two sways per bar, a second apart. Check the pitch of each low pluck
            # through both handovers. The last bar has just the final downbeat.
            mono = mix.mean(axis=1)
            t = np.arange(lantern.SR // 5) / lantern.SR
            for beat in range(55):
                bar = score[beat // 2]
                note = lantern.CHORDS[bar.chord][beat % 2]
                hz = 440 * 2 ** ((note - 69) / 12)
                at = beat * lantern.SR
                strength = abs(mono[at:at + len(t)] @ np.exp(2j * np.pi * hz * t)) / len(t)
                self.assertGreater(strength, .025, f'Seed {seed}, beat {beat + 1}')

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
