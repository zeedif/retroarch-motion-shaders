#version 450

/*
   Reflective colour TFT: the Game Boy Color and the first Game Boy Advance (AGB-001)
   One pass, in linear light, from the core's uncorrected picture (turn the core's colour correction off).

   What is modelled, and where the numbers come from:
   - Panel. A response curve, then every subpixel adds light of its own colour. The exponent of the curve changes with the level (x = 0..1).
       GBC, 1.60 - 0.96 x: fitted with the primaries, white and black to BGB's "reality" table, photographed from a real console under a
            colour-accurate light (bgb.bircd.org/reality). Pokefan531's spectrophotometer shows the same bend: it gets lighter towards white.
       GBA, 1.55 + 1.50 x: between what that instrument reads (light from the side and from above) and what the eye matches on a real screen,
            fine black and white stripes against plain greys. Primaries from the same spectra. They put the GBA's white within 5% of the
            GBC's, so it takes the white of BGB's GBC, with that difference.
            (spectra: github.com/Brankale/Nintendo-DS-Lite-colorspace)
   - Black is not black: a reflective panel always returns some of the light. About 2% of white on the GBC, under 1% on the GBA.
   - Subpixel stripes, RGB on the GBC and BGR on the GBA, and darker gaps between rows. Smooth waves whose mean is 1: the grid takes no
     light away, the colour of a pixel stays the measured one, and there is no moire at any scale.
   - No drop shadow under the pixels. Sharp put the reflector inside the cell to avoid exactly that ("Development of HR-TFT", Sharp Technical
     Journal), and close-up photos of both consoles show none. The DMG and the Pocket, with the reflector behind the glass, do have it.
   - The frame around the panel does cast one on the picture's border: it follows the tilt.
   - The curve depends on the height the light comes from, and on the height you look from. Light from above makes the GBC lighter and the GBA
     darker, whose panel is mounted upside down (hence BGR). So lifting the face of the console towards the ceiling darkens the GBC and
     lightens the GBA. Direction and size from the same spectra, lit from below, the side and above.

   Setup (tools/build_android.py writes it): lcd-response.slang ("LCDResponse"), motion-state.slang ("MOTION"), then this, scale_type = viewport.
   License: CC0 / public domain.
*/

layout(push_constant) uniform Push
{
   vec4 OriginalSize;
   vec4 OutputSize;
   float ZGM_TFT_PANEL;
   float ZGM_TFT_LIGHT;
   float ZGM_TFT_GAMMA;
   float ZGM_TFT_BLACK;
   float ZGM_TFT_STRIPES;
   float ZGM_TFT_ROWS;
   float ZGM_TFT_ANGLE;
   float ZGM_TFT_FRAME;
   float ZGM_TFT_FRAME_X;
   float ZGM_TFT_FRAME_Y;
   float ZGM_TFT_TRAVEL;
} param;

layout(std140, set = 0, binding = 0) uniform UBO { mat4 MVP; } global;

#pragma parameter ZGM_TFT_PANEL   "=== REFLECTIVE TFT === (0 = GBC, 1 = GBA)" 0.0 0.0 1.0 1.0
#pragma parameter ZGM_TFT_LIGHT   "      Light on the screen" 0.85 0.2 1.5 0.05
#pragma parameter ZGM_TFT_GAMMA   "      Curve (1 = measured, higher = darker)" 1.0 0.5 1.6 0.05
#pragma parameter ZGM_TFT_BLACK   "      Light returned by black (1 = measured)" 1.0 0.0 2.0 0.1
#pragma parameter ZGM_TFT_STRIPES "      Subpixel stripes" 0.50 0.0 1.0 0.05
#pragma parameter ZGM_TFT_ROWS    "      Gaps between rows" 0.15 0.0 1.0 0.05
#pragma parameter ZGM_TFT_ANGLE   "== TILT == Curve changes with the angle" 1.10 0.0 2.0 0.05
#pragma parameter ZGM_TFT_FRAME   "      Shadow of the frame, darkness" 0.45 0.0 1.0 0.05
#pragma parameter ZGM_TFT_FRAME_X "      Shadow at rest, from the left (pixels)" 0.8 -8.0 8.0 0.1
#pragma parameter ZGM_TFT_FRAME_Y "      Shadow at rest, from the top (pixels)" 1.2 -8.0 8.0 0.1
#pragma parameter ZGM_TFT_TRAVEL  "      Shadow travel (pixels per radian)" 10.0 0.0 40.0 1.0

#pragma stage vertex
layout(location = 0) in vec4 Position;
layout(location = 1) in vec2 TexCoord;
layout(location = 0) out vec2 vTexCoord;
layout(location = 1) flat out vec2 native;

void main()
{
   gl_Position = global.MVP * Position;
   vTexCoord = TexCoord;
   // A core may hand over the picture already enlarged (GBA DS: 480 x 320): the grid follows the console's pixels.
   float width = (param.ZGM_TFT_PANEL > 0.5) ? 240.0 : 160.0;
   native = param.OriginalSize.xy / max(1.0, floor(param.OriginalSize.x / width + 0.01));
}

#pragma stage fragment
layout(location = 0) in vec2 vTexCoord;
layout(location = 1) flat in vec2 native;
layout(location = 0) out vec4 FragColor;
layout(set = 0, binding = 2) uniform sampler2D LCDResponse;
layout(set = 0, binding = 3) uniform sampler2D MOTION;

const float PI = 3.14159265;

// columns: what the red, green and blue subpixels add to linear sRGB
const mat3 GBC_PANEL = mat3( 0.6374, 0.0663, 0.0789,
                             0.1096, 0.4961, 0.0842,
                            -0.1203, 0.1823, 0.4253);
const vec2 GBC_CURVE = vec2(1.60, -0.96);   // exponent = x + y * level
const vec3 GBC_BLACK = vec3(0.014, 0.017, 0.021);

const mat3 GBA_PANEL = mat3( 0.8768, 0.1109, 0.1369,
                             0.1720, 0.5969, 0.1855,
                            -0.1542, 0.2623, 0.4303);
const vec2 GBA_CURVE = vec2(1.55, 1.50);
const vec3 GBA_BLACK = vec3(0.006, 0.007, 0.009);

vec3 toSRGB(vec3 c)
{
   c = clamp(c, 0.0, 1.0);
   return mix(12.92 * c, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c));
}

vec3 levels(ivec2 cell, vec2 curve)
{
   vec2 uv = (vec2(clamp(cell, ivec2(0), ivec2(native) - 1)) + 0.5) / native;
   vec3 v = clamp(textureLod(LCDResponse, uv, 0.0).rgb, 0.0, 1.0);
   return pow(v, curve.x + curve.y * v);
}

void main()
{
   bool gba = param.ZGM_TFT_PANEL > 0.5;
   vec2 tilt = texelFetch(MOTION, ivec2(0, 0), 0).xy;  // turn of the glass normal: x right, y up, radians
   vec2 p = vTexCoord * native;                       // in console pixels
   vec2 w = native * param.OutputSize.zw;             // size of a screen pixel, in console pixels

   float side = gba ? -1.0 : 1.0;
   vec2 curve = (gba ? GBA_CURVE : GBC_CURVE) * param.ZGM_TFT_GAMMA * exp(side * param.ZGM_TFT_ANGLE * tilt.y);

   // The screen pixel may straddle two console pixels: average them by area, in light.
   vec2 a = floor(p - 0.5 * w + 1e-4), b = floor(p + 0.5 * w - 1e-4);
   vec2 f = clamp((p + 0.5 * w - b) / w, 0.0, 1.0) * step(a + 0.5, b);
   ivec2 i = ivec2(a), j = ivec2(b);
   vec3 level = levels(i, curve);
   if (f.x > 0.0 || f.y > 0.0)
      level = mix(mix(level, levels(ivec2(j.x, i.y), curve), f.x),
                  mix(levels(ivec2(i.x, j.y), curve), levels(j, curve), f.x), f.y);

   // Stripes and rows, averaged over the screen pixel (the sinc), so they fade instead of beating when there is no room for them.
   vec2 fade = sin(PI * w) / (PI * w);
   vec3 centre = gba ? vec3(5.0, 3.0, 1.0) / 6.0 : vec3(1.0, 3.0, 5.0) / 6.0;
   vec3 stripe = 1.0 + param.ZGM_TFT_STRIPES * fade.x * cos(2.0 * PI * (p.x - centre));
   float row = 1.0 - param.ZGM_TFT_ROWS * fade.y * cos(2.0 * PI * p.y);

   vec3 light = (gba ? GBA_PANEL : GBC_PANEL) * (level * stripe) * row;
   light = max(light, 0.0) + (gba ? GBA_BLACK : GBC_BLACK) * param.ZGM_TFT_BLACK;

   // Shadow of the frame: positive offsets fall from the left and the top. The light stays in the room, so the shadow goes against the turn.
   vec2 cast = vec2(param.ZGM_TFT_FRAME_X, param.ZGM_TFT_FRAME_Y) + vec2(tilt.x, -tilt.y) * param.ZGM_TFT_TRAVEL;
   vec2 soft = 0.6 + 0.5 * abs(cast);
   vec2 near = smoothstep(-soft, soft, cast - p), far = smoothstep(-soft, soft, p - native - cast);
   vec2 open = (1.0 - near) * (1.0 - far);
   light *= 1.0 - param.ZGM_TFT_FRAME * (1.0 - open.x * open.y);

   vec3 col = toSRGB(light * param.ZGM_TFT_LIGHT);
   // interleaved gradient noise, half a level: hides the steps of the frame shadow
   col += (fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5) / 255.0;
   FragColor = vec4(col, 1.0);
}
