# Blitzum Plus — Python preview 0.4

Original **Blitzum** by Mark Incitti (started in 2000, PC Blitz Basic; BlitzMax
2.0 ported in 2006). Inspired by Atari's Quantum. This edition ports the
original BlitzMax source to Python 3 / pygame-ce and keeps the original
vector font, sphere sprite sheet, sound effects and 800×600 playfield.

## Play on Windows

1. On GitHub, choose **Code → Download ZIP** (or use a ZIP supplied by the
   developer). Extract the entire ZIP into a normal folder.
2. Double-click `setup.bat`. It sets up a local Python environment and
   installs pygame-ce; if needed, it offers the official 64-bit Python
   installer. Run setup again after Python is installed.
3. Double-click `run.bat` to play.

Alternatively, with Python 3.12–3.15 already installed:
```text
py -3.13 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe main.py
```
Use the installed Python version in the first command. On Linux/macOS,
install requirements in a virtual environment and run `python main.py`.

## Controls

- Left mouse button or Enter: start.
- Circle an odd-numbered starting level, or use Left/Right and Enter.
  Moving to the left/right edge scrolls the available choices.
- Mouse/trackball: move the comet, leaving a fading trail. Cross your
  live trail to close a lasso around a particle. You do not need to
  press the mouse button to draw loops.
- The default trackball-style movement uses the original 35% sensitivity.
  Press **M** during play to switch to absolute mouse movement. Arrow
  keys also move the comet for keyboard testing.
- **F2** cycles CRT-style vector glow: 0, 0.25, 0.5, 0.75, 1.0.
  The selected intensity appears briefly on screen and is remembered
  between launches (default 1.0).
- **P** pauses, **F11** toggles fullscreen, **Esc** returns to title.
  At the title, Esc exits.
- Enter a high score by circling letters in the original initials grid,
  or type up to three characters and press Enter (Backspace deletes).

## Gameplay details

- Captured nuclei score 300, plus 20 for each captured attached electron.
  Capturing two or more major particles with one lasso doubles the major
  particle scores. Orbiting electrons are harmless; freed electrons
  escape or can be captured for 200 points.
- Nuclei sever the older part of a trail if they cross it. Red bonds are
  fatal; blue bonds are harmless and flashing bonds warn of a red phase.
- Nuclei and electrons must both clear before advancing (as in the
  supplied BlitzMax version). Photons, tanks, mines, splitters and pulsars
  retain the level thresholds, timings and scoring of that version.
- The comet grows when no nucleus is captured. A free life is awarded
  each 20,000 points. The original starting-level bonus is retained.
- Original title, score table, animated attract instructions, zoom,
  explosion, lasso collapse, game-over/initials animations use the
  original vector glyph and demo path coordinates. The attract splash
  holds, score prompt flashes, death has an initial/final hold, and
  game-over grows, holds, shrinks and leaves the score visible.
- Gameplay stays live for the original 61-tick level-completion countdown:
  you can move, capture remaining hazards for points, or lose a life.
  The level bonus is awarded only once.
- Scores are stored in the original three-lines-per-entry format in
  `scores/hiscores.dat`. Copy your own original score file there if you
  want to preserve it. Existing player scores and local settings are
  deliberately not tracked in Git. To restore an original score file,
  back up any existing `scores/hiscores.dat` and copy your old file there.
  Otherwise the built-in MAX table is used until you save new scores.

## Technical and testing notes

The gameplay runs at a fixed 30 ms simulation tick, independent of monitor
refresh rate. Segment and bond intersection math now handles vertical and
horizontal lines and rejects zero-area reversing trails. The free-life
threshold accounting and level fields in the score table are made explicit
to avoid skipping thresholds or mismatching entries.

Pygame audio plays the original uploaded WAV files. If its mixer is
unavailable on Windows, a fallback uses Windows' native audio API with
the same sounds and bond loop. The real Windows audio fallback needs
machine testing; graphics and game logic continue if audio is unavailable.

Run regression tests with `python -m unittest discover -v`. A headless
entry-point smoke test is available via `python main.py --smoke-test`
(with SDL dummy drivers for automated testing). For development, use
`python main.py --level 40` to test a specific level.

## Optional original settings and developer mode

Run from a command prompt on Windows, in the game folder:
```bat
run.bat --arcade
run.bat --lives 5
run.bat --debug --level 14
```
The first command uses the original alternate Quantum title; the second
starts with five comets (three by default; four is also supported).
Debug mode shows the playfield bounds and frame rate, permits F3 or a left
mouse click to skip to the next level while playing, and supports holding
the middle mouse button for a temporary pause (right click cancels the hold).
Normal P pause still works. Debug runs don't write scores or unlock levels.
These options can be combined, and the equivalent `python main.py` options
work on other platforms.

Animation timings are matched to the original phases and waits as closely
as practical; the old engine's display synchronization and random number
sequence differ. Verify mouse feel, audio and higher levels on Windows.

## Original material

The original `Blitzum.bb`, `Blitzum.bmx`, helper source files and history
are retained in `original/`. The old executable and personal high-score
files are not included. Original source attributes coding/graphics to Mark
Incitti and notes that sound samples came from recordings of Quantum in
MAME. Review the rights for those samples before publicly redistributing
the project. Keep the repository private until you have confirmed redistribution rights
for the original samples. No new license is asserted for those materials.
