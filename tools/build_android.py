#!/usr/bin/env python3
"""Generate the presets used on the AYN Thor and the Anbernic RG406H (RetroArch aarch64, Vulkan driver) into presets/android/.

usage: build_android.py <local clone of libretro/slang-shaders> [out dir]

Layout it writes mirrors RetroArch's config dir, so the files can be pushed as they are:
  <out>/Nestopia/Nestopia.slangp           core level (NES + FDS look the same)
  <out>/Snes9x/Snes9x.slangp               core level (every SNES-family folder)
  <out>/ParaLLEl N64/ParaLLEl N64.slangp   the N64 core to use: accurate (low-level RDP and RSP) and on Vulkan
  <out>/Mupen64Plus-Next/Mupen64Plus-Next.slangp   the same; only shows with its Angrylion or ParaLLEl RDP, as GLideN64 runs on GL
  <out>/SwanStation/SwanStation.slangp
  <out>/Gambatte/gb.slangp, gbc.slangp     content-directory level (one core, two folders)
  <out>/mGBA/gba.slangp, gbc.slangp        gbc is only for Kirby Tilt 'n' Tumble (MBC7), which Gambatte cannot load
  <out>/../android-light/                  N64 and PS1 for weaker GPUs (Anbernic RG406H, Mali-G57); everything else runs there as it is
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_preset import build

SLANG = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'presets', 'android')
DEV = '/data/user/0/com.retroarch.aarch64/shaders/shaders_slang'
MOT = '/storage/emulated/0/RetroArch/shaders/zeedif'

# The user's own NES preset (crt-guest-advanced, composite) is the starting point for every CRT console. Only the mask changed:
# on a ~320 ppi screen the Lottes triad mask (shadowMask 1) drowns the scanlines in a dot pattern, the CGWG mask (0) keeps the beam structure.
# No BP: the user's -18 crushed the shadows (Raise Black Level, negative = clip). The light the mask and scanlines take is given back by
# gamma_c (hue kept, white cannot clip), a little more boost on bright pixels and a wider beam for the weaker colour channels.
# Colour comes from tv-color.slang, which takes the place of the chain's second (empty) pass, so the chain's own profile is off (CP = -1).
CRT_COMMON = ['CP=-1.000000', 'gamma_c=1.100000', 'brightboost1=1.200000', 'scans=0.300000', 'GAMMA_INPUT=2.450000', 'gamma_out=2.400000', 'scangamma=2.400000',
              'shadowMask=0.000000', 'maskstr=0.400000',
              # tube curvature, the numbers crt-lottes uses; set warpX/warpY to 0 for a flat screen, up to 0.25 for a rounder one
              'warpX=0.031000', 'warpY=0.041000', 'csize=0.020000']


def write(rel, text):
    path = os.path.normpath(os.path.join(OUT, rel))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    print('wrote', rel)


def crt(base, sets):
    text, n = re.subn(r'^shader1 = ".*/stock\.slang"$', 'shader1 = "%s/shaders/tv-color.slang"' % MOT, build(base, SLANG, DEV, MOT, sets=sets, motion=True), flags=re.M)
    if n != 1:
        raise SystemExit('%s: pass 1 is no longer an empty one' % base)
    return text


# --- CRT consoles: composite for NES/SNES, a sharper non-NTSC chain for N64/PS1 ---
# NES: set the core's palette to Consumer. It is already decoded as a television would, so only the phosphors are left to do here.
write('Nestopia/Nestopia.slangp', crt('crt/crt-guest-advanced-ntsc.slangp', CRT_COMMON + ['ntsc_phase=3.000000', 'ZGM_TV_DECODER=0.000000']))
write('Snes9x/Snes9x.slangp', crt('crt/crt-guest-advanced-ntsc.slangp', CRT_COMMON + ['ntsc_phase=1.000000']))
N64 = crt('crt/crt-guest-advanced.slangp', CRT_COMMON)
write('ParaLLEl N64/ParaLLEl N64.slangp', N64)
write('Mupen64Plus-Next/Mupen64Plus-Next.slangp', N64)
write('SwanStation/SwanStation.slangp', N64)
# The same look from guest's fast chain: on a Mali-G57 at 960 x 720 the full one holds neither N64 nor PS1 at full speed.
LIGHT = crt('crt/crt-guest-advanced-fast.slangp', CRT_COMMON)
write('../android-light/ParaLLEl N64/ParaLLEl N64.slangp', LIGHT)
write('../android-light/SwanStation/SwanStation.slangp', LIGHT)

# --- Game Boy: the Pocket (MGB) ---
# The dot-matrix shader comes from tools/patch_handheld.py (rest-relative tilt); its output dir is MOT/handheld-motion.
# Colours: the background of the palette picture is the switched-off screen BGB measured on a real Pocket (#C2CFA8), and the other values were tuned
# on a test ROM until the average of each shade, gaps and shadow included, met its measured one: ADBF92, 96A67C, 727E64, 5A635C.
# Shadow look and reach are the library's (its largest offset is 2.0 + 2.0 = 4 units); how the offset follows the console is the physical lamp model of
# tools/patch_handheld.py: the resting offset comes from the lamp and the orientation of gravity (so no fixed X/Y offset), and it can swing both ways
# (4 units at most either way). ZGM_TILT_FULL: a tilt of that many degrees counts as a quarter turn of the light.
# The glass reflection is in the chain but off until it is switched on in the shader menu (ZGM_ENABLE).
GB = build('handheld/gameboy.slangp', SLANG, DEV, MOT, motion=True,
           sets=['color_toggle=0.000000', 'palette=0.000000', 'COLOR_PALETTE=%s/shaders/pocket-palette.png' % MOT,
                 'contrast=0.68', 'baseline_alpha=0.10', 'grey_balance=3.9', 'response_time=0.333000', 'integer_mode=1.000000',
                 'shadow_offset_x=0.0', 'shadow_offset_y=0.0', 'shadow_max_offset=4.0', 'ZGM_TILT_FULL=20.0', 'ZGM_ENABLE=0'])
GB = GB.replace(DEV + '/handheld/shaders/gameboy/shader-files/', MOT + '/handheld-motion/gameboy/')
write('Gambatte/gb.slangp', GB)


# --- Game Boy Color and GBA: a reflective TFT, all in this repository's shaders. The core's colour correction and frame blending must be off. ---
def tft(panel, **params):
    passes = [
        ('lcd-response', 'LCDResponse', [('float_framebuffer', 'true'), ('scale_type', 'source'), ('scale', '1.0')]),
        ('motion-state', 'MOTION', [('float_framebuffer', 'true'), ('scale_type', 'absolute'), ('scale_x', '2'), ('scale_y', '1')]),
        ('reflective-tft', 'ZGMPicture', [('scale_type', 'viewport'), ('scale', '1.0')]),
        ('crt-glass-motion', None, [('scale_type', 'viewport'), ('scale', '1.0')])]
    lines = [('shaders', len(passes))]
    for n, (name, alias, keys) in enumerate(passes):
        lines.append(('shader%d' % n, '%s/shaders/%s.slang' % (MOT, name)))
        if alias:
            lines.append(('alias%d' % n, alias))
        lines += [('filter_linear%d' % n, 'false')] + [('%s%d' % (k, n), v) for k, v in keys]
    lines += [('ZGM_TFT_PANEL', panel)] + list(params.items())
    return ''.join('%s = "%s"\n' % kv for kv in lines)


GBC = tft(0, ZGM_ENABLE=0)
write('Gambatte/gbc.slangp', GBC)
write('mGBA/gbc.slangp', GBC)
# The GBA photographs with deeper stripes and wider gaps between rows than the GBC; the light goes down so that their crests do not clip.
GBA = tft(1, ZGM_TFT_STRIPES='0.70', ZGM_TFT_ROWS='0.30', ZGM_TFT_LIGHT='0.70')
write('GBA DS/gba.slangp', GBA)   # mGBA with a second screen; RetroArch runs the preset on both
write('mGBA/gba.slangp', GBA)   # for every game: the sources found no systematic palette change in later games
