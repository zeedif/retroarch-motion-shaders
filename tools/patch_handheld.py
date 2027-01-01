#!/usr/bin/env python3
"""Make a motion-aware copy of libretro's Game Boy dot-matrix shader (v1.5).

Why: it turns the accelerometer into a shadow offset with the gravity direction normalised and taken as it is. Held upright in landscape
that vector is almost constant (pitching the console only changes it as cos of the angle), so nothing visibly follows the console. Here the
shadow follows the change of tilt since the rest pose RetroArch captured (AccelerometerRest), with a full-scale angle you can set, and a
test input for checking it. The shadow's look and travel are the library's own.

The library's shader keeps its own license (GPL-3); nothing of it is stored in this repository: this script rewrites a copy on your machine.

usage: patch_handheld.py <local clone of libretro/slang-shaders> <out dir>
  writes <out>/gameboy/*   copy of handheld/shaders/gameboy/shader-files; gb-6-composite patched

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


JOBS = {
    'gameboy': (('handheld', 'shaders', 'gameboy', 'shader-files'), {'gb-6-composite.slang': patch_gb_composite}),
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
