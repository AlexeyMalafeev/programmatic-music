"""Switchback. A 48-second arcade loop in 4/4 at 160 BPM, scored in sixteenths."""
import argparse
import json
from pathlib import Path
from random import Random

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, sosfilt

SR = 44100
BAR = 16
BEATS = (0, 4, 8, 12)
FRAMES = 48 * SR
TAU = 2 * np.pi


def frame(tick):
    return round(tick * FRAMES / (32 * BAR))


# Chord root in the bass and the accompanying mode for the upper voices.
DORIAN = (0, 2, 3, 5, 7, 9, 10)
MAJOR = (0, 2, 4, 5, 7, 9, 11)
CHORDS = {
    'd': (38, DORIAN), 'G': (43, (0, 2, 4, 5, 7, 9, 10)),
    'C': (36, MAJOR), 'F': (41, (0, 2, 4, 6, 7, 9, 11)),
    'a': (45, (0, 2, 3, 5, 7, 8, 10)), 'A': (45, (0, 1, 4, 5, 7, 8, 10)),
    'e': (40, (0, 1, 3, 5, 7, 9, 10)),
}


def pitch(chord, degree):
    root, mode = CHORDS[chord]
    octave, step = divmod(degree, 7)
    return root + 24 + 12 * octave + mode[step]


# Each vocabulary item is a complete move, in (attack, degree) pairs.
# The jump on beat three is the hook. The second voice gets the empty spaces.
CALL = [(0, 0), (3, 1), (4, 4), (8, 7), (11, 6), (12, 4)]
KICK = [(0, 0), (3, 1), (4, 4), (7, 3), (8, 2), (12, 0)]
REPLIES = [
    [(2, 4), (6, 2), (10, 1), (12, 0)],
    [(0, 5), (1, 4), (4, 2), (6, 3), (10, 1), (12, 0)],
    [(3, 2), (4, 4), (7, 5), (8, 4), (12, 2)],
    [(2, 7), (4, 4), (12, 2)],
]
RUNS = [
    [(0, 2), (2, 4), (4, 6), (5, 7), (8, 9), (11, 7), (12, 4)],
    [(0, 7), (3, 4), (4, 2), (6, 4), (9, 3), (10, 2), (12, 0)],
    [(1, 0), (2, 2), (3, 3), (4, 4), (6, 2), (8, 4), (11, 6), (12, 7)],
]
LONG = [[(0, 4), (8, 5), (12, 4)], [(0, 7), (8, 4)], [(2, 2), (8, 4)]]
TURN = [(0, 4), (2, 3), (4, 2), (6, 0), (8, -1), (10, -3), (12, -4), (14, -5)]


def plan(seed):
    route = Random(f'route/{seed}')
    line = Random(f'lead/{seed}')
    middle = ['Slalom', 'Tunnel']
    route.shuffle(middle)
    changes = {
        'Launch': 'dGFCdGeA',
        'Slalom': route.choice(['FCGdFeaA', 'CGdGFCeA']),
        'Tunnel': route.choice(['daFGdaGA', 'dGeaFCGA']),
        'Summit': 'dGFCdGeA',
    }
    theme = line.choice([CALL, KICK])
    # One route has a late, clipped response. The other anticipates the beat.
    late = middle[0] == 'Tunnel'
    answer = line.choice(REPLIES)
    previous = None
    score = []
    for section in ['Launch', *middle, 'Summit']:
        for i, chord in enumerate(changes[section]):
            if i == 7:
                # The leading tone C sharp points through the seam back to D.
                if section == 'Tunnel':
                    move = [(0, 4), (6, 0), (12, 2)]
                elif section == 'Slalom':
                    move = [(0, 0), (3, 4), (8, 7), (12, 4), (14, 2)]
                else:
                    move = TURN
            elif section == 'Tunnel':
                move = [] if i in (1, 5) else line.choice(LONG if i != 6 else RUNS)
            elif section == 'Slalom':
                move = line.choice(RUNS if i in (0, 3, 6) else REPLIES)
                if i % 2:
                    if late:
                        move = [(t + 2, 7 - d) for t, d in move if t < BEATS[-1]]
                    else:
                        move = [(t - 1, 7 - d) for t, d in move if t > 0]
            elif i == 0:
                move = theme
            elif i == 1 and section == 'Launch':
                move = answer
            elif i == 4:
                move = KICK if theme == CALL else CALL
            else:
                pool = RUNS if i in (2, 6) or (i == 5 and section == 'Summit') else REPLIES
                move = line.choice([m for m in pool if m != previous])
                if section == 'Summit' and i in (2, 6):
                    # Hold the opening note through the next two attacks.
                    move = move[:1] + move[3:]
            previous = move
            score.append((chord, dict(section=section, span=BAR,
                                      onsets=[t for t, _ in move],
                                      pitches=[pitch(chord, d) for _, d in move])))
    return score


def synth(role, midi, length):
    """Harmonic pulse waves, a round bass and a short, hollow second voice."""
    t = np.arange(length) / SR
    hz = 440 * 2 ** ((midi - 69) / 12)
    if role == 'lead':
        hz = hz * (1 + .004 * np.sin(TAU * 5.8 * t) * np.clip((t - .1) * 8, 0, 1)
                   - .035 * np.exp(-t * 220))
    phase = TAU * np.cumsum(np.broadcast_to(hz, t.shape)) / SR
    if role == 'bass':
        x = np.sin(phase) + .39 * np.sin(2 * phase) + .22 * np.sin(3 * phase)
        x += (.18 * np.sin(4 * phase) + .15 * np.sin(5 * phase)) * np.exp(-15 * t)
    elif role == 'lead':
        duty = .3 + .11 * np.sin(12 * t)
        x = sum(np.sin(np.pi * n * duty) * np.sin(n * phase) / n ** 1.25
                for n in range(1, 10))
    else:
        x = np.sin(phase) + .3 * np.sin(3 * phase) + .14 * np.sin(5 * phase)
    decay = dict(lead=1.1, bass=2.6, pluck=14, answer=5)[role]
    env = np.minimum(1, np.minimum(t * 360, (length / SR - t) * 65))
    return x * env * np.exp(-decay * t)


def drums(seed):
    noise = np.random.default_rng(seed % 2**64)
    t = np.arange(int(.32 * SR)) / SR
    hiss = noise.normal(size=len(t))
    high = sosfilt(butter(2, 4600, 'highpass', fs=SR, output='sos'), noise.normal(size=len(t)))
    kit = {
        'kick': (np.sin(TAU * (59 * t + 2.6 * (1 - np.exp(-95 * t)))) * np.exp(-19 * t)
                 + .24 * hiss * np.exp(-240 * t) + .24 * np.sin(TAU * 154 * t) * np.exp(-32 * t)),
        'snare': (.25 * np.sin(TAU * 195 * t) + .23 * hiss) * np.exp(-24 * t),
        'hat': high * .20 * np.exp(-51 * t),
        'open': high * .15 * np.exp(-20 * t),
        'tom': .5 * np.sin(TAU * (113 * t + 1 - np.exp(-60 * t))) * np.exp(-20 * t),
    }
    return {k: v * np.minimum(1, t * 1400) * np.minimum(1, (.32 - t) * 40)
            for k, v in kit.items()}


def render(seed, score):
    kit = drums(seed)
    fills = Random(f'fills/{seed}')
    mix = np.zeros((FRAMES, 2))
    echo = np.zeros_like(mix)

    def add(tick, x, level, pan=0, send=False):
        start = frame(tick)
        stereo = x[:, None] * (level * np.sqrt([1 - pan, 1 + pan]))
        # Wrap releases into the next iteration, including the actual first sample.
        for buf in (mix, echo) if send else (mix,):
            n = min(FRAMES - start, len(x))
            buf[start:start+n] += stereo[:n]
            buf[:len(x)-n] += stereo[n:]

    def play(role, at, note, gate, level, pan=0):
        x = synth(role, note, frame(at + gate) - frame(at))
        add(at, x, level, pan, role in ('lead', 'answer'))

    for bar, (chord, part) in enumerate(score):
        base = BAR * bar
        section = part['section']
        sparse = section == 'Tunnel'
        answering = section == 'Slalom' and bar % 2 == 1
        root = CHORDS[chord][0]
        times, notes = part['onsets'], part['pitches']
        for i, (offset, note) in enumerate(zip(times, notes)):
            gap = (times[i+1] if i+1 < len(times) else BAR) - offset
            gate = min(gap * .9, 5.8 if sparse else 2.8)
            accent = 1 if offset in BEATS else .72
            play('answer' if answering else 'lead', base + offset, note, gate,
                 .233 * accent, .57 if answering else -.29)
            if section == 'Summit' and gap >= 2:
                play('answer', base + offset, note - 12, gate, .12, .33)
            if gap >= 5 and not sparse and bar % 8 != 7:
                play('answer', base + offset + 3, pitch(chord, 7), 1, .115, .48)

        # The low part takes over when the tune leaves an entire bar empty.
        if not times:
            for t, degree in [(0, 0), (2, 2), (3, 3), (4, 4), (8, 7), (11, 6), (12, 4), (14, 2)]:
                gate = 1 if t in (2, 3, 11) else 1.9
                play('bass', base + t, pitch(chord, degree) - 24, gate, .36 if t in BEATS else .29)
        else:
            intervals = (0, 7, 12, 7) if bar % 2 == 0 else (0, 7, 0, 12)
            for t, interval in zip(BEATS, intervals):
                play('bass', base + t, root + interval, 3.4 if sparse else 2.35, .36 if t == 0 else .29)
                if not sparse and bar % 8 != 7:
                    play('pluck', base + t + 2, pitch(chord, 2) - 12, 1.5, .14, -.52)
                    play('pluck', base + t + 2, pitch(chord, 4) - 12, 1.5, .12, .52)

        if section == 'Summit' or (sparse and times):
            for j, t in enumerate(range(1, BAR, 2)):
                degree = (0, 2, 4, 7, 9, 7, 4, 2)[j]
                play('pluck', base + t, pitch(chord, degree) + 12, .8, .075, (-1)**j * .65)

        # Keep the same backbeat through the bass break and the answering voice.
        for t in BEATS[::2]:
            add(base + t, kit['kick'], .68 if t == 0 else .60)
        for t in BEATS[1::2]:
            add(base + t, kit['snare'], .64, .12)
        for t in range(0, BAR, 2):
            hat = 'open' if t == 14 and bar % 2 else 'hat'
            add(base + t, kit[hat], .58 if t in BEATS else .76, -.23)
        if bar % 4 == 3:
            for t in fills.choice([(13, 14, 15), (14, 15), (10, 14)]):
                add(base + t, kit['tom' if t < 14 else 'snare'], .29, (t - 13) * .18)
        elif bar % 2 and not sparse:
            add(base + 10, kit['kick'], .39)

    for delay, gain in [(2, .14), (4, .055), (6, .025)]:
        mix += np.roll(echo[:, ::-1], frame(delay), axis=0) * gain * [1.35, .7]
    mix -= mix.mean(axis=0)
    return np.tanh(mix * 1.12) * .64


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seed', type=int, default=21)
    parser.add_argument('--out', default='switchback')
    args = parser.parse_args()
    score = plan(args.seed)
    audio = render(args.seed, score)
    Path(args.out + '.json').write_text(json.dumps([p for _, p in score], indent=2) + '\n')
    wavfile.write(args.out + '.wav', SR, np.rint(audio * 32767).astype('<i2'))
