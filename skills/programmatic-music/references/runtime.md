# Runtime decisions

Choose the simplest transport that fits the brief. A transport is the clock and position shared by the parts. An offline export can just map score positions to samples. A live score also needs to know what the player is doing and when a change can be heard.

## React without thrashing

- Distinguish a short event from a sustained state. A hit can have an immediate accent while the band changes at the next usable subdivision, bar, cadence or texture boundary. Budget the maximum wait in seconds at the slowest tempo. A fast game can need much less than a bar.
- For continuous input, smooth or use separate thresholds for entering and leaving a state. Use a minimum stay when it makes musical sense. Coalesce requests before a pending transition. Decide what a reversal, pause, seek, game over or a jump across several states does.
- Keep phase and harmony compatible when adding layers. Clear conflicting notes at the pivot, allow compatible releases to finish, and leave headroom for overlaps. Reserve space for dialogue or play cues. Increasing intensity can mean shorter rests, higher register, sharper accents or a change of metre. Compare at similar loudness.
- For open play, separate the large form from short variations. Keep developing an idea while a state persists. On re-entry consider continuing a suspended phrase, recalling the last gesture with a new ending or using a short lead-in.

## Make time explicit

Map absolute score positions to sample frames using the tempo map. Rounding every inter-note duration independently accumulates drift. Keep swing and tempo changes in that map so parts agree. For a live engine, schedule against its audio clock with bounded lookahead. Separate planning work from the render callback. Follow the host's rules for memory, locks and voice limits.

For an exact loop, choose a compatible last harmony, bass motion and pickup. Schedule events in a half-open interval so the downbeat occurs once. For cyclic effects, warm up the mix for full cycles until the tail stabilises, then extract one exact cycle. For evolving loops carry voice and effect state forward. Audition several joins, including a cold start. Check the step and slope across the seam against nearby samples, note releases and drum phase. A zero crossing alone cannot settle this.

## Keep takes recoverable

Use stable named random streams, e.g. one for form, one per part and one for timbre. Avoid process-dependent hashes. Keep seed, options and generator version when old pieces must replay. An adaptive performance also needs the input timeline or a recorded score to reproduce the original path. Compare note events across block sizes and frame rates. Use sample checksums only where the render environment makes them meaningful.

Exercise the extremes, held input, rapid reversals around a threshold, and a change just before and just after a boundary. Inspect actual timestamps and active voices. A scripted render demonstrates the arrangement. A live input test is needed to establish runtime latency.
