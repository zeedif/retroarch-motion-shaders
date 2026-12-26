#!/usr/bin/env python3
"""Generate the presets used on the AYN Thor (RetroArch aarch64, Vulkan driver) into presets/android/.

usage: build_android.py <local clone of libretro/slang-shaders> [out dir]

Layout it writes mirrors RetroArch's config dir, so the files can be pushed as they are:
  <out>/Nestopia/Nestopia.slangp           core level (NES + FDS look the same)
  <out>/Snes9x/Snes9x.slangp               core level (every SNES-family folder)
  <out>/ParaLLEl N64/ParaLLEl N64.slangp   the N64 core to use: accurate (low-level RDP and RSP) and on Vulkan
  <out>/Mupen64Plus-Next/Mupen64Plus-Next.slangp   the same; only shows with its Angrylion or ParaLLEl RDP, as GLideN64 runs on GL
  <out>/SwanStation/SwanStation.slangp
  <out>/Gambatte/gb.slangp, gbc.slangp     content-directory level (one core, two folders)
  <out>/mGBA/gba.slangp, gbc.slangp        gbc is only for Kirby Tilt 'n' Tumble (MBC7), which Gambatte cannot load
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from make_preset import build, motion_passes

SLANG = sys.argv[1]
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'presets', 'android')
DEV = '/data/user/0/com.retroarch.aarch64/shaders/shaders_slang'
MOT = '/storage/emulated/0/RetroArch/shaders/zeedif'

# The user's own NES preset (crt-guest-advanced, composite) is the starting point for every CRT console. Only the mask changed:
# on a ~320 ppi screen the Lottes triad mask (shadowMask 1) drowns the scanlines in a dot pattern, the CGWG mask (0) keeps the beam structure.
# No BP: the user's -18 crushed the shadows (Raise Black Level, negative = clip). The light the mask and scanlines take is given back by
# gamma_c (hue kept, white cannot clip), a little more boost on bright pixels and a wider beam for the weaker colour channels.
CRT_COMMON = ['CP=2.000000', 'gamma_c=1.100000', 'brightboost1=1.200000', 'scans=0.300000', 'GAMMA_INPUT=2.450000', 'gamma_out=2.400000', 'scangamma=2.400000',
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
    return build(base, SLANG, DEV, MOT, sets=sets, motion=True)


# Where the light rests (x, y from the top left): the defaults of crt-glass-motion.slang, repeated for the library's own shimmer.
LIGHT_REST = 0.23, 0.20


# --- Game Boy family ---
# The shadow passes come from tools/patch_handheld.py (rest-relative tilt, more travel); their output dir is MOT/handheld-motion.
HM = MOT + '/handheld-motion'


def patched(text):
    text = text.replace(DEV + '/handheld/shaders/gameboy/shader-files/', HM + '/gameboy/')
    return text.replace(DEV + '/handheld/shaders/pixel_transparency/', HM + '/pixel_transparency/')


# --- CRT consoles: composite for NES/SNES, a sharper non-NTSC chain for N64/PS1 ---
write('Nestopia/Nestopia.slangp', crt('crt/crt-guest-advanced-ntsc.slangp', CRT_COMMON + ['ntsc_phase=3.000000']))
write('Snes9x/Snes9x.slangp', crt('crt/crt-guest-advanced-ntsc.slangp', CRT_COMMON + ['ntsc_phase=1.000000']))
N64 = crt('crt/crt-guest-advanced.slangp', CRT_COMMON)
write('ParaLLEl N64/ParaLLEl N64.slangp', N64)
write('Mupen64Plus-Next/Mupen64Plus-Next.slangp', N64)
write('SwanStation/SwanStation.slangp', crt('crt/crt-guest-advanced.slangp', CRT_COMMON))

# Shadow look and reach are the library's (its largest offset is 2.0 + 2.0 = 4 units); how the offset follows the console is the physical lamp model of
# tools/patch_handheld.py: the resting offset comes from the lamp and the orientation of gravity (so no fixed X/Y offset), and it can swing both ways
# (4 units at most either way). ZGM_TILT_FULL: a tilt of that many degrees counts as a quarter turn of the light.
SHADOW = 'shadow_offset_x=0.0', 'shadow_offset_y=0.0', 'shadow_max_offset=4.0'
SHADOW_PT = 'PT_SHADOW_MOTION_X=0.0', 'PT_SHADOW_MOTION_Y=0.0', 'PT_SHADOW_MAX_OFFSET=4.0'
# The glass reflection is in the chain but off until it is switched on in the shader menu (ZGM_ENABLE).
GB = patched(build('handheld/gameboy.slangp', SLANG, DEV, MOT, motion=True,
                   sets=['color_toggle=1.000000', 'palette=2.000000', 'response_time=0.333000', 'integer_mode=1.000000',
                         'ZGM_TILT_FULL=20.0', 'ZGM_ENABLE=0', *SHADOW]))
write('Gambatte/gb.slangp', GB)

# GBC: reflective LCD, so no white backlight look: subpixel LCD, then "transparent" light pixels with their drop shadow (it shifts with the
# tilt). The library's sunlight_shimmer-authentic_gbc_fast chain; the shimmer itself starts off, with only its glare once switched on.
GBC = patched(build('presets/pixel_transparency/sunlight_shimmer-authentic_gbc_fast.slangp', SLANG, DEV, None,
                    sets=['PT_SHADOW_ENABLE=1.000000', 'PT_SHADOW_MOTION=1.000000',
                          'PT_PALETTE=1.000000', 'PT_POLARIZER=0.000000', 'PT_HIGHLIGHTS=0.000000',   # warm backing, as in the author's frontlit preset
                          'PT_SUNLIGHT_ENABLE=0', 'PT_RAINBOW_ENABLE=0', 'PT_GLARE_ENABLE=1',
                          'PT_LIGHT_X=%.2f' % LIGHT_REST[0], 'PT_LIGHT_Y=%.2f' % LIGHT_REST[1], 'PT_GLARE_INTENSITY=0.05', 'PT_LIGHT_RANGE=0.10',
                          'ZGM_TILT_FULL=20.0', *SHADOW_PT]))
write('Gambatte/gbc.slangp', GBC)
write('mGBA/gbc.slangp', GBC)


# --- GBA: response time, BGR subpixel LCD (gamma 2.6 as nfp0 suggests for the AGB-001), Pokefan531's colour LUT after it, glass ---
def gba(darken, gamma):
    return '\n'.join([
        'shaders = "3"',
        'shader0 = "%s/motionblur/shaders/response-time.slang"' % DEV, 'filter_linear0 = "false"',
        'shader1 = "%s/lcd-cgwg/lcd-grid-v2.slang"' % HM, 'filter_linear1 = "false"', 'scale_type1 = "viewport"',
        'shader2 = "%s/handheld/shaders/color/gba-color.slang"' % DEV, 'filter_linear2 = "false"',
        'response_time = "0.333"',
        'RSUBPIX_R = "1"', 'RSUBPIX_G = "0"', 'RSUBPIX_B = "0"', 'GSUBPIX_R = "0"', 'GSUBPIX_G = "1"', 'GSUBPIX_B = "0"',
        'BSUBPIX_R = "0"', 'BSUBPIX_G = "0"', 'BSUBPIX_B = "1"',
        'gain = "1.0"', 'gamma = "%s"' % gamma, 'blacklevel = "0"', 'ambient = "0"', 'BGR = "1"',
        'profile = "1"', 'darken_screen = "%s"' % darken,
        ''])


# LCD gamma 2.6 alone gives the unlit AGB-001 look: nfp0 chose it to match darken_screen 0.5 without the LCD pass, so using both darkens twice.
GBA = motion_passes(gba('0.0', '2.6'), MOT)
write('GBA DS/gba.slangp', GBA)   # mGBA with a second screen; RetroArch runs the preset on both
write('mGBA/gba.slangp', GBA)   # for every game: the sources found no systematic palette change in later games
