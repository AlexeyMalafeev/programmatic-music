#!/usr/bin/env python3
"""Slipstream. Original 174 BPM chase cue for Python, numpy and scipy.

python chase.py --seed 73 --out slip
python chase.py --seed 73 --out sprint --route pursuit:8,overdrive:4,escape:4

A game editor can call render(seed, route) with (state, bar count) pairs.
This is an offline score. One decision covers a two-bar phrase. Re-entering
a state advances its variation counter. The WAV includes a two-second tail.
The JSON follows the bass that was played, in beats and MIDI semitones.
"""
import argparse
import json
from dataclasses import dataclass
from pathlib import Path
from random import Random

import numpy as np
from scipy import signal, ndimage
from scipy.io import wavfile

RATE = 44100
BPM = 174
STEP = 60 / BPM / 4  # one sixteenth
ROUTE = (("cruise", 4), ("pursuit", 12), ("overdrive", 12), ("escape", 4))
STATES = {name for name, _ in ROUTE}


@dataclass(frozen=True)
class Phrase:
    state: str
    visit: int  # phrase number within this state across visits
    entry: bool
    next_state: str
    bass: tuple
    keys: tuple
    lead: tuple


# Bass cells are (sixteenth, gate in sixteenths, pitch). The last two short
# notes in the question wind up the leap to C. The answer changes its landing.
HOOK = ((0, 4.9, 29), (6, .84, 29), (7, .79, 32), (8, 4.6, 36), (14, 1.85, 34))
ANSWERS = (
    ((0, 5.4, 27), (6, 1.35, 39), (7.5, 2, 36), (10, 2.65, 32), (14, 1.72, 31)),
    ((0, 2.8, 27), (3, 3.25, 34), (9, 1.7, 36), (11, 3.65, 32)),
    ((0, 4.6, 25), (5, .82, 32), (6, 2.85, 36), (10, 5.45, 27)),
    ((2, 4, 34), (6, 1.8, 32), (9, 3.25, 31), (13, .83, 36), (14, 1.7, 27)),
)
VOICES = {
    29: (56, 60, 63, 67), 27: (55, 58, 63, 65), 25: (53, 56, 60, 63),
    34: (53, 56, 61, 65), 32: (55, 60, 63, 68), 36: (55, 58, 63, 67),
}
# The high line shares the bass hook's rise and fall at the crest. Each
# alternate line leaves a different pocket for the echo.
SIGNAL = (
    ((3, 1.9, 72), (6, .85, 77), (7, .86, 80), (8, 4.3, 84), (14, 1.8, 82)),
    ((2, 3.6, 77), (7, .85, 72), (8, 2.65, 80), (11, .85, 82), (12, 3.6, 84)),
)
REPLY = (
    ((1, 1.8, 79), (4, 3.65, 75), (9, 1.6, 77), (11, 3.45, 72)),
    ((0, 3.8, 82), (5, 1.6, 79), (7, 4.75, 75)),
    ((2, 5.5, 77), (10, .84, 75), (11, .87, 72), (12, 2.7, 70)),
)


def shift(cell, steps):
    return tuple((t + steps, d, n) for t, d, n in cell)


def drive_bass(root, variation):
    fifth = root + 7
    if variation == 0:
        return ((0, 5, root), (6, .84, root), (7, .84, root + (4 if root == 25 else 3)),
                (8, 3.7, fifth), (13, 2.8, root))
    if variation == 1:
        return ((0, 2.8, root), (3, 4.7, root), (9, .85, fifth),
                (10, 1.7, root + 12), (12, 3.55, root))
    return ((0, 6.7, root), (7, 2.78, fifth), (10, 4.4, root))


def plan(seed, route=ROUTE):
    route = tuple(route)
    if not route or any(s not in STATES or not isinstance(n, int) or n < 2 or n % 2 for s, n in route):
        raise ValueError("Use one or more known states with even, positive bar counts.")
    wheel = [s for s, n in route for _ in range(n // 2)] + ["end"]
    visits = {s: 0 for s in STATES}
    form = Random(f"{seed}:form")
    branch = form.randrange(2)
    changes = ((25, 27, 29, 32), (34, 27, 29, 36))[branch]
    order = list(range(len(ANSWERS)))
    form.shuffle(order)
    melody = Random(f"{seed}:melody")
    bass_rng = Random(f"{seed}:bass")
    result = []
    for i, (state, nxt) in enumerate(zip(wheel, wheel[1:])):
        k = visits[state]
        visits[state] += 1
        entry = i == 0 or wheel[i - 1] != state
        leaving = state != nxt
        lead = ()
        if state == "cruise":
            bass = ((0, 7.4, 29), (10, 2.65, 36), (16, 10.2, 27))
            arrival = changes[0] if k % 2 else 27
            if k % 2:
                bass = HOOK + ((16, 5.7, arrival), (22, 2.7, 27))
            keys = ((0, 10, 29), (16, 10, arrival))
            lead = SIGNAL[branch][:3] + shift(REPLY[branch][:2], 16) if k % 2 == 0 else (
                (6, 1.7, 72), (8, 6.5, 77), (19, 2.1, 75), (22, 2.65, 79))
        elif state == "pursuit":
            q = HOOK
            if k % 4 == 2:
                q = ((0, 2.5, 29), (3, 2.65, 29), (6, 3.65, 32), (10, 5.2, 36))
            a = ANSWERS[order[(k + k // 4) % len(order)]]
            if k % 4 == 3:
                a = ANSWERS[order[0]]
            bass = q + shift(a, 16)
            keys = ((3, 1.9, 29), (13, 1.8, 29), (16, 5.5, a[0][2]))
            if k % 4 == 0 and branch:
                # Leave the root unaccompanied, then fire a high reply across
                # the last breath. The other driver keeps the chord stabs.
                keys = keys[-1:]
                lead = ((12, 1.4, 72), (14, .8, 77), (15, .8, 80), (17, 4.8, 82))
            elif k % 2 == 1:
                lead = shift(melody.choice(REPLY), 16)
            elif k % 4 == 2:
                lead = SIGNAL[branch]
                keys = keys[-1:]
        elif state == "overdrive":
            # Two traversals of the bridge, then bring back the original
            # hook against the high line before changing direction again.
            phase = k % 6
            if phase < 4:
                r, s = changes[2 * (phase % 2):2 * (phase % 2) + 2]
                bass = drive_bass(r, phase % 3) + shift(drive_bass(s, bass_rng.choice((1, 2))), 16)
                keys = ((0, 12.7, r), (14, 1.5, r), (16, 14.8, s))
            else:
                a = ANSWERS[order[(phase + 1) % len(order)]]
                bass = HOOK + shift(a, 16)
                keys = ((0, 5.6, 29), (11, 3.35, 29), (16, 11, a[0][2]))
            if phase % 2 == 0:
                lead = SIGNAL[branch] + shift(REPLY[(phase // 2 + branch) % 3], 16)
            else:
                lead = ((0, 5.5, 80), (6, 2.5, 79), (9, 6.6, 77))
                if branch:
                    lead = ((0, 3.6, 84), (4, 1.72, 80), (7, 1.8, 79), (9, 6.6, 77))
                if not leaving:
                    lead += ((19, 3.6, 75), (23, 5.3, 72), (30, 1.67, 75))
        else:
            bass = ((0, 9.7, 29), (12, 3.3, 32), (16, 13.7, 27))
            keys = ((0, 14, 29), (16, 12, 27))
            lead = shift(REPLY[branch], 5)
            if leaving:
                bass = ((0, 6.5, 25), (7, 5.6, 27), (16, 11.7, 29))
                keys = ((0, 6, 25), (7, 6, 27), (16, 12.3, 29))
                lead = ((3, 2.8, 72), (7, 4.55, 75), (16, 7.5, 77))
        if leaving and state != "escape":
            cutoff = 25 if nxt in ("pursuit", "overdrive") else 28
            def brake(cell):
                return tuple((t, min(d, cutoff - t), n) for t, d, n in cell if t < cutoff)
            bass, lead, keys = map(brake, (bass, lead, keys))
        result.append(Phrase(state, k, entry, nxt, bass, keys, lead))
    return result


def audit(score):
    return [dict(section=p.state, span=8, onsets=[a/4 for a, _, _ in p.bass],
                 pitches=[pitch for _, _, pitch in p.bass]) for p in score]


def frame(tick):
    return round(tick * STEP * RATE)


def clock(seconds):
    return np.arange(round(seconds * RATE)) / RATE


def hz(n):
    return 440 * 2 ** ((n - 69) / 12)


def filt(x, cutoff, kind="low", order=2):
    return signal.sosfilt(signal.butter(order, cutoff, btype=kind, fs=RATE, output="sos"), x, axis=0)


def amp(t, attack, gate, release):
    return np.minimum(t / attack, 1) * np.clip((gate + release - t) / release, 0, 1)**2


def osc(phase):
    return np.sin(2 * np.pi * phase)


def stereo(x, pan):
    return x[:, None] * np.sqrt(np.stack([1 - pan, 1 + pan], axis=-1))


def put(track, at, voice):
    start = frame(at)
    if start < len(track):
        count = min(len(track) - start, len(voice))
        track[start:start + count] += voice[:count]


def drumkit(rng):
    t = clock(.29)
    body = osc(51*t + 2.6*(1-np.exp(-t/.022)) + .53*(1-np.exp(-t/.001)))
    click = filt(rng.normal(size=t.size), (1750, 8500), "band")
    kick = 1.68 * body * np.exp(-t * 17.2) + .48 * click * np.exp(-t*300)
    kit = {"k": stereo(.89 * np.tanh(kick*1.25) * amp(t, .0004, .16, .125), 0)}
    for j in range(4):
        t = clock(.285)
        f = 184 + j * 3
        crack = osc(f*t + .98*(1-np.exp(-t/.007))) * np.exp(-t*26)
        rim = .3 * osc(349*t + .4*(1-np.exp(-t/.003))) * np.exp(-t*34)
        wire = filt(rng.normal(size=t.size), (1120, 11900), "band")
        pap = filt(rng.normal(size=t.size), (660, 3150), "band")
        hit = (1.69*crack + 1.72*rim + .59*wire*np.exp(-t*26) + .94*pap*np.exp(-t*31))
        room = filt(rng.normal(size=(len(t), 2)), (1300, 9120), "band")
        hit = stereo(.78 * np.tanh(hit*1.36), 0) + .23 * room * amp(t, .013, .016, .26)[:, None]
        kit[f"s{j}"] = hit * amp(t, .00042, .16, .12)[:, None]
        t = clock(.31)
        noise = rng.normal(size=t.size)
        noise = filt(noise, (6310 + j * 240, 15800), "band", 3)
        metal = sum(osc(f*t) for f in (6718, 6993, 8498, 9345, 10431))
        for label, decay, attack in (("h", 61, .0006), ("o", 16, .0009), ("r", 34, .006)):
            hh = (noise + metal * .051) * amp(t, attack, .15, .16) * np.exp(-t * decay)
            kit[f"{label}{j}"] = stereo(hh, [-.3, .25, -.47, .4][j])
        # A thin metallic ride keeps a different subdivision at the crest.
        plate = sum(osc(f*t) for f in (3727, 4883, 5774, 6391, 8193, 8939))
        ride = filt(noise + .17*plate, 10500)
        kit[f"c{j}"] = stereo(ride*np.exp(-t*11)*amp(t, .002, .19, .116), .46)
    return kit


def drum_events(p, bar, rng):
    """(onset, instrument, velocity). Odd hats and ghost notes lean late."""
    n = p.visit * 2 + bar
    leaving = bar and p.state != p.next_state
    if p.state == "escape":
        end = leaving and p.next_state == "end"
        kicks = [0] if end else [0, 11] if not bar else [0, 6, 14]
        snares = [] if end else [8]
        ghost = []
        hats = [] if end else [2, 4, 6, 10, 13, 14]
    else:
        hot = p.state == "overdrive"
        kicks = [0, 10]
        if bar:
            kicks = rng.choice(([0, 7, 10], [0, 6, 10], [2, 8, 10], [0, 9, 14]))
        if hot and not bar:
            kicks = [0, 3, 10]
        snares = [4, 12] if n % 4 != 3 else [4, 11, 14]
        ghost = rng.choice(([7, 9], [3, 7, 15], [6, 13], [8, 15]))
        hats = [0, 2, 6, 8, 10, 14] + rng.choice(([5, 7, 13], [1, 9, 11], [3, 7, 15]))
        if hot:
            hats += [1, 3, 5, 13, 15]
            if not leaving:
                for t in ((2, 6, 10, 15) if bar else (0, 6, 10)):
                    yield t, "c", .163
        if p.state == "cruise" and n < 2:
            kicks, snares, hats = [0, 10], [4, 12], [2, 6, 10, 14]
        # On the third response the bass gets a bar mostly to itself.
        if p.state == "pursuit" and n % 8 == 5:
            kicks, snares, ghost, hats = [0, 10], [12], [9], [8, 11, 14]
        if leaving:
            kicks, ghost, hats = [0, 7], [3], [0, 2, 6, 8]
            snares = [4, 9]
            if p.next_state in ("overdrive", "pursuit"):
                for slot, vel in ((10, .33), (11, .45), (11.5, .35), (12, .89), (12.5, .48), (13, .56)):
                    yield slot, "s", vel
        elif n % 4 == 3:
            yield 15.5, "s", .26
    for t in kicks:
        yield t, "k", 1 if t in (0, 10) else .84
    for t in snares:
        yield t, "s", .95 if t in (4, 8, 12) else .8
    for t in ghost:
        if t not in snares and t not in kicks:
            yield t + .059, "s", rng.uniform(.19, .32)
    for t in sorted(set(hats)):
        if t % 2:
            yield t + .064, "r", rng.uniform(.098, .146)
        elif t in (2, 6, 14):
            yield t, "o" if t == (6 if bar else 14) else "h", rng.uniform(.22, .275)
        else:
            yield t, "h", .16


def saw(p):
    """A softened saw edge with zero net area."""
    a = (p + .5) % 1 - .5
    return np.where(np.abs(a) > .47, np.sign(a) * (.5 - np.abs(a)) / .03, a / .47)


def reese(n, length, state, slide, offset):
    gate = length * STEP
    t = clock(gate + .033)
    a = t / gate
    # A short slur connects close attacks. Long notes curl down at the end.
    bend = .87*slide * np.exp(-t / .016) + .9 * np.exp(-t/.009)
    if length > 3 and state in ("pursuit", "overdrive"):
        bend -= 1.7 * np.clip((a - .75) / .25, 0, 1)**2
    p = np.cumsum(hz(n)*2**(bend/12)) / RATE
    sub = osc(p) + .27 * osc(2*p)
    sub *= .436 * amp(t, .006, gate, .033)
    speed = 2.7 if state == "overdrive" else 1.45
    drift = (offset + t) * speed
    growl = .185 * osc(2*p + .35*osc(drift))
    raw = (saw(p*2 - .46*drift + growl) + saw(p*2 + .46*drift + growl) +
           .58 * saw(3*p + .4*drift) + .96*osc(2*p + growl))
    raw = filt(np.tanh(1.84*raw), 104, "high", 3)
    movement = .5 + .5*osc(1.1*drift + .18)
    dark = filt(raw, 390)
    bite = filt(raw, (450, 1380), "band")
    edge = filt(raw, (1420, 4300), "band")
    heat = {"cruise": .44, "pursuit": .88, "overdrive": 1.18, "escape": .26}[state]
    shape = (.49 + .48*movement + .55*np.exp(-t*24)) * heat
    grit = .88*dark + (1.46*bite + 1.02*edge*shape) * shape
    spread = filt(saw(p*4 + .75*drift) - saw(p*4 - .75*drift), (230, 2070), "band")
    env = amp(t, .004, gate, .026)*(.76 + .24*np.exp(-t*12))
    # Carry the pitch on small speakers when the sub drops out.
    core = .83*osc(3*p) + .48*osc(4*p) + .31*osc(5*p) + .21*osc(6*p)
    mid = .398*env*(grit + .49*core)*min(.51 + heat*.54, 1.1)
    # A resonant growl follows long bass attacks and recedes before the
    # accented snare. Tuning the FM ratio to the note keeps it pitched.
    if length >= 3.8 and state in ("pursuit", "overdrive"):
        jaw = osc(4*p + .55*osc(3*p)*np.exp(-t*5) + .12*osc(8*p))
        mid += .134*env*jaw*np.exp(-t*2.2)
    side = .065*heat*env*spread
    return np.stack([sub + mid + side, sub + mid - side], axis=1)


def chord(root, length, state, rng):
    gate = length * STEP
    t = clock(gate + .24)
    value = np.zeros((t.size, 2))
    for note in VOICES[root]:
        for cents, pan in ((-14, -.87), (-4, .42), (6, -.36), (12, .93)):
            phase = t*hz(note + cents/100) + rng.random()
            value += stereo(saw(phase) + .52*osc(phase), pan)
    value = filt(value, 245, "high", 3)
    dull = filt(value, 1130)
    air = filt(value, 4100)
    wet = {"cruise": .46, "pursuit": .92, "overdrive": .84, "escape": .27}[state]
    env = amp(t, .016 if length > 6 else .004, gate, .24)
    env *= .61 + .39*np.exp(-t*7)
    sweep = (.37 + .65*np.exp(-t*9)) * wet
    return .074 * env[:, None] * (dull + (air-dull) * sweep[:, None])


def beacon(n, length, state, slide):
    gate = length * STEP
    t = clock(gate + .092)
    pitch = n + .39 * slide*np.exp(-t/.017) + .15*osc(t*5.8) * np.minimum(t/.35, 1)
    p = np.cumsum(440 * 2**((pitch-69)/12)) / RATE
    # Keep a clear centre note even when summed to mono.
    tone = .63 * osc(p + .13*osc(2*p)*np.exp(-t*9)) + .34*osc(.5*p)
    wave = stereo(tone, 0)
    for detune, pan in ((-.008, -.84), (.006, .81), (.002, 0)):
        q = p*(1 + detune)
        wave += .4 * stereo(saw(q) + .47*saw(q*.5), pan)
    wave = filt(np.tanh(wave), 4450 if state == "overdrive" else 2900)
    env = amp(t, .009, gate, .092) * (.72 + .35*np.exp(-t*16))
    return (.265 if state == "overdrive" else .205) * wave * env[:, None]


def atmosphere(beats, up, rng):
    t = clock(beats*4*STEP)
    a = t/t[-1]
    sweep = a if up else 1-a
    hiss = rng.normal(size=(len(t), 2))
    wide = filt(hiss, (690, 11900), "band")
    low = filt(wide, 3100)
    sound = low + sweep[:, None] * (wide-low)
    if up:
        pitch = 105*2**(3.4 * a * a)
        spin = np.cumsum(pitch) / RATE
        sound += .36 * stereo(osc(spin + .35 * osc(2*spin)), osc(2.3*t))
    else:
        sound += .23 * stereo(osc(300*t + 32*(1-np.exp(-t*8))), 0)
    return .163 * sound * (sweep**2 * amp(t, .006, t[-1]-.13, .13))[:, None]


def space(track, rng):
    # A short synthetic room and discrete dotted-eighth repeats.
    echo = filt(track, (490, 3400), "band")
    for i, gain in enumerate((.34, .17, .09, .052), 1):
        delay = frame(3*i)
        track[delay:] += gain * echo[:-delay, ::-1 if i % 2 else 1]
    t = clock(1.3)
    ir = rng.normal(size=(len(t), 2))
    ir *= (np.exp(-t * 4.7) * amp(t, .044, 1, .29))[:, None]
    ir /= np.sqrt((ir**2).sum(axis=0))
    room = signal.fftconvolve(filt(track, (440, 6600), "band"), ir, axes=0)
    track += .24 * room[:len(track)]


def master(mix):
    mix = filt(mix, 24, "high")
    # Equalise take levels. The stereo-linked gain envelope looks 3 ms ahead.
    mix *= 10**(-16.7/20) / np.sqrt(np.mean(mix**2))
    peak = np.max(np.abs(mix), axis=1)
    limit = 10**(-1.5/20)
    look = round(.003*RATE)
    upper = ndimage.maximum_filter1d(peak, look*2 + 1)
    target = limit / np.maximum(upper, limit)
    # The moving average stays below the gain limit within each lookahead window.
    gain = ndimage.uniform_filter1d(target, look*2 + 1)
    release = np.exp(-1/(.042*RATE))
    slow = signal.lfilter([1-release], [1, -release], gain, zi=[release])[0]
    mix *= np.minimum(gain, slow)[:, None]
    # Reserve the last 450 ms for the reverb to die away.
    end = int(.45 * RATE)
    mix[-end:] *= np.linspace(1, 0, end)[:, None]**2
    return np.rint(mix * 32767).astype(np.int16)


def render(seed, route=ROUTE):
    score = plan(seed, route)
    frames = frame(len(score)*32) + 2*RATE
    drums = np.zeros((frames, 2))
    bass = np.zeros_like(drums)
    tune = np.zeros_like(drums)
    fx = np.zeros_like(drums)
    pump = np.ones(frames)
    samples = np.random.default_rng(Random(f"{seed}:kit").getrandbits(64))
    effects = np.random.default_rng(Random(f"{seed}:fx").getrandbits(64))
    kit = drumkit(samples)
    parts = Random(f"{seed}:break")
    hits = Random(f"{seed}:drums")
    voices = Random(f"{seed}:chords")
    t = clock(.19)
    duck = 1 - .84 * np.exp(-np.maximum(0, t-.026)*23)
    for j, p in enumerate(score):
        at = 32*j
        state = p.state
        for bar in (0, 1):
            for tick, sound, weight in drum_events(p, bar, parts):
                slot = at + bar*16 + tick
                if sound == "k":
                    i = frame(slot)
                    pump[i:i+len(t)] = np.minimum(pump[i:i+len(t)], duck)
                    key = "k"
                else:
                    key = sound + str(hits.randrange(4))
                if state in ("cruise", "escape"):
                    weight *= .82
                put(drums, slot, kit[key] * weight)
        for cell, track, voice in ((p.bass, bass, reese), (p.lead, tune, beacon)):
            old = None
            for tick, length, n in cell:
                slide = old[1]-n if old and tick-old[0] < .66 else 0
                args = (n, length, state, slide)
                value = voice(*args, (at + tick)*STEP) if voice is reese else voice(*args)
                put(track, at + tick, value)
                old = tick + length, n
        for tick, length, root in p.keys:
            put(tune, at + tick, chord(root, length, state, voices))
        if p.entry:
            put(fx, at, atmosphere(5, False, effects))
        if state != p.next_state and p.next_state in ("pursuit", "overdrive"):
            put(fx, at, atmosphere(7.6, True, effects))
    space(tune, effects)
    mix = drums + fx + bass * pump[:, None] + tune * (.39 + .61*pump[:, None])
    return master(mix), audit(score)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--out", required=True, help="Output path without extension")
    parser.add_argument("--route", help="Comma-separated states with even bar counts")
    args = parser.parse_args()
    route = ROUTE
    if args.route:
        route = [(state, int(bars)) for state, bars in
                 (item.split(":") for item in args.route.split(","))]
    samples, phrases = render(args.seed, route)
    wavfile.write(args.out + ".wav", RATE, samples)
    Path(args.out + ".json").write_text(json.dumps(phrases, indent=2) + "\n", encoding="utf8")
    v = samples / 32768.
    print(f"{len(samples)/RATE:.2f}s, {20*np.log10(np.sqrt(np.mean(v*v))):.2f} dBFS RMS,"
          f" {20*np.log10(np.max(np.abs(v))):.2f} dBFS peak")


if __name__ == "__main__":
    main()
