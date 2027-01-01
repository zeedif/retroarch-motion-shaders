#version 450

/*
   Slow response of a handheld LCD
   First pass. Every frame a pixel only covers part of the way to its new value, so what moves leaves a fading trail (and sprites that
   flicker on alternate frames look see-through, which many games count on). It feeds on its own previous output, one fetch per frame.

   The panel is driven with its lines alternating in polarity, so each frame favours the odd or the even ones (SameBoy's "accurate"
   frame blending models the same thing). ZGM_LCD_LINES is how much more of the old picture the lagging lines keep. A still picture is not changed.

   Setup: float_framebuffer = true, filter_linear = false, scale_type = source, alias = "LCDResponse".
   Turn the core's own interframe blending off.
   License: CC0 / public domain.
*/

layout(push_constant) uniform Push
{
   vec4 SourceSize;
   uint FrameCount;
   float ZGM_LCD_TRAIL;
   float ZGM_LCD_LINES;
} param;

layout(std140, set = 0, binding = 0) uniform UBO { mat4 MVP; } global;

#pragma parameter ZGM_LCD_TRAIL "=== LCD RESPONSE === Old picture left after a frame" 0.35 0.0 0.9 0.01
#pragma parameter ZGM_LCD_LINES "      Odd/even lines take turns lagging" 0.10 0.0 0.3 0.01

#pragma stage vertex
layout(location = 0) in vec4 Position;
layout(location = 1) in vec2 TexCoord;
layout(location = 0) out vec2 vTexCoord;

void main()
{
   gl_Position = global.MVP * Position;
   vTexCoord = TexCoord;
}

#pragma stage fragment
layout(location = 0) in vec2 vTexCoord;
layout(location = 0) out vec4 FragColor;
layout(set = 0, binding = 2) uniform sampler2D Source;
layout(set = 0, binding = 3) uniform sampler2D LCDResponseFeedback;

void main()
{
   ivec2 cell = ivec2(vTexCoord * param.SourceSize.xy);
   vec3 now = texelFetch(Source, cell, 0).rgb;
   vec3 old = clamp(texelFetch(LCDResponseFeedback, cell, 0).rgb, 0.0, 1.0);
   float lagging = ((uint(cell.y) + param.FrameCount) & 1u) == 0u ? 1.0 : -1.0;
   float keep = param.ZGM_LCD_TRAIL;
   keep += lagging * min(param.ZGM_LCD_LINES, keep);
   FragColor = vec4(mix(now, old, clamp(keep, 0.0, 0.95)), 1.0);
}
