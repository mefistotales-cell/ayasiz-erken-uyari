/** Trozos GLSL compartidos por terreno, mar, bulut y cielo. */
export const COMMON = /* glsl */ `
uniform float uTime, uDay, uCamKm;
uniform vec3 uSunDir, uHaze, uSunCol, uSkyAmb, uZenith;
uniform vec4 uBox; // x0,z0,ancho,alto
uniform sampler2D uNoise;
vec2 boxUv(vec2 xz){ return (xz - uBox.xy) / uBox.zw; }
float inBox(vec2 g){ vec2 e = smoothstep(vec2(0.), vec2(.04), g) * smoothstep(vec2(0.), vec2(.04), 1. - g); return e.x * e.y; }
/** Bruma: depende de la distancia relativa al zoom, así la vista general y la cercana respiran igual. */
vec3 haze(vec3 c, vec3 p){
  vec3 d = p - cameraPosition; float L = length(d);
  float r = max(L / (uCamKm + 4.) - 1.08, 0.);
  float far = 1. - exp(-r * r * .85);
  float air = .035 + .05 * min(r, 1.);
  float s = pow(max(dot(d / L, uSunDir), 0.), 6.) * uDay;
  vec3 h = uHaze + uSunCol * s * .12;
  return mix(c, h, clamp(max(far, air), 0., 1.));
}
`;
export const OUT = /* glsl */ `
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;
