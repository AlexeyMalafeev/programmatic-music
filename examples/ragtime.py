#!/usr/bin/env python3
"""Mind the Step! An original rag for a silent comedy and a model upright piano.

Requires Python, NumPy and SciPy. Example: python ragtime.py --seed 17 --out step
The JSON follows the top voice in score time (eighth notes, eight per bar).
Durations, chords and ornaments are editable below. No sample files are used.
"""
import argparse
from dataclasses import dataclass
from functools import lru_cache
import json
from pathlib import Path
import random
import re
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 44100


def stream(seed, name):
    return random.Random(f"mind-the-step/1/{seed}/{name}")


def key(name):
    letter, *marks, octave = name
    return (int(octave) + 1) * 12 + dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)[letter] + (
        marks.count('#') - marks.count('b'))


# Close voicings for the left hand. Root and fifth generally supplied by the leap.
CHORD = {
    'C':'E3+G3+C4', 'C6':'E3+A3+C4', 'C7':'E3+Bb3+C4',
    'A':'E3+G3+C#4', 'D':'F#3+A3+C4', 'G':'F3+G3+B3',
    'Dm':'F3+A3+C4', 'F':'F3+A3+C4', 'Fm':'F3+Ab3+D4',
    'o':'F#3+A3+C4+Eb4', 'B':'F3+Ab3+B3+D4',
    'Em':'E3+G3+B3', 'E':'E3+G#3+D4', 'Am':'E3+A3+C4',
}


@dataclass
class Attack:
    at: float
    keys: tuple
    gate: float
    force: float
    role: str


class Rag:
    def __init__(self, seed):
        self.seed = seed
        form = stream(seed, 'form')
        self.bass_first = form.choice([True, False])
        self.shift = form.choice([-2, 0, 3])  # B flat / C / E flat
        self.bpm = form.uniform(163, 169) if self.bass_first else form.uniform(170, 177)
        self.lilt = form.uniform(.535, .558) if self.bass_first else form.uniform(.515, .537)
        self.turns = stream(seed, 'ornaments')
        self.events, self.audit, self.markers, self.stretch = [], [], [], []
        self.bar = 0
        self.stop = None

    def mark(self, name):
        self.section = name
        self.markers.append((name, self.bar * 8))

    def add(self, at, notes, gate, force, role='lead'):
        keys = tuple(key(n) + self.shift for n in notes.split('+'))
        assert max(keys) - min(keys) <= 12, notes
        self.events.append(Attack(self.bar * 8 + at, keys, gate, force, role))
        return max(keys)

    def line(self, notes, role='lead'):
        # Each token is onset, note(s) in scientific pitch notation, optional
        # articulation. ! marks an accent, . a dab, - a tenuto, /n a written hold.
        out = []
        for token in notes.split():
            pos, chord, mark, hold = re.fullmatch(
                r'(\d+(?:\.\d+)?)([A-G][A-Gb#0-9+]*)([!.\-]*)(?:/([.\d]+))?', token).groups()
            t = float(pos)
            gate = float(hold) if hold else .43 if '.' in mark else .94 if '-' in mark else .74
            level = .91 if '!' in mark else .64 if gate < .5 else .77
            if role == 'reply':
                level *= .94
            out.append((t, self.add(t, chord, gate, level, role)))
        return out

    def stride(self, recipe):
        # Each cell occupies two quarter notes: an octave or single bass, then
        # a chord. A dash suppresses a complete cell to leave space for a fill.
        for i, cell in enumerate(recipe.split()):
            if cell == '-':
                continue
            name, chord = cell.split(':')
            if name != '_':
                octave = not name.endswith('.')
                name = name.rstrip('.')
                notes = name + '+' + name[:-1] + str(int(name[-1]) + 1) if octave else name
                self.add(4*i, notes, 1.21 if i % 2 == 0 else .99,
                         .81 if i % 2 == 0 else .74, 'bass')
            if chord != '_':
                self.add(4*i+2, CHORD[chord], .82 if i % 2 == 0 else .69, .60, 'chop')

    def phrase(self, left, top, reply='', stretch=(1., 1.), cut=None):
        self.stride(left)
        lead = self.line(top)
        self.line(reply, 'reply')
        length = 8 * len(stretch)
        # Phrases can start late, run over the bar or be entirely silent.
        bounds = [0, length] if cut is None else [0, *cut, length]
        for a, b in zip(bounds, bounds[1:]):
            heard = [(t, k) for t, k in lead if a <= t < b]
            self.audit.append(dict(section=self.section, span=b-a,
                                   onsets=[t-a for t, k in heard], pitches=[k for t, k in heard]))
        assert all(0 <= t < length for t, _ in lead)
        self.bar += len(stretch)
        self.stretch.extend(stretch)

    def intro(self):
        self.mark("Curtain")
        if self.bass_first:
            # The bassist steps out, the treble copies him a beat too late.
            self.phrase("- - D2:D G1:G",
                        "4G4+G5! 5F4+F5 6E4+E5 7Eb4+Eb5 8D4+D5!/1.65 11F5. 12B4+D5. 14G4. 15B4",
                        "0G2+G3! 1F2+F3 2E2+E3 3Eb2+Eb3 4D2+D3! 6G2+G3.",
                        (1.06, 1.03))
        else:
            self.phrase("- - G1:G D2:G",
                        "0G4+B4+F5! 3G4+B4+F5! 6G4+B4+F5! 8B5 9A5 10G5 11F5 12D5! 13B4 14G4 15B4",
                        "0G2+G3! 3F2+F3! 6E2+E3!", (1.04, 1.))

    def hook(self, variation=False):
        # C, a crushed third across the beat, two upward skips and the
        # offbeat fall. The first half is the calling card in every take.
        first = "0G4+C5. 0.75Eb5/.24 1C5+E5!/1.65 3G5 4A5. 5C5+E5!/1.65 "
        if variation:
            first += "7G5. "
            answer = self.turns.choice([
                "8C#5+A5! 9E5+Bb5!/1.65 11A5 12G5 13E5! 14C#5 15A4",
                "8A5- 9Bb5. 10A5. 11C#5+G5!/2.3 14E5. 15C#5",
            ])
        else:
            first += "7C5. "
            answer = self.turns.choice([
                "8A4+C#5- 9C#5+E5!/1.6 11G5 12Bb5! 13A5 14G5 15E5",
                "8A4+C#5. 9C#5+E5!/1.66 11G5 12E5+A5!/1.5 14G5. 15E5",
            ])
        self.phrase("C2:C G1:C6 A1:A E2:A", first + answer, stretch=(1., .985))

    def strain(self, second, to_trio):
        self.mark("Second turn" if second else "Mind the step")
        self.hook(second)
        if second:
            self.phrase("D2:Dm A1.:Dm G1:G -",
                        "0A4+D5. 1D5+F5!/1.65 3A5 4C6! 5A5 6F5 7D5 "
                        "8B4+F5! 9G4+B4+D5/2.15 14G4 15B4",
                        "12G2- 13A2 14Bb2 15B2", (.99, 1.03))
        else:
            self.phrase("D2:D A1:D G1:G -",
                        "0D5+F#5. 1F#5+A5!/1.63 3A5+C6! 4B5 5A5 6F#5 7D5 "
                        "8B4+D5. 9D5+F5!/1.85 11B4+D5. 12G4+B4.",
                        "12G2+G3 13A2 14Bb2 15B2", (.985, 1.04), cut=[10])
        if second:
            self.phrase("C2:C E2.:C7 F2:F F#2:o",
                        "0C5 1E5! 2G5 3C6!/1.64 5E5+Bb5!/1.66 7G5. "
                        "8C5+A5- 9A5+C6!/1.58 11F5 12F#5. 13A5! 14Eb5 15C5", stretch=(1., .99))
        else:
            self.phrase("C2:C E2.:C7 F2:F F#2:o",
                        "0G4+C5. 0.75Eb5/.24 1C5+E5!/1.65 3G5 4A5. 5E5+Bb5!/1.5 7G5 "
                        "8C5+A5! 9A5+C6/1.7 11A5 13A4+Eb5!/1.66 15A4", stretch=(1., .99))
        if to_trio:
            self.phrase("G2.:C G1:G C2:C C2.:C7",
                        "0G4+C5. 1C5+E5!/1.62 3C5 4B4+D5. 5G4+B4!/1.7 7D5 "
                        "8E5+G5! 9G5+C6!/1.5 11G5 12E5+Bb5!/2.5",
                        stretch=(.99, 1.065))
        else:
            self.phrase("G2.:C G1:G C2:C -",
                        "0C5+G5! 1C5+E5!/1.85 3C5. 4B4+D5 5G4+B4!/1.6 7D5 "
                        "8G4+C5+E5. 9C5+E5+G5!/1.65 11C5.",
                        "12C3. 13B2. 14Bb2. 15A2.", (1., 1.06))

    def trio(self):
        self.mark("Hiding behind the door")
        # Calls end in space for a lower-register retort. The minor iv
        # repeats the question with a lowered third.
        if self.bass_first:
            self.phrase("F2:F - F2:Fm -",
                        "1C5+A5. 2F5. 3A5+C6!/1.52 9C5+Ab5. 10F5. 11Ab5+C6!/1.5",
                        "4C3 5D3 6F3 7A3 12D3 13F3 14Ab3 15B3", (1.045, 1.025),
                        cut=[8])
            self.phrase("E2:C - A1:A E2.:A",
                        "0E5+G5!/2.3 3C5. 7C5 8C#5- 9E5! 10G5 11Bb5!/1.7 13A5! 14E5 15C#5",
                        "4C3 5D3 6Eb3 7E3", (1., .985))
        else:
            self.phrase("F2:F C2.:F F2:Fm C2.:Fm",
                        "1C5+A5!/1.6 3F5. 5A5+C6!/1.8 8Ab5+C6. 9F5+Ab5!/2.22 12F5 13D5 14C5",
                        stretch=(1.035, 1.02))
            self.phrase("E2:C - A1:A E2.:A",
                        "0G4+C5+E5!/1.5 2E5. 3C5. 5G4! 6A4 7C5 "
                        "9A4+C#5!/1.65 11E5 12G5! 13Bb5 14G5 15E5",
                        "4G2+G3! 6F2+F3.", (1., .98))
        self.phrase("D2:D A1:D D2:D -",
                    "0D5+F#5! 1F#5+A5!/1.6 3D5. 4F#5 5A5+C6!/1.58 7A5 "
                    "8C6. 9A5! 10F#5 11D5 12C5. 13A4. 14F#4. 15D4.",
                    "12D3! 13C3 14A2 15F#2", (.98, .955))
        self.mark("Trip!")
        self.stop = self.bar * 8
        # All hands land at once. Score the gap as silence so the audit
        # preserves the wait. A tentative tap restarts the performance.
        if self.bass_first:
            self.phrase("- - - -", "0G4+B4+F5!/.52 9B5. 11D6. 13F5. 14D5 15B4",
                        "0G1+G2!/.66 12G2+D3!", (1.18, 1.065), cut=[1, 8])
        else:
            self.phrase("- - - -", "0F4+B4+F5!/.54 11F6. 13B5. 14G5. 15D5.",
                        "0G1+G2!/.6 12G2+G3.", (1.12, 1.05), cut=[1, 10])

    def finale(self):
        self.mark("The getaway")
        self.hook(True)
        # The octave answer follows the contour of the bass.
        self.phrase("D2:D G1:G C2:C E2.:C7",
                    "0D5+F#5. 1F#5+A5!/1.58 3D5. 4B4+G5. 5D5+F5!/1.66 7B4 "
                    "8C5+C6! 9B4+B5 10Bb4+Bb5 11A4+A5 12G4+G5! 13E5 14C5 15Bb4",
                    stretch=(.98, .96))
        if self.bass_first:
            self.phrase("F2:F F#2:o G2.:C G1:G",
                        "0A4. 1C5!/1.58 3F5. 4A5. 5A5+C6!/1.61 7A5 "
                        "8G5. 9C5+E5! 10C5 11G4 12B4. 13D5! 14F5 15B5",
                        stretch=(.97, 1.02))
        else:
            self.phrase("F2:F F#2:o G2.:C G1:G",
                        "0A4 1C5 2F5 3A5! 4C6. 5Eb6!/1.62 7C6 "
                        "8G4+G5! 9E4+E5 10C4+C5 11G4. 12B4. 13D5! 14G5 15B5",
                        stretch=(.96, 1.015))
        self.mark("Button")
        # A clipped octave answer and a final low, dry major-sixth chord.
        self.phrase("C2:_ - - -",
                    "0E5+G5+C6!/1.55 3C5+E5+G5! 6G4+B4+F5! 8C4+E4+A4+C5!/1.55",
                    "3E2+E3! 6G1+G2! 8C2+G2+C3!/1.66",
                    (1.095, 1.08))

    def write(self):
        self.intro()
        self.strain(False, self.bass_first)
        if self.bass_first:
            self.trio()
        self.strain(True, not self.bass_first)
        if not self.bass_first:
            self.trio()
        self.finale()
        self.events.sort(key=lambda e: e.at)
        assert sum(len(p['pitches']) for p in self.audit) == sum(
            e.role == 'lead' for e in self.events)
        return self

    def perform(self):
        # Each beat has a single absolute start time, shared by both hands.
        bpm = self.bpm
        timing = stream(self.seed, 'tempo')
        durations = [60 / bpm * ratio * timing.uniform(.988, 1.012)
                     for ratio in self.stretch for _ in range(4)]
        clock = np.cumsum([.065] + durations)
        def stamp(x):
            i = int(x // 2)
            u = x - 2*i
            return clock[i] + (u*self.lilt if u < 1 else self.lilt + (u-1)*(1-self.lilt)) * durations[i]

        for section, at in self.markers:
            print(f"{stamp(at):5.2f}s  {section}")
        print(f"Resume {stamp(self.stop + (9 if self.bass_first else 11)):.2f}s, "
              f"final chord {stamp(self.bar * 8 - 8):.2f}s")
        hands = {part: stream(self.seed, part) for part in ['lead','bass','reply','chop']}
        played = []
        for e in self.events:
            touch = hands[e.role]
            offset = {'lead':.002, 'bass':-.006, 'chop':.005, 'reply':-.003}[e.role]
            start = stamp(e.at) + offset + touch.uniform(-.005,.005)
            gate = (stamp(e.at + e.gate) - stamp(e.at)) * touch.uniform(.94,1.04)
            # Build across short runs, relax for the trio.
            drive = 1 + .04*np.sin(e.at*.11)
            if self.stop - 48 <= e.at < self.stop - 16:
                drive *= .84
            if e.at >= self.bar*8 - 32 or e.at == self.stop:
                drive *= 1.075
            v = e.force * drive * touch.uniform(.96, 1.04)
            for i, k in enumerate(e.keys):
                roll = .0032 * i + touch.uniform(-.0015,.0015)
                support = .82 if e.role == 'lead' and i+1 < len(e.keys) else 1.
                played.append((start + roll, k, gate, min(v * support, 1.)))
        return sorted(played), clock[-1] + .21


# Upright piano. Model each key's strings once. Keep the bright harmonics
# on a separate bus so a harder strike changes the spectrum as well as level.
def noise_band(rng, n, lo, hi):
    sos = signal.butter(2, (lo, hi), btype='bandpass', fs=SR, output='sos')
    y = signal.sosfilt(sos, rng.standard_normal(n))
    return y / np.std(y)


@lru_cache(maxsize=88)
def strings(midi):
    rng = np.random.default_rng(7000 + midi)
    x = (midi - 61) / 35
    cents = 9 * x**3 + rng.uniform(-.85, .85)
    f = 440 * 2**((midi - 69 + cents / 100) / 12)
    # Stiffer wire at both ends of the keyboard. Align partial 1 with f.
    stiff = .000083 + .000115 * 2**((midi-60)/7.4) + .00012 * 2**((39-midi)/6.)
    strike = rng.uniform(.124,.134) - .020 * x
    spread = rng.uniform(.00114,.00225)
    t = np.arange(int(SR*1.42), dtype=np.float64) / SR
    core = np.zeros_like(t)
    edge = np.zeros_like(t)
    for j in range(1, min(70, int(14900 / f)) + 1):
        hz = j*f*np.sqrt((1 + stiff*j*j) / (1 + stiff))
        if hz > 15300:
            break
        # Felt contact, hammer-position notches, and body resonances.
        drive = np.sin(np.pi * j * strike) / np.sin(np.pi * strike)
        amp = drive * j**-1.18 / np.sqrt(1 + (hz / (3250 + f*1.8))**3)
        amp *= (hz / np.hypot(hz, 108))**1.43
        amp *= rng.uniform(.79, 1.19)
        amp *= 1. + .07*np.exp(-((hz-565)/240)**2)
        fast = .32 + .42*hz/(hz + 1700)
        a = .91 + .00064*hz + .011*j
        b = 9 + .0044*hz + .22*j
        length = min(len(t), int(SR * 9 / a))
        u = t[:length]
        wave = np.sin(2*np.pi*hz*u + rng.uniform(-1.9, 1.9))
        if midi < 33:
            wave *= 1 + .22*np.sin(2*np.pi*u*rng.uniform(1.3, 5.5))
        else:
            # A pair (bass) or a unison of three. The sidebands have a
            # shorter lifetime than the centre mode as the bridge couples them.
            beat = 2*np.pi*hz*spread*u*rng.uniform(.76,1.31)
            wave *= .61 + .39*np.cos(beat) if midi < 46 else .56 + .44*np.cos(beat)
        envelope = (1-fast) * np.exp(-a*u) + fast * np.exp(-b*u)
        wave *= amp * envelope
        high = 1 - np.exp(-((j-1)/3.7 + hz/6800)**1.23)
        core[:length] += wave * (1 - high)
        edge[:length] += wave * high
    contact = .0019 + .004 / (1 + f/240)
    rise = 1 - np.exp(-(t/contact)**1.7)
    core *= rise
    edge *= rise
    # A short, mostly low-pitched soundboard knock and a lighter felt tick.
    h = t[:int(.097 * SR)]
    thud = noise_band(rng, len(h), 105, 610)
    knock = noise_band(rng, len(h), 1150, 5200)
    hit = (.20 * thud * np.exp(-h/.013) + .155 * knock * np.exp(-h/.0063))
    edge[:len(h)] += hit * (1 - np.exp(-h/.00055))
    return core, edge


def piano(played, duration, seed):
    sound = np.zeros((int(SR * duration), 2))
    rng = np.random.default_rng(stream(seed, 'mechanism').getrandbits(63))
    for at, k, gate, v in played:
        core, edge = strings(k)
        start = round(at * SR)
        tau = .060 + .042 * ((k-65)/42)**2 + .041 * np.clip((k-75)/16, 0, 1)
        size = min(len(core), int(SR * (gate + 9*tau)), len(sound)-start)
        t = np.arange(size) / SR
        tone = core[:size] + (.32 + 1.46*v*v) * edge[:size]
        release = np.maximum(0, t-gate)
        tone *= np.exp(-release / tau) * (.23 + .77 * np.exp(-release/.55))
        j = round(gate*SR)
        n = min(size-j, int(.047 * SR))
        if n > 0:
            tone[j:j+n] += .014 * noise_band(rng, n, 170, 1250) * np.exp(-t[:n]/.011)
        tone *= (.30 + .70*v) * v * (1 - .13 * np.tanh((k-64)/23))
        angle = np.pi/4 + .27 * np.tanh((k - 62)/26)
        sound[start:start+size,0] += tone * np.cos(angle)
        sound[start:start+size,1] += tone * np.sin(angle)
    return sound


def room(sound):
    # A shared radiating board, then two ears in a small wooden hall.
    mono = sound.mean(axis=1)
    body = np.zeros_like(mono)
    for f, q, gain in [(118, 3, .27), (213, 5, .23), (345, 5, .18),
                       (815, 3, -.19), (1920, 2, .19), (3180, 2.5, .15)]:
        body += gain * signal.lfilter(*signal.iirpeak(f, q, fs=SR), mono)
    sound += body[:,None]
    rng = np.random.default_rng(3082)
    t = np.arange(int(.86*SR))/SR
    for ear, early in enumerate([[(.0063,.14),(.013,.08),(.026,.072),(.034,.043)],
                                 [(.0087,.12),(.015,.10),(.022,.067),(.038,.046)]]):
        ir = noise_band(rng, len(t), 140, 4300) * np.exp(-t/.139) * np.minimum(1, t/.038)**2
        ir *= .138 / np.linalg.norm(ir)
        for delay, gain in early:
            ir[int(delay*SR)] += gain
        reflection = signal.oaconvolve(mono + body, ir)
        sound[:,ear] += reflection[:len(sound)]
    return signal.sosfilt(signal.butter(2, 36, btype='highpass', fs=SR, output='sos'),
                          sound, axis=0)


def master(sound):
    sound[-int(SR*.11):] *= np.linspace(1,0,int(SR*.11))[:,None]**2
    sound *= 10**(-18/20) / np.sqrt(np.mean(sound*sound))
    # A soft knee on exceptional transients. Leave space for codec overshoot.
    ceiling, knee = 10**(-1.1/20), .674
    high = np.abs(sound) > knee
    sound[high] = np.sign(sound[high]) * (knee + (ceiling-knee) *
        np.tanh((np.abs(sound[high])-knee)/(ceiling-knee)))
    assert np.isfinite(sound).all()
    return np.rint(sound * 32767).astype('<i2')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--seed', type=int, required=True)
    ap.add_argument('--out', required=True, help='Output basename without an extension')
    args = ap.parse_args()
    rag = Rag(args.seed).write()
    print(f"Seed {args.seed}, {rag.bpm:.1f} bpm, transpose {rag.shift:+d} semitones")
    performed, duration = rag.perform()
    audio = master(room(piano(performed, duration, args.seed)))
    wavfile.write(args.out + '.wav', SR, audio)
    Path(args.out + '.json').write_text(json.dumps(rag.audit, indent=2) + '\n', encoding='utf8')
    y = audio.astype(float)/32768
    print(f"{len(y)/SR:.2f} s, peak {20*np.log10(np.max(np.abs(y))):.2f} dBFS, "
          f"RMS {10*np.log10(np.mean(y*y)):.2f} dBFS")


if __name__ == '__main__':
    main()
