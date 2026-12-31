"""Pocket Change. A one-minute funk cue at 100 BPM with a lightly swung sixteenth."""
import argparse
import json
from pathlib import Path
from random import Random
from typing import NamedTuple

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
TAU = 2 * np.pi
# Bass root, compact electric piano voicing, and pitches for the soloist.
CHORDS = {
    'e': (28, (55, 59, 62, 66), (64, 67, 69, 71, 74, 76)),
    'A': (33, (55, 59, 61, 66), (64, 67, 69, 71, 73, 76)),
    'C': (36, (55, 59, 62, 64), (64, 67, 71, 72, 74, 76)),
    'D': (38, (54, 57, 60, 64), (62, 66, 67, 69, 72, 74)),
    'f': (30, (57, 61, 64, 68), (61, 64, 66, 69, 73, 76)),
    'B': (35, (57, 60, 63, 66), (63, 66, 69, 71, 72, 75)),
}

# Sixteenths and semitones above the bass root. The octave pop falls just before two.
HOOK = ((0, 0), (3, 12), (5, 10), (6, 7), (8, 0), (11, 3), (12, 4), (14, 7))
ANSWERS = (
    ((0, 0), (2, 7), (5, 10), (7, 12), (10, 7), (14, 0)),
    ((0, 0), (3, 12), (4, 10), (6, 7), (10, 0), (13, 7), (15, 10)),
    ((0, 0), (6, 7), (7, 10), (8, 12), (11, 7), (14, 10)),
)
# Each lead gesture pairs an attack with an index into the chord's solo pitches.
RIFF = ((2, 3), (3, 4), (6, 3), (8, 1), (11, 0))
FLICK = ((0, 0), (2, 1), (3, 3), (6, 4), (9, 3), (10, 2), (14, 1))
RISE = ((0, 0), (3, 1), (5, 2), (6, 3), (10, 4), (14, 5))
FALL = ((1, 5), (4, 4), (7, 3), (10, 1), (11, 2), (14, 0))
SHORT = ((6, 1), (7, 2), (10, 3))
PUNCH = ((3, 3), (6, 1), (12, 0))
HOLD = ((0, 5), (10, 3), (14, 1))


class Bar(NamedTuple):
    section: str
    chord: str
    bass: tuple
    lead: str
    melody: tuple
    kicks: tuple
    chops: tuple


def plan(seed):
    band, lines = Random(f'band/{seed}'), Random(f'lines/{seed}')
    first = band.choice(('brass', 'clav'))
    other = 'clav' if first == 'brass' else 'brass'
    theme = RIFF if first == 'brass' else FLICK
    middle = [('Bridge', 'CDef'), ('Break', 'eeAe')]
    if first == 'clav':
        middle.reverse()
    form = [('Pickup', 'eeAe'), ('Head', 'eeAB'), *middle,
            ('Exchange', band.choice(('eAeB', 'eACB'))), ('Return', 'eeAB')]
    result = []
    for section, changes in form:
        for i, chord in enumerate(changes):
            lead = first
            if section == 'Bridge':
                lead, move = other, (HOLD, RISE, lines.choice((FALL, HOLD)), SHORT)[i]
                bass = ((0, 0), (6, 7), (8, 12), (12, 7))
            elif section == 'Break':
                lead, move = other, ((), SHORT, (), lines.choice((RISE, FALL)))[i]
                bass = HOOK if i == 0 else lines.choice(ANSWERS)
            else:
                bass = HOOK if i == 0 else lines.choice(ANSWERS)
                if section == 'Pickup':
                    move = ((), PUNCH if first == 'brass' else SHORT, (), theme[-2:])[i]
                elif section == 'Exchange':
                    lead = other if i % 2 == 0 else first
                    move = lines.choice((RISE, FALL)) if i % 2 == 0 else lines.choice((SHORT, PUNCH))
                else:
                    move = (theme, lines.choice((HOLD, PUNCH, SHORT)), RISE if first == 'brass' else FALL,
                            FALL if section == 'Return' else PUNCH)[i]
            root, _, scale = CHORDS[chord]
            melody = tuple((t, scale[d]) for t, d in move)
            kicks = (0, 8) if section == 'Break' else band.choice(((0, 6, 8, 11), (0, 7, 10), (0, 3, 8, 14)))
            chops = band.choice(((2, 7, 10, 15), (1, 6, 10, 13), (2, 5, 11, 14)))
            result.append(Bar(section, chord, tuple((t, root + p) for t, p in bass),
                              lead, melody, kicks, chops))
    return result


def audit(score):
    return [dict(section=b.section, span=16, onsets=[t for t, _ in b.bass],
                 pitches=[n for _, n in b.bass]) for b in score]


def seconds(tick):
    # The whole band delays alternate sixteenths. Every eighth still lands on time.
    return tick * .15 + .016 * (tick % 2)


def kit(noise):
    t = np.arange(int(.55 * SR)) / SR
    def band(lo, hi):
        return sosfilt(butter(2, [lo, hi], 'bandpass', fs=SR, output='sos'), noise.normal(size=len(t)))

    wires = band(1000, 11000)
    metal = band(6100, 14800)
    shell = np.sin(TAU * (179 * t + .9 * (1 - np.exp(-62 * t))))
    sounds = {
        'kick': np.sin(TAU * (54 * t + 2.5 * (1 - np.exp(-76 * t)))) * np.exp(-15 * t)
                + .23 * band(800, 6800) * np.exp(-320 * t),
        'snare': .59 * shell * np.exp(-24 * t) + .48 * wires * np.exp(-22 * t),
        'hat': .36 * metal * np.exp(-60 * t),
        'open': .27 * metal * np.exp(-14 * t),
        'chuck': .34 * band(900, 3900) * np.exp(-62 * t),
        'rim': (.55 * np.sin(TAU * 490 * t) + .37 * wires) * np.exp(-60 * t),
    }
    return {name: x * np.minimum(t * 1800, 1) * np.minimum((.55 - t) * 40, 1)
            for name, x in sounds.items()}


def voice(role, note, duration, detune=0):
    t = np.arange(round(SR * duration)) / SR
    hz = 440 * 2 ** ((note + detune - 69) / 12)
    phase = TAU * hz * t
    if role == 'bass':
        phase += .15 * (1 - np.exp(-180 * t))
        x = sum(np.sin(phase * h) * np.exp(-t * (2 + h * .74)) * np.sin(h * .65) / h ** .65
                for h in range(1, 15))
        x = np.tanh(1.6 * x)
    elif role == 'keys':
        x = np.sin(phase + 1.35 * np.exp(-10 * t) * np.sin(3.002 * phase))
        x = (x + .22 * np.sin(phase * 2.008)) * np.exp(-2.7 * t)
    elif role == 'clav':
        # A descending resonant peak follows each pluck.
        peak = 690 + 2150 * np.exp(-13 * t)
        x = sum(np.sin(phase * h) * (.36 + np.exp(-((hz * h - peak) / 560) ** 2)) / h ** .65
                for h in range(1, 14)) * np.exp(-6 * t)
    else:
        phase += .28 * np.sin(TAU * 5.3 * t) * np.minimum(1, t * 3)
        phase += TAU * hz * .002 * np.exp(-t * 43)
        edge = .45 + .55 * np.exp(-5 * t)
        x = sum(np.sin(phase * h) * edge ** (h / 4) / h ** .95 for h in range(1, 14))
    attack, release = (.024, .048) if role == 'brass' else (.003, .019)
    return x * np.clip(np.minimum(t / attack, (duration - t) / release), 0, 1)


def render(seed, score):
    kit_sounds = kit(np.random.default_rng(seed % 2**64))
    feel = Random(f'feel/{seed}')
    mix = np.zeros((60 * SR, 2))
    room = np.zeros_like(mix)

    def put(at, x, level, pan=0, send=0, lag=0):
        start = round((seconds(at) + lag) * SR)
        stereo = x[:, None] * (level * np.sqrt([1 - pan, 1 + pan]))
        mix[start:start+len(x)] += stereo
        if send:
            room[start:start+len(x)] += send * stereo

    def solo(at, name, note, gate, loud):
        if name == 'brass':
            put(at, voice(name, note, gate), loud * .146, -.2, .23)
            put(at, voice(name, note - 12, gate, -.07), loud * .096, .36, .2, .009)
            put(at, voice(name, note, gate, .09), loud * .067, .51, .24, .013)
        else:
            put(at, voice(name, note - 12, gate), loud * .42, -.23, .19)

    for bar, b in enumerate(score):
        base = bar * 16
        thin = b.section == 'Break'
        for t in b.kicks:
            put(base + t, kit_sounds['kick'], .68 if t == 0 else .54)
        for t in (4, 12):
            put(base + t, kit_sounds['rim' if thin else 'snare'], .53, .06, .28, .009)
        for t in range(0, 16, 2):
            open_hat = t == 14 and bar % 2 == 1
            put(base + t, kit_sounds['open' if open_hat else 'hat'], .36 if t % 4 else .29, -.32)
        if bar % 4 == 3:
            for t in feel.choice(((13, 15), (14, 15), (10, 13, 14))):
                put(base + t, kit_sounds['snare'], .32 if t == 14 else .22, .17, .19)
        elif not thin:
            put(base + feel.choice((3, 7, 11)), kit_sounds['snare'], .125, .12, .15)
        for j, (t, n) in enumerate(b.bass):
            gap = (b.bass[j+1][0] if j+1 < len(b.bass) else 16) - t
            gate = min(.144 * gap, .52 if b.section == 'Bridge' else .29)
            put(base + t, voice('bass', n, gate), .42 if t in b.kicks else .36)
        _, keys, _ = CHORDS[b.chord]
        if not thin:
            for t in ((0, 10) if b.section == 'Bridge' else (0, 6)):
                gate = .93 if t == 0 else .31
                for j, n in enumerate(keys):
                    put(base + t, voice('keys', n, gate), .081, .12 * (j - 1), .21, .004 * j)
            solo_times = {t for t, _ in b.melody}
            for j, t in enumerate(b.chops):
                put(base + t, kit_sounds['chuck'], .38, .53)
                if t not in solo_times:
                    for n in keys[1:]:
                        put(base + t, voice('clav', n + 12, .091), .077, .55, .12, .002 * j)
        for j, (t, n) in enumerate(b.melody):
            gap = (b.melody[j+1][0] if j+1 < len(b.melody) else 16) - t
            gate = min(gap * .128, .92 if gap >= 7 else .26)
            solo(base + t, b.lead, n, gate, 1 if gap > 1 else .72)
            if b.section == 'Return' and gap >= 2:
                # The whole band answers the riff in harmony on the last pass.
                below = max(key for key in keys + tuple(k + 12 for k in keys) if key <= n - 3)
                put(base + t, voice('brass', below, gate, -.06), .083, .31, .23, .007)

    # Land on the next downbeat together and let the room ring out.
    end = 16 * len(score)
    put(end, kit_sounds['kick'], .7)
    put(end, kit_sounds['open'], .48, -.32)
    put(end, voice('bass', 28, 1.3), .41)
    for n in CHORDS['e'][1]:
        put(end, voice('keys', n, 1.9), .105, .15, .4)
    solo(end, 'brass', 64, .36, .93)
    rng = np.random.default_rng(101)
    t = np.arange(SR) / SR
    for ch in (0, 1):
        ir = rng.normal(size=len(t)) * np.exp(-7.7 * t) * (t > .022)
        mix[:, ch] += fftconvolve(room[:, ch], ir / np.linalg.norm(ir))[:len(mix)]
    mix[-SR//4:] *= np.linspace(1, 0, SR//4)[:, None]
    return .68 * np.tanh(mix * 1.14)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=82)
    parser.add_argument('--out', default='pocket')
    args = parser.parse_args()
    score = plan(args.seed)
    audio = render(args.seed, score)
    Path(args.out + '.json').write_text(json.dumps(audit(score), indent=2) + '\n')
    wavfile.write(args.out + '.wav', SR, np.rint(audio * 32767).astype('<i2'))
