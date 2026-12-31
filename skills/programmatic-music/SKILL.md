---
name: programmatic-music
license: MIT
metadata:
  version: "0.2.0"
description: Compose, implement, test or refine original music generated in code. Use for procedural scores, generative composition, adaptive game music, algorithmic MIDI, synthesised soundtracks, and requests to fix an unsteady groove, vary repetitive phrases or give tracks distinct identities.
---

# Programmatic music

Write the music in the user's medium. Keep the composition editable. In an existing project, trace how a piece starts, how decisions reach the listener, and what the project saves for replay. Preserve the sound and behaviour the user likes. For a complaint about repetition, identify the recurring audible event before changing the generator.

## Give the music an identity

- Translate the brief into a musical action a listener could recognise, such as a bass that interrupts the singer, a pulse that fractures under pressure, or a texture that gradually shifts from scratches to pitched sound. Decide what stays recognisable and what can change.
- For different tracks or worlds, choose contrasting **rules** for the clock, the relationships between parts and the overall form. Try describing each without instruments, adjectives or tempo. If the descriptions still match, change how the parts behave. A new patch, key or seed alone rarely gives a second piece its own identity.
- For related variations, choose a family of gestures once per piece. Give the player a reason to remember one before transforming it. A hook, groove, bass pattern, recurring silence or sound colour can provide continuity. Keep useful repetition, including a strict loop or ostinato when it serves play.

## Decide what keeps time

Decide whether the music should invite a steady tap, deliberately change its pulse or float in free time. For a groove, name what the listener can follow. Keep that cue audible when other parts become adventurous, or let another voice take it over. Plan which accents survive each transition and which change together.

For music with a beat or a rhythm that feels wrong, use [Rhythm and groove](references/rhythm.md). Check whether you can follow the intended pulse in the full mix through a busy passage, a sparse one, transitions and any loop join. An accurate clock alone cannot tell you this.

## Write at more than one timescale

1. Sketch a route through the piece. Give sections distinct jobs, an audible arrival and a way out. In open-ended music, decide when material can return, how long a state can last and what happens if nothing triggers a transition.
2. Shape phrases as whole gestures. Choose a destination, rhythmic placement and span, including any pickup or rest. Let note count follow the gesture. A short answer might interrupt a long question, another might arrive late, and sometimes the accompaniment takes the turn. Derive the interior from a motif, groove, voice-leading or a sound process suited to the idiom.
3. Coordinate the parts. Assign space, register and accents by ear. Let one layer react to another's gaps or sustain through its activity. Vary who leads, who drops out and how they re-enter. Check the combined attacks. Two varied parts can add up to a continuous mechanical grid.
4. Vary performance within the chosen idiom. Couple emphasis to duration, articulation, envelope or timbre. Share a timing reference between parts that should lock. Save independent jitter for a reason.

When inventing alternatives or repairing repetition, use [Variation techniques](references/variation.md). For expressive timing, instrument design or a mix that hides musical detail, use [Performance and sound](references/performance.md). For interactive scores, seamless loops or reproducible playback, use [Runtime decisions](references/runtime.md).

## Make decisions reproducible

Where appropriate, separate planning from rendering. Expose musical decisions as named data or events. When using randomness, make the seed controllable and separate structural choices from sample noise and effects. Prefer bounded alternatives with a musical fallback over rerolling until something passes. Let decisions depend on what was just heard. Check after quantisation, omissions, voice limits and other playback rules that can erase the intended variety.

## Check what reaches the listener

- For a generator, compare a repeat of the same seed and inputs with several changed seeds. Check recognisable identity **within** a take and distinct musical decisions **between** takes. Inspect quiet, full and transitional states. Test long enough to hear a second return or expose a short cycle. For a fixed cue, check the requested hits, duration and ending instead.
- When phrase repetition matters, compare onset patterns, note counts, direction, interval sequences and rest placement separately. For optional quantitative checks with exported event data, see [Phrase audit](references/audit.md). Inspect the musical result behind each finding. A deliberate refrain can be the best part.
- Render a representative passage when possible. Check levels, unintended silence, clipping, cut tails and boundaries. For a revision, compare against the old passage with matched inputs and similar loudness. Listen in context and isolate a part when useful. Separate listening impressions from measurements. If audio cannot be heard, say so and give the user playable examples with specific moments to compare.
- Deliver the requested implementation and report the musical changes, how to reproduce the examples and any meaningful trade-offs. Explain any effect on existing saved music.
