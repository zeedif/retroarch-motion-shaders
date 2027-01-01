#version 450

/*
   Colour of a television of the 80s and 90s
   Takes the place of an empty pass at the head of a CRT chain, before any composite filter, and turns the core's picture into what such a set
   showed. Turn the chain's own colour profile off (crt-guest-advanced: CP = -1).

   What is modelled, and where the numbers come from:
   - Decoder. Consumer sets did not decode colour by the book: their chips pulled the red and green axes to suit their phosphors and bluish white.
     Reds and oranges come out stronger and sky blues lean to cyan. Mean of twelve decoders: three sets measured with a colorimeter by
     PlainOldPants (RCA 1989, Toshiba 1985, Panasonic 2000) and nine chips from their datasheets (Sony, Toshiba, Mitsubishi, JVC).
   - Phosphors. Mean of the same sets, adapted (Bradford) to the white of the screen you are looking at.
   - Data: github.com/ChthonVII/gamutthingy (src/constants.h).
   Greys are left exactly as they come. Where a television would have driven a channel past white the value bends towards it instead of clipping,
   so that gradients survive.

   NES: a palette is already decoded. Use Nestopia's "Consumer", whose axes are nearly this mean, and ZGM_TV_DECODER = 0.

   License: CC0 / public domain.
*/

layout(push_constant) uniform Push
{
   float ZGM_TV_DECODER;
   float ZGM_TV_PHOSPHOR;
   float ZGM_TV_WHITE;
} param;

layout(std140, set = 0, binding = 0) uniform UBO { mat4 MVP; } global;

#pragma parameter ZGM_TV_DECODER  "=== TV COLOUR === Decoder (1 = mean TV)" 1.0 0.0 1.5 0.05
#pragma parameter ZGM_TV_PHOSPHOR "      Phosphors (1 = mean TV)" 1.0 0.0 1.0 0.05
#pragma parameter ZGM_TV_WHITE    "      Bluish white (1 = 9300 K)" 0.0 0.0 1.0 0.05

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

// columns: what the red, green and blue of the signal add to each gun
const mat3 DECODER = mat3( 1.3872, -0.0113,  0.0203,
                          -0.1586,  0.9712, -0.0157,
                          -0.2286,  0.0401,  0.9954);
// columns: the light of each phosphor in linear sRGB
const mat3 PHOSPHOR = mat3( 0.9467, 0.0168, -0.0061,
                            0.0377, 0.9659, -0.0098,
                            0.0156, 0.0174,  1.0159);
const vec3 WHITE_9300 = vec3(0.6339, 0.7575, 1.0);   // 9300 K + 8 MPCD

void main()
{
   vec3 c = clamp(texture(Source, vTexCoord).rgb, 0.0, 1.0);

   vec3 d = (DECODER * c - c) * param.ZGM_TV_DECODER;
   vec3 room = max(mix(c, 1.0 - c, step(0.0, d)), 1e-4);      // how far the channel can still go
   c = clamp(c + d / sqrt(1.0 + (d / room) * (d / room)), 0.0, 1.0);

   vec3 light = pow(c, vec3(2.2));
   light = mix(light, PHOSPHOR * light, param.ZGM_TV_PHOSPHOR);
   light *= mix(vec3(1.0), WHITE_9300, param.ZGM_TV_WHITE);

   FragColor = vec4(pow(clamp(light, 0.0, 1.0), vec3(1.0 / 2.2)), 1.0);
}
