# Programmatic Music

A Codex skill for composing original music in code and improving generators that sound predictable. It works with the host project's language, sound engine and musical style. The skill helps choose what a listener should remember, what should change and how to test the result.

**[Listen to all ten recordings in your browser](https://alexeymalafeev.github.io/programmatic-music/)**

## Install [v0.2.0 — “Hold the Groove”](https://github.com/AlexeyMalafeev/programmatic-music/releases/tag/v0.2.0)

Download **[programmatic-music-0.2.0.zip](https://github.com/AlexeyMalafeev/programmatic-music/releases/download/v0.2.0/programmatic-music-0.2.0.zip)**. Extract the `programmatic-music` folder into `~/.codex/skills/`, or into `$CODEX_HOME/skills/` if you use a custom location. Open a new Codex session and invoke `$programmatic-music`. The skill includes the [rhythm guide and Switchback case study](skills/programmatic-music/references/rhythm.md). It contains no recordings.

**[programmatic-music-examples-0.2.0.zip](https://github.com/AlexeyMalafeev/programmatic-music/releases/download/v0.2.0/programmatic-music-examples-0.2.0.zip)** is an optional offline collection. Extract it outside the skills directory and open `index.html` in a browser. It includes two takes each of *Slipstream* and *Mind the Step!*, plus their Python generators in `source/`.

GitHub’s source archives include all five scores and ten recordings. For installation from a checkout, see [Use the skill](#use-the-skill).

## Compare the demos

Start a track and switch between **A** and **B** to hear two performances at the same point in the recording. The seed is the number that selects a repeatable performance.

| Score | What to listen for | Seeds |
| --- | --- | --- |
| [Slipstream](examples/chase.py) | A racing cue in drum and bass. Compare the reply to the bass hook at 0:06, the change of harmony at 0:22 and the retreat into half time at 0:39. | 18, 27 |
| [Mind the Step!](examples/ragtime.py) | A rag for a silent comedy. The left hand gets a bigger role in B. The comic stop moves from about 0:34 to 0:23. | 17, 42 |
| [Switchback](examples/switchback.py) | A 48-second arcade loop in 4/4 at 160 BPM. Listen for the snare on beats two and four throughout. At 0:12 the two takes split into a fast exchange and a bass feature. They trade places at 0:24 and bring the theme back at 0:36. | 37, 96 |
| [Pocket Change](examples/pocket.py) | Funk at 100 BPM. A opens with brass answers and B with a clavinet riff. Try [the bass break](https://alexeymalafeev.github.io/programmatic-music/#pocket) at 0:19 in B and 0:28 in A. Listen for the snare turning into a rim click on the same beats. | 82, 41 |
| [Lantern Tide](examples/lantern.py) | A chamber piece in 6/8. Follow [the two low harp notes in each bar](https://alexeymalafeev.github.io/programmatic-music/#lantern). At 0:24 the plucked cello takes over the pulse under a rising flute line in A and a harp solo in B. | 25, 34 |

For offline playback of all ten recordings, open `examples/listen/index.html` in a local checkout. The examples synthesise the instruments in Python. The racing cue follows a supplied sequence of game states offline. Use the rendered WAV for sample-accurate looping. The compressed listening copies can have encoder padding.

## Use the skill

For installation from source, copy [skills/programmatic-music](skills/programmatic-music) into your Codex skills directory. On macOS or Linux, run this from a fresh checkout for a first installation.

```sh
skills_dir="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$skills_dir"
test ! -e "$skills_dir/programmatic-music" && cp -R skills/programmatic-music "$skills_dir/"
```

Open a new Codex session and try one of these prompts.

> Use $programmatic-music to write a game score in Web Audio. Keep the bass groove recognisable as the player moves between exploration and danger. Show what happens if they turn back halfway through a transition.

> Use $programmatic-music to find why the lead sounds repetitive even though the notes change. Preserve the tone, compare two versions with the same seed and include a quiet passage.

> Use $programmatic-music to compose three original guitar and percussion cues for a short film. Give each a different sense of time and let one musical idea connect them.

The instructions and [optional phrase checker](skills/programmatic-music/references/audit.md) are self-contained. The checker uses the Python standard library. It compares timing and melodic movement even if the key or pace changes. The checker's counts describe the score. A repeated hook can be intentional.

## Reproduce the examples

From the repository root with Python 3.10 or later, create an isolated environment and render all ten takes.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r examples/requirements.txt
python examples/render.py
python -m unittest discover -s tests -v
```

The renderer writes WAV files and foreground phrase data to `build/` and runs the checker for each pair. On macOS, `python examples/render.py --previews` also rebuilds the listening copies and waveform data with `afconvert`. To refresh only the two newest scores, run `python examples/render.py --previews --only pocket lantern`. The tests cover the checker, musical decisions across 64 seeds per score, state changes, the piano rest, drum timing and the loop boundary.

Try a different route through the racing cue with positive even numbers of bars per state. Each generator accepts `--seed` and an output path without the file extension.

```sh
python examples/chase.py --seed 18 --route cruise:4,pursuit:8,overdrive:4,escape:4 --out build/short
python skills/programmatic-music/scripts/phrase_audit.py build/chase-18.json build/short.json
```

Compare the same part and musical units across files. *Slipstream* exports two-bar bass phrases, *Pocket Change* exports one bar of bass at a time and *Mind the Step!* exports the upper melody. *Switchback* and *Lantern Tide* export one bar of lead at a time. A different unit can reveal a shorter pattern hidden inside the first comparison.

## Licence

The [MIT licence](LICENSE) covers this repository, including the skill instructions, code, documentation, example scores and recordings. You can use, modify and share them in personal or commercial projects. Include the copyright and permission notice when redistributing copies or substantial portions. Both release downloads include the notice.

You can use the skill to create your own music without adopting the MIT licence for your project.
