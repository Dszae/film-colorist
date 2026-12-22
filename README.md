# Film Colorist

Give your AI agent a video. Get it back colour graded, shot by shot, with the sound intact. You don't need DaVinci Resolve or any other editor.

Made for Claude, Codex, Antigravity, Cursor, Gemini CLI, GitHub Copilot and other tools that read [Agent Skills](https://agentskills.io).

![Three shots from one video, ungraded on the left and graded on the right](docs/video.jpg)

It finds every cut, fixes exposure and colour in each shot, matches shots that belong together, adds a look, checks its own work, and exports a finished `.mp4` or a ProRes `.mov`.

## Install

Copy the `skills/film-colorist` folder to the right place:

| Tool | For all projects | For one project |
|---|---|---|
| Codex | `~/.agents/skills/` | `.agents/skills/` |
| Antigravity | `~/.gemini/config/skills/` | `.agents/skills/` |
| Claude Code | `~/.claude/skills/` | `.claude/skills/` |
| Cursor, Gemini CLI, GitHub Copilot | see the tool's own docs | `.agents/skills/` |

Or, with Node.js, let the [skills installer](https://github.com/vercel-labs/skills) do it. It asks which tools you use:

```
npx skills add Dszae/film-colorist
```

Restart the tool afterwards. Then ask for a grade, or name the skill: `$film-colorist` in Codex, `/film-colorist` in Claude Code.

Claude Code can also install it as a plugin:

```
/plugin marketplace add Dszae/film-colorist
/plugin install film-colorist@film-colorist
```

Claude app: zip the `skills/film-colorist` folder and upload it where you manage your skills.

The scripts need Python 3, [FFmpeg](https://ffmpeg.org/download.html) on your PATH, and:

```
pip install numpy pillow
```

Without them you get grading advice only, no finished video. Your agent also needs permission to run commands, and works best with a model that can see images, because it checks its own grade by eye.

## Ask it things like

- "Grade my short film. `final_cut.mp4`. Moody, cold, but keep the faces natural."
- "This Sony S-Log3 video looks flat and green. Fix it and make it cinematic."
- "Colour grade this wedding video, warm and soft."
- "Shots 4 and 7 are the same room but look different. Match them."
- "Make my iPhone travel video look like film."
- "Give me a teal and orange LUT for V-Log."

Then talk to it like a colorist: "warmer", "less contrast", "the third shot is too dark".

## What it does

**Grades the whole video.** Cuts are detected and every shot gets its own correction under one shared look. Soft windows can lift a face or darken the edges, and denoise, halation and film grain finish it.

**Measures first.** Waveform, parade and vectorscope from your footage, plus how far the skin sits from the skin line.

![Scopes for an underexposed S-Log3 frame](docs/scopes.jpg)

**Matches shots.** It works out the slope, offset and saturation that bring one shot to another. Below, a frame underexposed by 1.3 stops with a green cast, then the same frame matched and given the `film-print` look.

![Before and after matching and grading](docs/match.jpg)

**Has ten looks to start from**, and every value can be changed. Here are four of them.

![Three S-Log3 pictures through four looks](docs/looks.jpg)

**Makes LUTs** with a preview, for Premiere, Final Cut, CapCut, Resolve or a monitor.

**Knows the craft.** Seven guides cover colour management, correction, light, looks, matching, nodes and tools, and delivery. The agent opens only the one it needs.

**Helps in DaVinci Resolve too, if you use it.** Ask for a node tree, or let it place a LUT or CDL in Resolve Studio on a new grade version.

## Cameras

Sony S-Log3 (S-Gamut3.Cine and S-Gamut3), ARRI LogC3 and LogC4, Panasonic V-Log, Canon Log 2 and 3, RED Log3G10, Blackmagic Film Gen 5, Apple Log, Nikon N-Log, Fujifilm F-Log2, DJI D-Log, DaVinci Intermediate, HLG phone HDR, and normal Rec.709 video. HLG is recognised by itself. For log, say which camera you used.

The camera log curves and gamuts were checked against the [colour-science](https://www.colour-science.org/) library.

## Use the scripts on their own

```
cd skills/film-colorist/scripts
python render.py plan video.mp4 --look film-print --out grade.json
python render.py sheet grade.json --out sheet.png
python render.py export grade.json --out graded.mp4 --size 1080
```

`grade.json` holds one entry per shot, and you can edit it by hand. `python lut.py --list` shows every look, camera input and setting. `scopes.py`, `match.py` and `lut.py` also work alone.

## Limits

- Windows don't follow moving subjects. There's no tracking or automatic person mask.
- One camera format per video. If an edit mixes log and normal clips, grade the clips separately.
- A dissolve between shots changes grade halfway through it.
- Clipped highlights and crushed shadows can't be brought back.
- Output is SDR Rec.709. HLG video is converted, and PQ HDR isn't supported.
- The film looks are inspired by film, not measured from real stocks.
- DJI D-Log M isn't supported, because DJI hasn't published the curve.
- The optional Resolve bridge has only been tested against a stand-in, not a live session.
- For cinema or broadcast, check the result on a calibrated screen.

## Contributing

Useful things to send: a camera curve with a link to the maker's white paper, a look with a preview on three different shots, or a correction to a guide with your Resolve version. Run the tests first:

```
python -m unittest discover tests
```

## Credits

MIT licence. The pictures and demo video are made from public-domain or CC0 test images from scikit-image (Chelsea the cat, a coffee cup, a SpaceX rocket), encoded to S-Log3 for the demo. DaVinci Resolve is a trademark of Blackmagic Design. This project isn't affiliated with Blackmagic Design or the makers of any AI tool named here.
