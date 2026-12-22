# davinci-colorist

A Claude skill that grades like a colorist. Give it a clip and it measures the frame, says what's wrong, and hands back a node-by-node grade for DaVinci Resolve, a matched shot, or a `.cube` LUT with a before/after preview.

![Three S-Log3 pictures through four of the ten looks](docs/looks.jpg)

## Install

Claude Code:

```
/plugin marketplace add Dszae/davinci-colorist
/plugin install davinci-colorist@davinci-colorist
```

Or copy `skills/davinci-colorist` into `~/.claude/skills/`.

Claude app: zip the `skills/davinci-colorist` folder and upload it where you manage your skills.

The scripts need Python 3, [FFmpeg](https://ffmpeg.org/download.html) on your PATH, and:

```
pip install numpy pillow
```

Without them you still get the grading advice, just no measuring or LUTs.

## Ask it things like

- "This S-Log3 clip looks flat and green. Fix it. `interview.mov`"
- "Match shot 12 to shot 10. Same room, different camera."
- "Build me a node tree for a night exterior short film, free version of Resolve."
- "Make a film print LUT for my V-Log footage and show me a preview."
- "Why does my export look washed out in QuickTime?"
- "Here's a still from a film I like. How do I get close to it?"

## What it does

**Reads the frame.** Waveform, parade and vectorscope from your clip, plus how far the skin sits from the skin line.

![Scopes for an underexposed S-Log3 frame](docs/scopes.jpg)

**Matches shots.** It works out the slope, offset and saturation that bring one shot to another. Below, a frame underexposed by 1.3 stops with a green cast, then the same frame matched and given the `film-print` look.

![Before and after matching and grading](docs/match.jpg)

**Makes LUTs you can place properly.** Either DaVinci Wide Gamut in and out, for use inside a colour-managed tree, or camera log straight to Rec.709. There are ten looks to start from, and every value can be changed.

**Knows the craft.** Seven guides cover colour management, correction, light, nodes and tools, looks, matching and workflow, and delivery (SDR, web, HDR, DCP). Claude opens only the one it needs.

**Works in Resolve Studio.** It can read your node tree and put a LUT or CDL on an empty node. It always creates a new grade version first, so your old grade stays.

## Cameras

Sony S-Log3 (S-Gamut3.Cine and S-Gamut3), ARRI LogC3 and LogC4, Panasonic V-Log, Canon Log 2 and 3, RED Log3G10, Blackmagic Film Gen 5, Apple Log, Nikon N-Log, Fujifilm F-Log2, DJI D-Log, DaVinci Intermediate, and Rec.709.

The curves and gamuts were checked against the [colour-science](https://www.colour-science.org/) library.

## Use the scripts on their own

```
cd skills/davinci-colorist/scripts
python scopes.py clip.mov@12.5 --input slog3 --png scopes.png
python match.py shot.mov@3 hero.mov@10 --input slog3 --out match.json
python lut.py --look film-print --recipe match.json --input slog3 --out film.cube --preview shot.mov@3
```

`python lut.py --list` shows every look, camera input and setting.

## Limits

- Resolve's API can't add nodes or move wheels, curves and windows. For those, Claude writes the steps and you build them.
- The bridge to Resolve needs the Studio version. It has been tested against a stand-in for Resolve's API, not yet in a live session. Reports are welcome.
- Previews use their own neutral conversion to Rec.709. Resolve's tone mapping is a little different, so set final contrast in Resolve.
- The film looks are inspired by film. They aren't measured from real stocks.
- DJI D-Log M isn't supported, because DJI hasn't published the curve.
- It won't replace a calibrated monitor or your eye.

## Contributing

Useful things to send: a camera curve with a link to the maker's white paper, a look with a preview on three different shots, or a correction to a guide with your Resolve version. Run the tests first:

```
python -m unittest discover tests
```

## Credits

MIT licence. The pictures above are public-domain or CC0 test images from scikit-image (Chelsea the cat, a coffee cup, a SpaceX rocket), encoded to S-Log3 for the demo. DaVinci Resolve is a trademark of Blackmagic Design. This project isn't affiliated with Blackmagic Design or Anthropic.
