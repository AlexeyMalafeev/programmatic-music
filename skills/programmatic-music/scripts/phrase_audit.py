#!/usr/bin/env python3
"""Find recurring patterns in ordered phrases from one foreground part per JSON file.

Example file
  [{"section":"A", "onsets":[0,1.5,2], "pitches":[60,64,62], "span":4}]

Use beats or seconds from the phrase start. The span includes rests. Supply
one pitch per attack on a common scale such as semitones. Omit pitches for
percussion. Use empty onsets for a rest. Section names are optional labels.

Rhythm uses each onset divided by the span, preserving the initial gap and
the time from the final attack to the boundary. Note releases are unknown.
Onset fractions and pitch steps are rounded to four decimal places.
Each row shows the most frequent repeat, longest run and longest cycle
of two to eight phrases, when present. File comparisons give one example
shared by the most files. Use the locations to decide where to listen.
"""

import argparse
import json
import math
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path


MEASURES = ("Attack count", "Rhythm", "Intervals", "Contour", "Rhythm + intervals")


def number(value):
    return type(value) in (int, float) and math.isfinite(value)


def phrase(data, index):
    if not isinstance(data, dict):
        raise ValueError("expected a phrase object")
    section = data.get("section", "")
    if not isinstance(section, str) or not section.isprintable():
        raise ValueError("section must be a printable string")
    span = data.get("span")
    if not number(span) or span <= 0:
        raise ValueError("span must be a positive finite number")
    onsets = data.get("onsets")
    if not isinstance(onsets, list) or not all(number(x) and 0 <= x < span for x in onsets):
        raise ValueError("onsets must be an array of numbers from zero up to but excluding span")
    if any(b <= a for a, b in zip(onsets, onsets[1:])):
        raise ValueError("onsets must increase strictly")

    rhythm = tuple(round(x / span, 4) for x in onsets)
    steps = None
    if "pitches" in data:
        pitches = data["pitches"]
        if (not isinstance(pitches, list) or len(pitches) != len(onsets)
                or not all(number(x) for x in pitches)):
            raise ValueError("pitches must be an array with one finite number per onset")
        steps = tuple(round(b - a, 4) for a, b in zip(pitches, pitches[1:]))
        if not all(number(step) for step in steps):
            raise ValueError("pitch steps must be finite")

    # A single attack has no melodic direction. Missing steps break melodic runs.
    contour = None
    if steps:
        contour = "".join("U" if x > 0 else "D" if x < 0 else "=" for x in steps)
    return {
        "location": f"#{index} ({section})" if section else f"#{index}",
        "Span": span,
        "Attack count": len(onsets),
        "Rhythm": rhythm,
        "Intervals": steps or None,
        "Contour": contour,
        "Rhythm + intervals": (rhythm, steps if rhythm else None),
    }


def read_stream(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        raise ValueError("expected an array of phrases")
    result = []
    for index, item in enumerate(data, 1):
        try:
            result.append(phrase(item, index))
        except (ValueError, OverflowError) as error:
            raise ValueError(f"phrase {index} — {error}") from error
    return result


def longest_run(values):
    start = 0
    best = (0, 0)
    for value, group in groupby(values):
        size = sum(1 for _ in group)
        if value is not None and size > best[0]:
            best = (size, start)
        start += size
    return best


def longest_cycle(values):
    """Find the longest stretch of complete repeats with period two to eight."""
    best = (0, 0, 0)
    for period in range(2, min(8, len(values) // 2) + 1):
        # A run of p matches at distance p means two copies of a p-phrase unit.
        matches = [a is not None and a == b for a, b in zip(values, values[period:])]
        start = 0
        for match, group in groupby(matches):
            size = sum(1 for _ in group)
            length = (1 + size // period) * period
            if match and size >= period and length > best[0]:
                unit = values[start:start + period]
                # Skip constant runs and multiples of a shorter cycle.
                if not any(unit == unit[:i] * (period // i) for i in range(1, period)):
                    best = (length, period, start)
            start += size
    return best


def describe(measure, value):
    if measure == "Rhythm + intervals":
        rhythm, steps = value
        if not rhythm:
            return "rest"
        melody = "unpitched" if steps is None else "single note"
        if steps:
            melody = describe("Intervals", steps)
        return f"{describe('Rhythm', rhythm)} + {melody}"
    if isinstance(value, tuple):
        if not value:
            return "rest"
        items = " ".join(f"{x:g}" for x in value[:8])
        return f"[{items}{' …' if len(value) > 8 else ''}]"
    text = str(value)
    return text if len(text) <= 24 else text[:24] + "…"


def report(stream):
    # Different files may express spans in different units.
    for measure in ("Span", *MEASURES):
        values = [item[measure] for item in stream]
        counts = Counter(value for value in values if value is not None)
        if not counts:
            continue
        total = sum(counts.values())
        parts = [f"{len(counts)} distinct in {total} {'phrase' if total == 1 else 'phrases'}"]
        value, count = counts.most_common(1)[0]
        if count > 1:
            first = stream[values.index(value)]["location"]
            parts.append(f"{describe(measure, value)} × {count} from {first}")
            size, start = longest_run(values)
            if size > 1:
                parts.append(f"run of {size} from {stream[start]['location']}")
            length, period, start = longest_cycle(values)
            if length:
                parts.append(f"cycle of {period} phrases × {length // period} from {stream[start]['location']}")
        print(f"  {measure:<19} " + " | ".join(parts))


def compare(streams):
    print(f"\nAcross {len(streams)} files")
    rest_files = sum(any(not item["Rhythm"] for item in stream) for stream in streams)
    print(f"  Full rests in {rest_files} files, excluded from shared patterns")
    for measure in MEASURES:
        locations = defaultdict(dict)
        for index, stream in enumerate(streams, 1):
            for item in stream:
                if item["Rhythm"] and item[measure] is not None:
                    locations[item[measure]].setdefault(index, item["location"])
        if not locations:
            continue
        shared = [key for key in locations if len(locations[key]) > 1]
        line = f"  {measure:<19} {len(shared)} shared {'pattern' if len(shared) == 1 else 'patterns'}"
        if shared:
            key = max(shared, key=lambda k: len(locations[k]))
            hits = locations[key]
            examples = ", ".join(f"[{i}] {loc}" for i, loc in list(hits.items())[:3])
            line += f" | {describe(measure, key)} in {len(hits)} files at {examples}"
        print(line)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("files", nargs="+", type=Path, metavar="FILE")
    args = parser.parse_args()
    streams = []
    for path in args.files:
        try:
            streams.append(read_stream(path))
        except (OSError, ValueError, RecursionError) as error:
            parser.error(f"{path} — {error}")

    print("Phrase numbers start at 1. Rhythm uses fractions of the full span. U/D/= mean up/down/same.")
    for index, (path, stream) in enumerate(zip(args.files, streams), 1):
        rests = sum(not item["Rhythm"] for item in stream)
        print(f"\n[{index}] {path} — phrases {len(stream)}, rests {rests}")
        report(stream)
    if len(streams) > 1:
        compare(streams)


if __name__ == "__main__":
    main()
