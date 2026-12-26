#!/usr/bin/env python3
"""Make motion-aware copies of libretro's Game Boy dot-matrix shader (v1.5) and Pixel Transparency / Sunlight Shimmer (v3.0).

Why: they turn the accelerometer into a shadow offset or a light position with the gravity direction normalised and taken as it is. Held
upright in landscape that vector is almost constant (pitching the console only changes it as cos of the angle), so nothing visibly follows
the console. Here the shadow and the light follow the change of tilt since the rest pose RetroArch captured (AccelerometerRest), with a
full-scale angle you can set, and a test input for checking it. The shadow's look and travel are the library's own.

The library's shaders keep their own license (GPL-3); nothing of them is stored in this repository: this script rewrites copies on your machine.

usage: patch_handheld.py <local clone of libretro/slang-shaders> <out dir>
  writes <out>/gameboy/*               copy of handheld/shaders/gameboy/shader-files; gb-6-composite patched
         <out>/lcd-cgwg/*              copy of handheld/shaders/lcd-cgwg; lcd-grid-v2 draws its grid on the GBA's pixels when the core doubles the picture
         <out>/pixel_transparency/*    copy of handheld/shaders/pixel_transparency (grids included); the shadow cache, the light cache and
                                       the compositor patched. All three must agree on the shadow offset, so they share one function.

Every replacement must match exactly once: when the library changes, this stops instead of writing a half-patched shader.
A parameter that two passes of one chain declare must read the same in both, or RetroArch refuses the whole preset.
"""
import os, shutil, sys

PARAMS = '''
#pragma parameter ZGM_TILT_FULL "Motion: tilt that gives the full travel (degrees)" 30.0 5.0 90.0 1.0
#pragma parameter ZGM_TEST_X "Motion test: pretend the console is tilted right (-1..1)" 0.0 -1.0 1.0 0.05
#pragma parameter ZGM_TEST_Y "Motion test: pretend the console is tilted down (-1..1)" 0.0 -1.0 1.0 0.05
#pragma parameter ZGM_SHADOW_ABOVE "Shadow: overhead light, weight of gravity orientation" 0.4 0.0 2.0 0.05
#pragma parameter ZGM_SHADOW_LAMP_X "Shadow: lamp ahead, to the left (negative = right)" 1.8 -2.0 2.0 0.05
#pragma parameter ZGM_SHADOW_LAMP_Y "Shadow: lamp ahead, above middle (negative = below)" 1.3 -2.0 2.0 0.05
'''

UBO = '''    float ZGM_TILT_FULL;
    float ZGM_TEST_X;
    float ZGM_TEST_Y;
    float ZGM_SHADOW_ABOVE;
    float ZGM_SHADOW_LAMP_X;
    float ZGM_SHADOW_LAMP_Y;
'''

FN = '''
#ifdef _HAS_SENSOR_UNIFORMS
// Shadow of the pixels on the reflective layer behind them. A lamp fixed in the room lights the console: overhead (weight ZGM_SHADOW_ABOVE,
// so the orientation of gravity at the rest pose counts) and in front of the viewer, up and to the left. The console turns as gravity says
// (shortest turn from the rest pose, exaggerated by 90 / ZGM_TILT_FULL so a small tilt is enough); the shadow lies opposite to the light, by
// depth * tan(refracted angle) through glass (n = 1.5). Returns the library's tilt units (x right, y down, about -1..1).
vec2 zgmShadowTilt() {
    vec3 a = global.Accelerometer, r = global.AccelerometerRest;
    vec3 au = (length(a) > 0.3) ? normalize(a) : vec3(0.0, 0.0, 1.0);
    vec3 ru = (length(r) > 0.3) ? normalize(r) : au;
    vec3 L = normalize(global.ZGM_SHADOW_ABOVE * ru + normalize(vec3(-global.ZGM_SHADOW_LAMP_X, global.ZGM_SHADOW_LAMP_Y, 1.0)));
    vec3 k = cross(ru, au);
    float s = length(k);
    if (s > 1e-5) {
        vec3 kn = k / s;
        float ang = min(atan(s, dot(ru, au)) * (90.0 / global.ZGM_TILT_FULL), 2.6);
        L = L * cos(ang) + cross(kn, L) * sin(ang) + kn * dot(kn, L) * (1.0 - cos(ang));
    }
    vec2 tilt = vec2(-L.x, L.y) * 1.118 / sqrt(2.25 - dot(L.xy, L.xy));
    return clamp(tilt + vec2(global.ZGM_TEST_X, global.ZGM_TEST_Y), vec2(-1.0), vec2(1.0));
}

// Where the light of the shimmer has moved to: the change of tilt since the rest pose, 1 at ZGM_TILT_FULL. The library's units (y up).
vec2 zgmLightTilt() {
    vec3 a = global.Accelerometer, r = global.AccelerometerRest;
    vec3 au = (length(a) > 0.3) ? normalize(a) : vec3(0.0, 0.0, 1.0);
    vec3 ru = (length(r) > 0.3) ? normalize(r) : au;
    vec3 d = cross(au, ru);
    return clamp(vec2(d.y, d.x) / sin(radians(global.ZGM_TILT_FULL)) + vec2(global.ZGM_TEST_X, global.ZGM_TEST_Y), vec2(-1.0), vec2(1.0));
}
#endif
'''


def load(path):
    with open(path, encoding='utf-8', newline='') as f:
        return f.read().replace('\r\n', '\n')


def save(path, text):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)


def sub(text, old, new, label):
    assert text.count(old) == 1, '%s: expected exactly one match, found %d' % (label, text.count(old))
    return text.replace(old, new)


def patch_gb_composite(t):
    t = sub(t, '#include "gb-params.inc"\n', '#include "gb-params.inc"\n' + PARAMS, 'gb params')
    # the push block is at its limit: the new parameters go in the UBO
    t = sub(t, '    vec3 Accelerometer;\n', '    vec3 Accelerometer;\n    vec3 AccelerometerRest;\n', 'gb rest')
    t = sub(t, '    float shadow_blur_amount;\n} global;\n', '    float shadow_blur_amount;\n' + UBO + '} global;\n' + FN, 'gb ubo')
    return sub(t, 'gravity = getOrientedTilt(accel);', 'gravity = zgmShadowTilt();', 'gb call')


def patch_pt_params(t):
    return t.rstrip('\n') + '\n' + PARAMS


def patch_pt_shadow_cache(t):
    t = sub(t, '    float PT_SHADOW_BLUR;\n} global;\n', '    float PT_SHADOW_BLUR;\n' + UBO + '} global;\n' + FN, 'pt0 ubo')
    return sub(t, 'vec2 gravity = clamp(vec2(-global.Accelerometer.x, global.Accelerometer.y)\n'
                  '                / magnitude * param.PT_ACCEL_SENSITIVITY, vec2(-1.0), vec2(1.0));',
               'vec2 gravity = clamp(zgmShadowTilt() * param.PT_ACCEL_SENSITIVITY, vec2(-1.0), vec2(1.0));', 'pt0 call')


def patch_pt_compositor(t):
    t = sub(t, '    float PT_SHADOW_EDGE_ENABLE;\n', '    float PT_SHADOW_EDGE_ENABLE;\n' + UBO, 'pt ubo')
    t = sub(t, '#endif\n} global;\n', '#endif\n} global;\n' + FN, 'pt fn')
    t = sub(t, 'gravity = getOrientedTilt(accel);', 'gravity = zgmShadowTilt();', 'pt call')
    return sub(t, '        +vec2(gravity.x,-gravity.y)*param.PT_LIGHT_RANGE;\n', '        +vec2(0.0);\n'
               '#ifdef _HAS_SENSOR_UNIFORMS\n'
               '    if (has_sensors) {\n'
               '        vec2 lt = clamp(zgmLightTilt() * param.PT_ACCEL_SENSITIVITY, vec2(-1.0), vec2(1.0));\n'
               '        light_pos += vec2(lt.x, -lt.y) * param.PT_LIGHT_RANGE;\n'
               '    }\n'
               '#endif\n', 'pt light')


def patch_pt_light_cache(t):
    t = sub(t, '    float PT_LIGHT_HEIGHT;\n} global;\n', '    float PT_LIGHT_HEIGHT;\n' + UBO + '} global;\n' + FN, 'pt3 ubo')
    return sub(t, 'vec2 gravity = clamp(vec2(-accel.x, accel.y) / magnitude * param.PT_ACCEL_SENSITIVITY,\n'
                  '                                 vec2(-1.0), vec2(1.0));',
               'vec2 gravity = clamp(zgmLightTilt() * param.PT_ACCEL_SENSITIVITY, vec2(-1.0), vec2(1.0));', 'pt3 call')


def patch_lcd_grid(t):
    # A core may hand over the 240 x 160 picture already doubled (GBA DS: 480 x 320 per screen); the grid must follow the console's pixels.
    assert t.count('global.OriginalSize.zw') == 2, 'lcd grid: expected two uses of OriginalSize'
    t = t.replace('global.OriginalSize.zw', 'ZGM_PIXEL')
    return sub(t, '#define outgamma 2.2\n', '#define outgamma 2.2\n'
               '#define ZGM_PIXEL (global.OriginalSize.zw * max(1.0, floor(global.OriginalSize.x / 240.0 + 0.01)))\n', 'lcd grid')


JOBS = {
    'gameboy': (('handheld', 'shaders', 'gameboy', 'shader-files'), {'gb-6-composite.slang': patch_gb_composite}),
    'pixel_transparency': (('handheld', 'shaders', 'pixel_transparency'), {
        'pt-params.inc': patch_pt_params,
        'pt-0-shadow-cache.slang': patch_pt_shadow_cache,
        'pixel_transparency.inc': patch_pt_compositor,
        'pt-3-light-cache.slang': patch_pt_light_cache}),
    # its GBC grid includes ../authentic_gbc/shared.inc
    'lcd-cgwg': (('handheld', 'shaders', 'lcd-cgwg'), {'lcd-grid-v2.slang': patch_lcd_grid}),
    'authentic_gbc': (('handheld', 'shaders', 'authentic_gbc'), {}),
}


def main():
    root, out = sys.argv[1], sys.argv[2]
    for name, (src, patches) in JOBS.items():
        dst = os.path.join(out, name)
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(os.path.join(root, *src), dst)
        for d, _, files in os.walk(dst):
            for f in files:
                if f.endswith(('.slang', '.inc')):
                    save(os.path.join(d, f), load(os.path.join(d, f)))   # LF, whatever the clone has
        for f, fn in patches.items():
            save(os.path.join(dst, f), fn(load(os.path.join(dst, f))))
            print('patched', name + '/' + f)


if __name__ == '__main__':
    main()
