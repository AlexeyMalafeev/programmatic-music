# Phrase audit

When a part feels repetitive, export one chronological JSON array per take of that part. Use the events that actually sound. Mark phrase boundaries musically, keeping section labels where useful. For polyphony, follow one voice, or collapse simultaneous attacks and omit pitches to inspect the combined rhythm.

```json
[
  {"section":"A", "span":4, "onsets":[0,1.5,2], "pitches":[60,64,62]},
  {"section":"B", "span":4, "onsets":[0.5,1,2,3], "pitches":[62,65,64,60]}
]
```

Use positive spans including rests and strictly increasing relative onsets in the same units, starting at or after zero and before the end. Optional pitch numbers use a consistent interval scale. Section is optional. Keep empty phrases for planned silence. For loose timing, inspect a second export snapped to a meaningful musical grid so small jitter does not disguise a repeated pattern.

From the skill directory, run the standard-library helper with Python 3.

```sh
python3 scripts/phrase_audit.py take1.json take2.json
```

The report identifies recurring patterns, consecutive runs and cycles of two to eight phrases. Sections locate examples. Runs continue across section boundaries within a take. Onsets are divided by the phrase span, pitches become successive differences, and both are rounded to four decimal places. This catches transposition and uniform tempo changes. Absolute spans are compared only within a file. Full rests count towards patterns and cycles within a take. Across takes the report lists silence separately and counts shared patterns containing attacks. The helper cannot distinguish a sustained final note from the same attack followed by silence.

Try another unit of analysis if the result conflicts with what you hear. A fixed one-bar call with a different answer every time may yield all unique two-bar phrases. Split each pair and rerun the comparison. For a pickup spanning the boundary, shift the window to start with that pickup. Compare the same units across takes.

Use the report to locate passages for comparison. A fixed rhythm with evolving harmony can be intentional. Compare the rhythm alone, then the pitch movement and the role of the returning material. This analysis cannot infer articulation, orchestration or listener fatigue.
