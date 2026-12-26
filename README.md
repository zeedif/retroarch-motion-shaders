# retroarch-motion-shaders

Slang shaders and presets for RetroArch on Android handhelds that use the new **gyroscope / accelerometer shader uniforms**
(`Gyroscope`, `Accelerometer`, `AccelerometerRest`). Built and tested on an AYN Thor (Snapdragon 8 Gen 2), RetroArch 1.22.2 nightly of
2026-12-25, Vulkan video driver.

The shaders are CC0. The presets only *reference* shaders from [libretro/slang-shaders](https://github.com/libretro/slang-shaders)
(crt-guest-advanced by guest.r, the Game Boy dot-matrix shader and Pixel Transparency by Matt Akins, authentic_gbc by fishku, gba-color by
Pokefan531, lcd-grid-v2 by cgwg, response-time by hunterk and others); nothing from them is copied here.

## What is in it

| File | What it does |
|---|---|
| `shaders/crt-glass-motion.slang` | Last pass: the soft reflection of a room light on the glass, which slides with tilt and turn. It adds light in linear light, as a share of the screen's white, so it shows over black and almost vanishes over a bright picture. Never moves or filters the picture. Kept inside the curved screen outline, using the same `warpX/warpY/c_shape/csize/bsize1/sborder` parameters as crt-guest-advanced (RetroArch shares them between passes); that match holds while guest's own integer-scaling (`IOS`), overscan and raster-bloom options stay at 0. Off with `ZGM_ENABLE`. |
| `shaders/motion-state.slang` | A 2 x 1 texel float pass that holds the motion state: tilt since the rest pose from the accelerometer, low-passed (`ZGM_SMOOTH`), with small tremors ignored (`ZGM_DEADZONE`), shaking not mistaken for gravity, and a new holding pose accepted as neutral after a while (`ZGM_RECENTER`); and yaw, which gravity cannot show, integrated from the gyroscope and leaking back to zero. |
| `shaders/pt-passthrough.slang` | Passes the picture through, named `Pixel_Transparency`: the texture `sunlight_shimmer.slang` composes its light over. Lets the shimmer be appended to chains that have no real Pixel Transparency pass (CRT, Game Boy, GBA). |
| `shaders/sensor-probe.slang` | Diagnostic: draws the three sensor vectors as bars. |
| `presets/sensor-probe.slangp` | Preset for the probe. |
| `tools/make_preset.py` | Takes any libretro preset, resolves its paths, applies parameter overrides and appends the two motion passes. RetroArch cannot append passes to a `#reference` preset, so the result lists every pass. |
| `tools/patch_handheld.py` | Writes motion-aware copies of the library's Game Boy shader (v1.5) and Pixel Transparency / Sunlight Shimmer (v3.0), the shaders that cast the LCD drop shadow, and of `lcd-grid-v2`. The first two take the accelerometer's normalised gravity direction as it is, which barely changes when a console is held upright and pitched. The shadow copies model a lamp fixed in the room (overhead, plus one ahead of the viewer, up and to the left): the console turns as gravity says (shortest turn from the rest pose, exaggerated by 90 / `ZGM_TILT_FULL`), and the shadow lies opposite to the light by depth x tan(refracted angle) through glass (n = 1.5). The shimmer copy moves its light by the change of tilt since the rest pose. Adds `ZGM_TILT_FULL`, `ZGM_SHADOW_ABOVE`, `ZGM_SHADOW_LAMP_X/Y` and `ZGM_TEST_X/Y` (pretend a tilt). It stops if the library's code no longer matches. RetroArch refuses a preset whose pragma descriptions are longer than about 64 characters, or whose passes declare one parameter with different texts. Nothing of the library's code is stored here. |
| `tools/build_android.py` | Builds the presets I use on the Thor into `presets/android/` (one folder per core, named as RetroArch's `config/` expects). |

## Using it on Android

1. Copy `shaders/` to `/storage/emulated/0/RetroArch/shaders/zeedif/shaders/`.
2. In RetroArch: **Settings > Input > Auxiliary Sensor Input** on, and **Sensor Orientation** set to the screen's rotation, not Auto.
   On a landscape handheld whose sensors sit in portrait (Thor) that is **90°**. Auto decides once, only after the device has been tilted
   30° from flat, so a shader or core can see portrait axes: the glow then moves sideways when you pitch the device.
3. Build presets with `python tools/build_android.py <clone of libretro/slang-shaders>` and copy `presets/android/<Core>/` to
   `/storage/emulated/0/RetroArch/config/<Core>/`. `<Core>.slangp` applies to the whole core, `<folder>.slangp` to games in that content folder.
4. For Game Boy, Game Boy Color and GBA, run `python tools/patch_handheld.py <clone> <out>` and copy the contents of `<out>` to
   `/storage/emulated/0/RetroArch/shaders/zeedif/handheld-motion/`.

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
integrator fills up under a simulated turn and, lying flat, leaves the glow where it was; a forced tilt slides the glow; the Game Boy and Game Boy Color
shadows move to either side for a pretended tilt.
**Not checked by moving the device**: how the smoothing feels in the hand, and the direction convention, which comes from the geometry (use
`ZGM_FLIP_X/Y` if your device disagrees). Requires a RetroArch build that has the motion uniforms (merged 2026-03).

## Presets built for the Thor

**The light** rests 23% from the left and 20% from the top (`ZGM_LIGHT_X/Y`), at 0.2% of white (`ZGM_STRENGTH`), about what a dim wall reflects off the ~4% of a glass surface. The Game Boy Color chain has the library's own shimmer instead (`PT_LIGHT_X/Y`, `LIGHT_REST` in `tools/build_android.py`).

- **NES/FDS, SNES**: crt-guest-advanced with its composite NTSC chain, tube curvature `warpX/warpY` (0 = flat), plus the two motion passes. CGWG mask: the Lottes triad
  mask drowns the scanlines at ~320 ppi. `BP` stays at 0 (a negative value clips the shadows) and `gamma_c` 1.10, `brightboost1` 1.20 and `scans` 0.30 give back light the mask and
  scanlines take: on the Thor, one frame of Mario Kart 64 gained 21% red, 27% green and 16% blue in linear light over `BP` -18 without them, with the scanlines kept.
  Masks 5-14 also need `mcut` (their strength on dark pixels, 1.10 by default) lowered along with `maskstr`, or they look far darker than the CGWG one.
  To try on an AMOLED panel, whose subpixels may not line up with a coloured mask: the grey mask, `shadowMask` 8 with `maskstr` and `mcut` 0.45. For softer lines, as on many home
  sets: `scanline1` 4, `scanline2` 7, `beam_min` 1.15, `beam_max` 0.90.
- **N64, PS1**: crt-guest-advanced (non-NTSC) with the same look. For N64 use the **ParaLLEl N64** core with its ParaLLEl RDP and RSP: low-level, on Vulkan. GLideN64 runs on GL, where
  slang shaders do not apply. With integer scaling on, N64 games that switch between 240 and 480 lines change size on screen; a fixed custom viewport (1280 x 960 on the Thor) for the core cures it.
- **Game Boy**: `handheld/gameboy.slangp` with the Pocket palette and the patched shadow (`ZGM_TILT_FULL` 20). The glass reflection is in the chain, off (`ZGM_ENABLE`).
- **Game Boy Color**: the library's `sunlight_shimmer-authentic_gbc_fast` chain with the patched shadow. The shimmer is off until switched on in the shader menu (`PT_SUNLIGHT_ENABLE`); on, it shows only the glare.
- **GBA**: response time, BGR subpixel LCD, Pokefan531's colour LUT, the glass reflection. LCD gamma 2.6 alone gives the unlit AGB-001 look: it was
  [chosen](https://forums.libretro.com/t/1540/237) to match `darken_screen` 0.5 without an LCD pass, so earlier versions that used both were darkened twice. One look for every game; games with their own colour setting should have it on the plain GBA option.
  The GBA DS core hands over the picture doubled (480 x 320), so `tools/patch_handheld.py` also writes a copy of `lcd-grid-v2` that keeps one grid cell per GBA pixel. That core has no gyroscope,
  tilt or rumble support: WarioWare: Twisted! and Yoshi's Universal Gravitation need mGBA.
