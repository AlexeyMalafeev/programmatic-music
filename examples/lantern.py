"""Lantern Tide. A chamber miniature in 6/8 with two sways per bar."""
import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from random import Random

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, oaconvolve, sosfilt

SR = 44100
TAU = 2 * np.pi
BAR = 6
DURATION = 58

# Two bass plucks, then four upper strings in close position.
CHORDS = {
    'D': (38, 45, 54, 57, 62, 64),
    'C': (37, 45, 52, 57, 61, 64),  # A/C sharp
    'b': (35, 42, 54, 57, 59, 62),
    'f': (42, 49, 52, 57, 61, 66),
    'G': (31, 38, 54, 55, 59, 62),
    'F': (42, 50, 54, 57, 62, 64),  # D/F sharp
    'e': (40, 47, 52, 55, 59, 62),
    'A': (33, 40, 52, 55, 61, 64),
}

# The arch climbs from D to F sharp, then settles on C sharp.
# Entries are eighth-note positions and MIDI pitches. Space at the end of
# each two-bar gesture lets the harp finish the sentence.
THEME = [
    [(0, 74), (2, 69), (3, 71), (4, 78)],
    [(0, 76), (2, 73)],
    [(0, 74), (3, 71), (4, 69), (5, 67)],
    [(0, 69), (3, 64), (5, 69)],
]
ANSWERS = [
    [[(0, 71), (1, 73), (2, 74), (3, 78)], [(0, 81), (3, 76)],
     [(0, 79), (2, 78), (3, 76), (4, 71)], [(0, 73), (3, 69)]],
    [[(0, 74), (2, 71), (3, 78), (5, 76)], [(0, 73), (4, 69)],
     [(0, 71), (2, 74), (3, 76)], [(0, 76), (1, 74), (2, 73), (3, 69)]],
]
BRIDGES = [
    ('GAbfGFeA', [
        [(0, 71), (4, 74), (5, 76)], [(0, 81), (3, 76), (4, 81)],
        [(0, 78), (1, 76), (2, 74), (3, 71), (5, 74)], [(0, 73)],
        [(0, 74), (2, 78), (3, 79)], [(0, 81), (3, 78), (5, 74)],
        [(0, 83), (2, 81), (3, 79), (4, 78)], [(0, 76), (3, 73), (5, 69)]]),
    ('bGDCGbeA', [
        [(0, 78), (2, 74), (3, 71), (5, 69)], [(0, 67), (2, 71), (3, 74), (4, 78), (5, 79)],
        [(0, 81), (3, 78)], [(1, 76), (2, 73), (3, 69)],
        [(0, 71), (1, 74), (2, 78), (3, 79)], [(0, 78), (2, 74), (4, 71)],
        [(0, 67), (2, 71), (3, 76), (4, 78), (5, 79)], [(0, 76), (4, 73), (5, 69)]]),
]


@dataclass
class Bar:
    section: str
    chord: str
    solo: str
    melody: list
    pulse: str
    ripple: tuple


def plan(seed):
    rng = Random(f'lantern/{seed}')
    low = rng.randrange(2)
    wind = 'clarinet' if low else 'flute'
    answer = rng.choice(ANSWERS)
    changes, middle = rng.choice(BRIDGES)
    solo = 'harp' if low else wind
    opening = [[], [(4, 76)], [], [(4, 69), (5, 71)]]
    reprise = THEME[:2] + [rng.choice([THEME[2], [(0, 79), (2, 78), (3, 74)]]),
                           [(0, 76), (2, 74), (3, 73), (5, 69)]]
    ending = [rng.choice([[(0, 74), (2, 69), (3, 71)], [(0, 78), (3, 74)]]),
              [(0, 67), (3, 71)], [(0, 69), (3, 64)], [(0, 62)]]
    score = []
    for section, chords, voice, line in [
        ('Prelude', 'DCbG', 'harp', opening), ('Theme', 'DfGAbfeA', wind, THEME + answer),
        ('Crossing', changes, solo, middle), ('Return', 'DfGA', 'flute', reprise),
        ('Shore', 'bGDD', wind, ending),
    ]:
        for chord, notes in zip(chords, line, strict=True):
            # Thin the accompaniment as the harp steps forward.
            if section == 'Crossing' and voice == 'harp':
                ripple = ()
            elif section == 'Shore':
                ripple = (2, 4) if len(score) < 26 else ()
            else:
                ripple = rng.choice([(2, 4, 5, 3), (3, 5, 4), (2, 3, 5, 4), (4, 5, 3)])
            melody = [(t, p - 12 if voice == 'clarinet' else p) for t, p in notes]
            pulse = 'pizz' if section == 'Crossing' else 'harp'
            score.append(Bar(section, chord, voice, melody, pulse, ripple))
    return score


def audit(score):
    return [dict(section=b.section, span=BAR, onsets=[t for t, _ in b.melody],
                 pitches=[p for _, p in b.melody]) for b in score]


def instrument(role, note, gate, rng):
    """Gate in seconds. Plucks ring past the gate, winds release between breaths."""
    pluck = role in ('harp', 'pizz')
    tail = 1.1 if pluck else .48 if role == 'bow' else .09
    t = np.arange(round((gate + tail) * SR)) / SR
    hz = 440 * 2 ** ((note - 69) / 12)
    if pluck:
        decay = 3.1 if role == 'pizz' else 1.65
        phase = TAU * hz * t
        y = sum(a * np.sin(phase * k * (1 + .000045 * k * k)) * np.exp(-.52 * k * t)
                for k, a in enumerate((1, .59, .27, .08, -.09, -.12, -.07), 1))
        if role == 'pizz':
            # A short woody attack projects the second beat under the solo.
            y += (.51 * np.sin(3 * phase) + .33 * np.sin(5 * phase)) * np.exp(-6 * t)
            y += .27 * np.sin(4 * phase) * np.exp(-12 * t)
        y += .13 * rng.normal(size=len(t)) * np.exp(-130 * t)
        y *= np.exp(-decay * t)
        attack = .004
    elif role == 'bow':
        y = np.zeros_like(t)
        for offset in (-.005, 0, .004):
            vibrato = .004 * np.sin(TAU * rng.uniform(4, 6) * t + rng.uniform(0, TAU))
            phase = TAU * hz * np.cumsum(1 + offset + vibrato) / SR + rng.uniform(0, TAU)
            y += sum(np.sin(k * phase) / k**1.28 for k in range(1, 9))
        y *= .40 + .16 * np.sin(np.pi * t / gate)
        attack = .33
    else:
        vibrato = np.sin(TAU * rng.uniform(4.6, 5.4) * t) * np.minimum(1, t * 2.8)
        bend = .005 * vibrato - .025 * np.exp(-t * 39)
        phase = TAU * hz * np.cumsum(1 + bend) / SR
        colour = (1, .06, .46, .02, .16, .01, .05) if role == 'clarinet' else (1, .32, .12, .04)
        y = sum(a * np.sin(k * phase) for k, a in enumerate(colour, 1))
        air = sosfilt(butter(2, [800, 4300], 'bandpass', fs=SR, output='sos'), rng.normal(size=len(t)))
        y += air * (.028 + .102 * np.exp(-t * 23))
        y *= .86 + .14 * np.sin(np.pi * t / gate) + .065 * vibrato
        attack = .055
    return y * np.minimum(t / attack, 1) * np.clip(1 - (t - gate) / tail, 0, 1)


def render(seed, score):
    rng = np.random.default_rng(seed % 2**64)
    mix = np.zeros((DURATION * SR, 2))

    def play(role, pos, note, length, amp, pan):
        start = round(pos * SR / 3)
        x = instrument(role, note, length / 3, rng)
        mix[start:start+len(x)] += x[:, None] * (amp * np.sqrt([1-pan, 1+pan]))

    for i, bar in enumerate(score):
        at = BAR * i
        chord = CHORDS[bar.chord]
        for j, t in enumerate((0, 3)):
            if i == 27 and j:
                break
            level = .32 if j == 0 else .255
            if bar.pulse == 'pizz':
                level *= 1.14
            play(bar.pulse, at+t, chord[j], 3, level, -.09)
        for t, k in zip((1, 2, 4, 5), bar.ripple):
            play('harp', at+t, chord[k], 2.4, .103 if t in (1, 4) else .079, .38)
        for j, (t, p) in enumerate(bar.melody):
            space = (bar.melody[j+1][0] if j+1 < len(bar.melody) else BAR) - t
            # Leave air at the ends of phrases and taper the final note.
            gate = space * (.99 if j+1 < len(bar.melody) else .82 if i % 2 else .96)
            level = .193 if t in (0, 3) else .165
            if bar.solo == 'harp':
                level *= .75 if p >= 76 else .96
            if i >= 24:
                level *= 1 - (i - 24) * .12
            play(bar.solo, at+t, p, gate, level, -.23)
        if i >= 2 and not (bar.section == 'Crossing' and bar.solo == 'harp' and i < 16):
            level = .068 if 15 < i < 24 else .047
            for p, pan in zip(chord[2:5], (-.59, .16, .59)):
                play('bow', at, p, 5.8, level, pan)

    # A diffuse stereo room with a short delay before the reflections.
    t = np.arange(SR * 2) / SR
    send = mix.mean(axis=1)
    for c in range(2):
        ir = rng.normal(size=len(t)) * np.exp(-3.6 * t) * (t > .028)
        ir = sosfilt(butter(2, 4200, fs=SR, output='sos'), ir)
        mix[:, c] += .24 * oaconvolve(send, ir / np.linalg.norm(ir))[:len(mix)]
    mix[-3*SR:] *= np.cos(np.linspace(0, np.pi/2, 3*SR))[:, None] ** 2
    return .75 * np.tanh(mix * 1.02)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=25)
    parser.add_argument('--out', default='lantern')
    args = parser.parse_args()
    score = plan(args.seed)
    audio = render(args.seed, score)
    Path(args.out + '.json').write_text(json.dumps(audit(score), indent=2) + '\n')
    wavfile.write(args.out + '.wav', SR, np.rint(audio * 32767).astype('<i2'))
