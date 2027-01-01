# retroarch-motion-shaders

Slang shaders and presets for RetroArch on Android handhelds that use the new **gyroscope / accelerometer shader uniforms**
(`Gyroscope`, `Accelerometer`, `AccelerometerRest`). Built and tested on an AYN Thor (Snapdragon 8 Gen 2), RetroArch 1.22.2 nightly of
2026-12-25, Vulkan video driver; also used on an Anbernic RG406H (Unisoc T820, Mali-G57, 960 x 720).

The shaders are CC0. The presets only *reference* shaders from [libretro/slang-shaders](https://github.com/libretro/slang-shaders)
(crt-guest-advanced by guest.r and the Game Boy dot-matrix shader by Matt Akins); no code from them is copied here.

## What is in it

| File | What it does |
|---|---|
| `shaders/crt-glass-motion.slang` | Last pass: the soft reflection of a room light on the glass, which slides with tilt and turn. It adds light in linear light, as a share of the screen's white, so it shows over black and almost vanishes over a bright picture. Never moves or filters the picture. Kept inside the curved screen outline, using the same `warpX/warpY/c_shape/csize/bsize1/sborder` parameters as crt-guest-advanced (RetroArch shares them between passes); that match holds while guest's own integer-scaling (`IOS`), overscan and raster-bloom options stay at 0. Off with `ZGM_ENABLE`. |
| `shaders/tv-color.slang` | Colour of a television of the 80s and 90s: how its chips decoded colour and the light of its phosphors. Takes the place of an empty pass in the CRT chains. See *The colour of a television*. |
| `shaders/motion-state.slang` | A 2 x 1 texel float pass that holds the motion state: tilt since the rest pose from the accelerometer, low-passed (`ZGM_SMOOTH`), with small tremors ignored (`ZGM_DEADZONE`), shaking not mistaken for gravity, and a new holding pose accepted as neutral after a while (`ZGM_RECENTER`); and yaw, which gravity cannot show, integrated from the gyroscope and leaking back to zero. |
| `shaders/reflective-tft.slang` | The Game Boy Color and first Game Boy Advance screens: a reflective colour TFT in one pass (colours, black level, subpixel stripes, row gaps, shadow of the frame, and how the picture changes with the angle). See *The handheld screens*. |
| `shaders/lcd-response.slang` | First pass for handheld LCDs: each frame a pixel only covers part of the way to its new value, and odd and even lines take turns lagging. |
| `shaders/pocket-palette.png` | Background and ink of the Game Boy Pocket, for the dot-matrix shader. |
| `shaders/pt-passthrough.slang` | Passes the picture through, named `Pixel_Transparency`: the texture the library's `sunlight_shimmer.slang` composes its light over. Lets the shimmer be appended to chains that have no real Pixel Transparency pass. |
| `shaders/sensor-probe.slang` | Diagnostic: draws the three sensor vectors as bars. |
| `presets/sensor-probe.slangp` | Preset for the probe. |
| `tools/make_preset.py` | Takes any libretro preset, resolves its paths, applies parameter overrides and appends the two motion passes. RetroArch cannot append passes to a `#reference` preset, so the result lists every pass. |
| `tools/patch_handheld.py` | Writes a motion-aware copy of the library's Game Boy shader (v1.5), which casts the drop shadow of the dots. The library takes the accelerometer's normalised gravity direction as it is, which barely changes when a console is held upright and pitched. The copy models a lamp fixed in the room (overhead, plus one ahead of the viewer, up and to the left): the console turns as gravity says (shortest turn from the rest pose, exaggerated by 90 / `ZGM_TILT_FULL`), and the shadow lies opposite to the light by depth x tan(refracted angle) through glass (n = 1.5). Adds `ZGM_TILT_FULL`, `ZGM_SHADOW_ABOVE`, `ZGM_SHADOW_LAMP_X/Y` and `ZGM_TEST_X/Y` (pretend a tilt). It stops if the library's code no longer matches. RetroArch refuses a preset whose pragma descriptions are longer than about 64 characters, or whose passes declare one parameter with different texts. Nothing of the library's code is stored here. |
| `tools/build_android.py` | Builds the presets I use into `presets/android/` (one folder per core, named as RetroArch's `config/` expects), and into `presets/android-light/` the N64 and PS1 ones for weaker GPUs. |

## Using it on Android

1. Copy `shaders/` to `/storage/emulated/0/RetroArch/shaders/zeedif/shaders/`.
2. In RetroArch: **Settings > Input > Auxiliary Sensor Input** on, and **Sensor Orientation** set to the screen's rotation, not Auto.
   On a landscape handheld whose sensors sit in portrait (Thor) that is **90°**. Auto decides once, only after the device has been tilted
   30° from flat, so a shader or core can see portrait axes: the glow then moves sideways when you pitch the device. On the RG406H it is **0°**.
3. Build presets with `python tools/build_android.py <clone of libretro/slang-shaders>` and copy `presets/android/<Core>/` to
   `/storage/emulated/0/RetroArch/config/<Core>/`. `<Core>.slangp` applies to the whole core, `<folder>.slangp` to games in that content folder.
   On a weaker GPU, copy `presets/android-light/` over it.
4. For Game Boy, run `python tools/patch_handheld.py <clone> <out>` and copy the contents of `<out>` to
   `/storage/emulated/0/RetroArch/shaders/zeedif/handheld-motion/`.
5. For Game Boy Color and GBA, turn off the core's colour correction and its interframe blending (Gambatte: *GBC Color Correction* and *Interframe Blending*;
   mGBA: *Color Correction* and *Interframe Blending*): the shaders do both, from the raw picture.
6. For NES and FDS, set Nestopia's *Palette* to **Consumer**. The other consoles need no change in the core.

Sensor values RetroArch hands to shaders: accelerometer in **g** (face-up and still: `Z = 1`), gyroscope in rad/s, both after the Sensor
Orientation remap of X/Y. `AccelerometerRest` is the average over ~30 frames after the sensors come on, so launch the game while holding the
device the way you will play.

## How the glow moves

On a convex tube the reflection sits where the glass normal bisects the light and the eye. The normal turns with the device, so the reflection
slides **against** the turn: tilt the top edge away from you and it slides down the glass, tilt it toward you and it slides up; turn the
device to its right and it slides left. Tilt is `cross(a, rest)` of the unit gravity vectors (works from any holding pose); yaw is the gyroscope
rate about the gravity axis, leaky-integrated (`ZGM_YAW_RETURN` seconds to settle). `ZGM_FLIP_X/Y` invert an axis.
`ZGM_DEBUG_X/Y` force a turn without moving the device; `ZGM_SHOW_STATE` draws the yaw bar.

The slide is deliberately slower than the real thing. For a 20" tube seen from 2 m the reflection would cross about two screen widths per radian; here
it is 0.3 (`ZGM_RANGE`), eases into a limit of 0.14 of the screen (`ZGM_LIMIT`) and is smoothed over 0.35 s, because a television stands still and a handheld does not.

There is no reaction to room light: RetroArch gives shaders no illuminance uniform, and the Thor lists no light sensor.

## Checked, and not

On the Thor, through RetroArch's normal per-core preset lookup: every preset in `presets/android/` except `Mupen64Plus-Next` and `mGBA/gbc` loads and renders; the yaw
integrator fills up under a simulated turn and, lying flat, leaves the glow where it was; a forced tilt slides the glow; the Game Boy shadow moves to either side for a pretended
tilt, and the frame shadow and mid-tones of the Game Boy Color follow one.
The television colour was checked with a colour card on the RG406H (within 5 levels of the calculation) and with games: NES, SNES, N64 and PS1 there, N64 and the FDS boot screen on the Thor. N64 and PS1 keep full speed.

**Not checked by moving the device**: how the smoothing feels in the hand, and the direction convention, which comes from the geometry (use
`ZGM_FLIP_X/Y` if your device disagrees). Requires a RetroArch build that has the motion uniforms (merged 2026-03).

## Presets built for the Thor

**The light** rests 23% from the left and 20% from the top (`ZGM_LIGHT_X/Y`), at 0.2% of white (`ZGM_STRENGTH`), about what a dim wall reflects off the ~4% of a glass surface. In the Game Boy and Game Boy Color chains it is off (`ZGM_ENABLE`).

- **NES/FDS, SNES**: crt-guest-advanced with its composite NTSC chain, tube curvature `warpX/warpY` (0 = flat), plus the two motion passes. CGWG mask: the Lottes triad
  mask drowns the scanlines at ~320 ppi. `BP` stays at 0 (a negative value clips the shadows) and `gamma_c` 1.10, `brightboost1` 1.20 and `scans` 0.30 give back light the mask and
  scanlines take: on the Thor, one frame of Mario Kart 64 gained 21% red, 27% green and 16% blue in linear light over `BP` -18 without them, with the scanlines kept.
  Masks 5-14 also need `mcut` (their strength on dark pixels, 1.10 by default) lowered along with `maskstr`, or they look far darker than the CGWG one.
  To try on an AMOLED panel, whose subpixels may not line up with a coloured mask: the grey mask, `shadowMask` 8 with `maskstr` and `mcut` 0.45. For softer lines, as on many home
  sets: `scanline1` 4, `scanline2` 7, `beam_min` 1.15, `beam_max` 0.90.
- **N64, PS1**: crt-guest-advanced (non-NTSC) with the same look. For N64 use the **ParaLLEl N64** core with its ParaLLEl RDP and RSP: low-level, on Vulkan. GLideN64 runs on GL, where
  slang shaders do not apply. With integer scaling on, N64 games that switch between 240 and 480 lines change size on screen; a fixed custom viewport (1280 x 960 on the Thor) for the core cures it.
  On the RG406H the full chain runs N64 at 45 fps and PS1 at 29 (PAL, 50 is full speed); `crt-guest-advanced-fast` with the same settings holds both. PS1 there needs the core at
  1x internal resolution: a tube has no more lines than the console drew, and at 3x the scanlines turn into moire.

## The colour of a television

Every CRT preset goes through `tv-color.slang`. Consumer sets did not decode colour by the book: their chips pulled the red and green axes to suit their phosphors and their bluish white, so reds, oranges and browns came out
stronger and sky blues leaned to cyan. The pass is the mean of twelve sets, from the data gathered in [gamutthingy](https://github.com/ChthonVII/gamutthingy): three that PlainOldPants
[measured with a colorimeter](https://forums.libretro.com/t/correct-color-some-evidence-related-to-the-nes/48914) (RCA 1989, Toshiba 1985, Panasonic 2000) and nine built from the datasheets of their decoder chips (Sony, Toshiba,
Mitsubishi, JVC) and the phosphors that most likely went with them.

- **How close it gets**: over a grid of 216 colours, the SMPTE-C profile used before is 3.8 (CIEDE2000, mean) away from those sets. The mean of the sets of every other brand is 2.4 away from the one left out, and closer than SMPTE-C for all twelve.
  They differ that much among themselves, so a single one could not be matched without choosing it.
- **SNES, N64, PS1**: decoder and phosphors, straight from the core's RGB.
- **NES, FDS**: a palette is already decoded. Nestopia's *Consumer* uses nearly these axes, so the decoder is off (`ZGM_TV_DECODER` 0). Built from the PPU's [measured voltages](https://www.nesdev.org/wiki/NTSC_video) and shown on the twelve sets, the
  colours are 2.9 away from *Consumer*, 3.7 from *CXA2025AS* and 7.8 from *NTSC hardware FBX* as it was shown before. How sets scaled the NES's colour is [not settled](https://forums.nesdev.org/viewtopic.php?t=26093); *Consumer* stays first or second under the three answers in use.
- **White**: shown as the screen's own white, as an eye used to the set would see it. The author of the measurements infers 6500, 8200 and 9300 K for the three sets; `ZGM_TV_WHITE` 1 gives the bluish white of 9300 K.
- These are NTSC sets. PAL ones decoded without this correction: `ZGM_TV_DECODER` 0 is nearer for them.

## The handheld screens

What the originals do, and what the presets take from it:

- **Game Boy** (`Gambatte/gb.slangp`): the Pocket, the best of the monochrome reflective screens: clearer and faster than the first model's. Its four shades and switched-off colour were
  [measured by the author of BGB](https://bgb.bircd.org/reality/index.html) under a colour-accurate light. Averaged over dots, gaps and shadow, the preset lands within 13 levels of 255 of every one. The reflector
  sits behind the glass, so the dots cast a shadow on it, and the gaps stay as light as the background.
- **Game Boy Color** (`Gambatte/gbc.slangp`): a curve far lighter than gamma 2.2 that gets lighter still towards white (exponent 1.60 - 0.96 x level), black returns 2% of the light and white is greenish.
  Fitted to BGB's photographed table: mean colour error (CIE76) 3.6, against 14.6 for the usual `gbc-color` matrix. The table stops at green 24 of 31; above that the fit extrapolates. The same bend shows in
  [Pokefan531's reflectance spectra](https://github.com/Brankale/Nintendo-DS-Lite-colorspace) of another unit, lit from the side and from above.
- **Game Boy Advance** (`mGBA/gba.slangp`): the unlit AGB-001. Exponent 1.55 + 1.50 x level: dark greys sit higher than a pure gamma puts them. Two methods, both Pokefan531's, lead there. One is matches made by eye on
  a real screen: black and white stripes look like grey 24 of 31, black and grey 15 like grey 10, grey 15 and white like grey 26 (best fit 1.65 + 1.45). The other is those spectra, mixing side and overhead light until the first match
  holds (1.41 + 1.60); the other two then come out within about 10%. A pure gamma of 2.65 meets the first and misses the second by a third. The primaries come from the spectra and are nearly the GBC's. Units differ: [Pokefan531's visual measurements](https://forums.libretro.com/t/real-gba-and-ds-phat-colors/1540)
  run from 2.2 to about 4 with the panel and the light. `ZGM_TFT_GAMMA` darkens or lightens it. The absolute tint of white is an inference: both consoles read within 5% of each other, so it follows BGB's GBC. [Later spectra](https://github.com/Brankale/Handheld-Color-Space-Project) of both consoles read bluer than that under daylight, so it is not settled.
- **No drop shadow under colour pixels**. Sharp's [HR-TFT paper](https://global.sharp/corporate/info/rd/tj1/pdf/7.pdf) puts the reflector inside the cell to avoid parallax, and [close-up photographs](https://www.xtof.info/Analogue-Pocket-review.html)
  of both consoles show none, while the DMG beside them has it. That these consoles use that very panel is an inference. What does cast a shadow is the frame around the screen (`ZGM_TFT_FRAME`), and it follows the tilt.
- **Stripes and rows**: RGB stripes on the GBC, BGR on the GBA (its panel is mounted upside down). In the GBC photographs the stripes swing about 20% around the mean and the rows 7%; blurred by the lens, so the presets go deeper.
  They are waves with mean 1: no light lost, no moire at any scale, unlike a black grid.
- **Tilt**: light from above makes the GBC lighter and the GBA darker; from below, the other way round. Raising the face of the console towards the ceiling therefore darkens the GBC and lightens the GBA. In the spectra the
  exponent changes 2 to 2.7 times between light from below and from above, at middle greys. `ZGM_TFT_ANGLE` 1.10 per radian is that change, counting both the light and the eye, for lamps assumed 45 degrees off the glass.
- **Trails**: `ZGM_LCD_TRAIL` 0.35 leaves an eighth of the old picture after two frames. No published measurement of these three screens turned up; Sharp quotes 50 ms on and off for a panel of that family, which would be a longer trail (about 0.5).

The GBA DS core hands over the picture doubled (480 x 320); `reflective-tft` keeps one cell per GBA pixel.
