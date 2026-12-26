#version 450

/*
   Motion state
   A 2 x 1 texel pass that turns the raw sensors into a calm "how far has the console turned" value for the passes after it.
     texel 0: xy = tilt since the rest pose, smoothed (radians, screen axes: x right, y up), z = yaw (radians), w = 1
     texel 1: xy = the tilt the console has settled at, which slowly becomes the new neutral; zw = the yaw as a turn of the glass normal
   Why smooth: the accelerometer feels the hand as well as gravity, and a shader sees its raw samples. Used as they are, a light jumps
   with every tremor. Here the tilt goes through a low-pass (ZGM_SMOOTH), is trusted less while the console is being shaken (when the
   reading is not 1 g it is not gravity), and small tremors are ignored (ZGM_DEADZONE).
   Yaw, the turn about the gravity axis, cannot be felt by an accelerometer: it is integrated from the gyroscope and leaks back to
   zero, which also keeps the gyroscope's bias from adding up.

   Setup (tools/make_preset.py writes it): alias = "MOTION", float_framebuffer = true, filter_linear = false,
   scale_type = absolute, scale_x = 2, scale_y = 1. It does not pass the picture on: the glass pass reads that by its alias.
   Needs RetroArch with the Gyroscope/Accelerometer uniforms (nightly after 2026-03) and Settings > Input > "Auxiliary Sensor
   Input" on. Without them it holds 0 and everything stays still.
   License: CC0 / public domain.
*/

layout(push_constant) uniform Push
{
   vec4 OutputSize;
   uint FrameTimeDelta;     // microseconds since the previous frame
} param;

layout(std140, set = 0, binding = 0) uniform UBO
{
   mat4 MVP;
#ifdef _HAS_SENSOR_UNIFORMS
   vec3 Gyroscope;          // rad/s about the device's own X, Y, Z
   vec3 Accelerometer;      // g, reaction to gravity (face-up and still: +Z = 1)
   vec3 AccelerometerRest;
#endif
   float ZGM_YAW_ENABLE;
   float ZGM_YAW_RETURN;
   float ZGM_SMOOTH;
   float ZGM_DEADZONE;
   float ZGM_RECENTER;
   float ZGM_TEST_YAW;
} global;

#pragma parameter ZGM_SMOOTH     "== MOTION FILTER == Smoothing (seconds)" 0.35 0.0 2.0 0.05
#pragma parameter ZGM_DEADZONE   "      Tremor ignored (degrees)" 0.6 0.0 5.0 0.1
#pragma parameter ZGM_RECENTER   "      Seconds to accept a new holding pose (0 = never)" 12.0 0.0 60.0 1.0
#pragma parameter ZGM_YAW_ENABLE "      Gyro yaw tracking (OFF/ON)" 1.0 0.0 1.0 1.0
#pragma parameter ZGM_YAW_RETURN "      Seconds to settle back after a turn" 1.2 0.2 8.0 0.1
#pragma parameter ZGM_TEST_YAW   "      Test: pretend the device turns at this rate (rad/s)" 0.0 -3.0 3.0 0.1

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
layout(set = 0, binding = 2) uniform sampler2D MOTIONFeedback;

void main()
{
   vec4 now    = vec4(0.0, 0.0, 0.0, 1.0);
   vec2 settle = vec2(0.0);
   vec2 yawTurn = vec2(0.0);

#ifdef _HAS_SENSOR_UNIFORMS
   vec4 prev = texelFetch(MOTIONFeedback, ivec2(0, 0), 0);
   settle    = texelFetch(MOTIONFeedback, ivec2(1, 0), 0).xy;
   if (any(isnan(prev)) || any(isinf(prev)) || any(isnan(settle)) || any(isinf(settle)))
   {
      prev = vec4(0.0);
      settle = vec2(0.0);
   }

   float dt = clamp(float(param.FrameTimeDelta) * 1e-6, 0.0, 0.1);
   vec3  a  = global.Accelerometer;
   vec3  r  = global.AccelerometerRest;
   float g  = length(a);
   // before the accelerometer has reported, assume an upright device
   vec3 up  = (g > 0.3) ? a / g : vec3(0.0, 1.0, 0.0);

   now.xy = prev.xy;
   if (g > 0.3)
   {
      // Rotation since the rest pose as far as gravity can tell: up x rest, taken as a turn of the glass normal.
      vec3 ru = (length(r) > 0.3) ? normalize(r) : up;
      vec3 d  = cross(up, ru);
      vec2 tilt = vec2(d.y, -d.x);

      if (global.ZGM_RECENTER > 0.5)
         settle += (tilt - settle) * (1.0 - exp(-dt / global.ZGM_RECENTER));
      else
         settle = vec2(0.0);

      vec2  want = tilt - settle;
      float len  = length(want);
      float dead = radians(global.ZGM_DEADZONE);
      want *= (len > 1e-5) ? max(len - dead, 0.0) / len : 0.0;

      // 1 while the reading is gravity alone, falling to 0 when a shake pushes it 0.3 g away from 1 g.
      float trust = 1.0 - smoothstep(0.05, 0.30, abs(g - 1.0));
      float k = (global.ZGM_SMOOTH > 0.01) ? 1.0 - exp(-dt / global.ZGM_SMOOTH) : 1.0;
      now.xy += (want - prev.xy) * k * trust;
   }

   if (global.ZGM_YAW_ENABLE > 0.5)
   {
      float rate = dot(global.Gyroscope, -up);              // rad/s, positive = turning to the device's right
      rate = sign(rate) * max(abs(rate) - 0.02, 0.0) + global.ZGM_TEST_YAW;     // a gyroscope at rest still reads up to about 0.02
      now.z = clamp(prev.z * exp(-dt / max(global.ZGM_YAW_RETURN, 0.05)) + rate * dt, -1.5, 1.5);
      yawTurn = now.z * vec2(-up.y, up.x);                  // upright: sideways; lying flat: a turn on the table moves nothing
   }
#endif

   FragColor = (vTexCoord.x < 0.5) ? now : vec4(settle, yawTurn);
}
