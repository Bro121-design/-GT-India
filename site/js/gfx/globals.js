// Frame-global shader state shared by EVERY built-in three.js material.
// Trick: a Float32Array (and textures whose clone() returns themselves) survive UniformsUtils.clone by reference,
// so adding them to ShaderLib.*.uniforms gives all materials (including those from GLTFLoader) live globals.
import * as THREE from 'three';

export const GN = 32;
export const G = new Float32Array(GN * 4);
// slot indices
export const I = {
  SUN: 0,        // xyz dir to sun (or moon), w night 0..1
  SUNCOL: 1,     // rgb irradiance, w time (s)
  FOG: 2,        // haze beta, haze 1/H, fog beta, fog 1/H
  FOG2: 3,       // fog base y, shaft strength, sky gain, fog max distance
  WET: 4,        // wet, puddle, reflection strength, alpha mode (1 = store ambient fraction in alpha)
  PLANE: 5,      // reflection plane n.xyz, d relative to the camera
  SH: 6,         // cascade count, fade, tan(sun radius)*2, shadow strength
  SHT: 7,        // world texel size of cascade 0..3
  SHD: 8,        // depth range (m) of cascade 0..3
  SHM: 9,        // 4 cascades x 3 rows (camera relative) -> 9..20
  LAMPF: 21,     // lamp field origin x, z, 1/size, gain
  LAMPR: 22,     // lamp field ref y, pool count, headlight on, lamp Hz flicker unused
  RES: 23,       // 1/w, 1/h, pass id (0 main, 1 reflection, 2 probe), frame
  WIND: 24,      // dir x, z, strength, gust time
  REFLM: 25,     // reflection matrix rows x,y,w -> 25..27 (camera relative)
  HEADP: 28,     // headlight pos (camera relative), half spacing
  HEADD: 29,     // headlight dir, intensity
  HEADR: 30,     // headlight right vector, high beam 0..1
  PROBE: 31,     // probe centre (camera relative), strength
};
export const set4 = (i, x, y, z, w) => { const o = i * 4; G[o] = x; G[o + 1] = y; G[o + 2] = z; G[o + 3] = w; };

export const MAX_LAMPS = 8;
export const L = new Float32Array(MAX_LAMPS * 8);   // [relx,rely,relz,range, r,g,b,-]

// A texture usable as a shared uniform: never cloned, never "uploaded".
export function shared(tex) { tex.isRenderTargetTexture = false; tex.clone = function () { return this; };
  if (!tex.isDepthTexture) Object.defineProperty(tex, 'version', { get: () => 0, set() {} });      // render targets that were not drawn yet must not be 'uploaded'
  return tex; }

// Stand-in for a render target texture: materials bind whatever GL texture it currently points to, so it can be
// detached while that target is being drawn (otherwise WebGL reports a feedback loop and drops the draw).
export function proxy(renderer, rt, cube = false) {
  const t = shared(cube ? new THREE.CubeTexture() : new THREE.Texture()), P = renderer.properties;
  return { tex: t, attach() { P.get(t).__webglTexture = P.get(rt.texture).__webglTexture; }, detach() { P.get(t).__webglTexture = null; } };
}

export const TEX = {};                              // name -> { value } filled by the subsystems before first compile

export const COMMON = /* glsl */`
#ifndef GFX_COMMON
#define GFX_COMMON
uniform vec4 gfxG[${GN}];
#define gSunDir gfxG[0].xyz
#define gNight gfxG[0].w
#define gSunCol gfxG[1].xyz
#define gTime gfxG[1].w
#define gWet gfxG[4].x
#define gPuddle gfxG[4].y
#define gPass gfxG[23].z
#define gCam cameraPosition
#endif
`;

export const SKYUV = /* glsl */`
vec2 gfxSkyUV(vec3 d){ float e = asin(clamp(d.y,-1.,1.))*0.63661977; return vec2(atan(d.z,d.x)*0.15915494+0.5, 0.5+0.5*sign(e)*sqrt(abs(e))); }
vec3 gfxSkyDir(vec2 uv){ float a=(uv.x-0.5)*6.2831853; float t=uv.y*2.-1.; float e=sign(t)*t*t*1.5707963; return vec3(cos(a)*cos(e), sin(e), sin(a)*cos(e)); }
`;

export const FOG_GLSL = /* glsl */`
// optical depth of exp(-h/H) medium between the camera and rel
float gfxOD(float y0, float dy, float d, float invH){
  float a = exp(clamp(-y0*invH,-30.,4.));
  float k = dy*invH;
  float f = abs(k) > 1e-3 ? (1.-exp(clamp(-k,-30.,30.)))/k : 1.-0.5*k;
  return a*f*d;
}
// rgb in-scatter, a transmittance (mean). T3 = coloured transmittance
void gfxFogTerms(vec3 rel, out vec3 T3, out vec3 S){
  float d = min(length(rel), gfxG[3].w);
  vec3 v = rel/max(length(rel),1e-4);
  float y0 = cameraPosition.y - gfxG[3].x;
  float od1 = gfxG[2].x*gfxOD(y0, rel.y, d, gfxG[2].y);
  float od2 = gfxG[2].z*gfxOD(y0, rel.y, d, gfxG[2].w);
  T3 = exp(-od1*vec3(0.86,1.0,1.22)-od2);
  vec3 dir = normalize(vec3(v.x, max(v.y,0.0)*0.6+0.035, v.z));
  S = textureLod(gfxSkyTex, gfxSkyUV(dir), 0.).rgb*gfxG[3].z;
  S *= (1.-T3);
}
`;

const FRAG_PARS = /* glsl */`
${COMMON}
#ifndef GFX_FRAG
#define GFX_FRAG
uniform highp sampler2D gfxSkyTex;
uniform highp sampler2D gfxNoise;
varying vec3 vGfxRel;
float gfxAmbFrac = 0.;
${SKYUV}
${FOG_GLSL}
float gfxIGN(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(0.06711056,0.00583715)))); }
vec2 gfxVogel(int i, float n, float phi){ float r = sqrt((float(i)+0.5)/n); float t = float(i)*2.39996323+phi; return r*vec2(cos(t),sin(t)); }
#if NUM_DIR_LIGHTS > 0
  uniform highp sampler2DShadow gfxShadow0;
  #if NUM_DIR_LIGHTS > 1
  uniform highp sampler2DShadow gfxShadow1;
  #endif
  #if NUM_DIR_LIGHTS > 2
  uniform highp sampler2DShadow gfxShadow2;
  uniform highp sampler2D gfxShadowRaw0;
  #endif
  #if NUM_DIR_LIGHTS > 3
  uniform highp sampler2DShadow gfxShadow3;
  #endif
  vec3 gfxShCoord(int c, vec3 rel){ int o = 9+c*3; vec4 p = vec4(rel,1.); return vec3(dot(gfxG[o],p),dot(gfxG[o+1],p),dot(gfxG[o+2],p)); }
  float gfxRawDepth(vec4 v){ return dot(v, vec4(255./256., 255./65536., 255./16777216., 1./16777216.)); }
  float gfxTap(int c, vec3 q){
    #if NUM_DIR_LIGHTS > 3
    if (c==3) return textureLod(gfxShadow3, q, 0.);
    #endif
    #if NUM_DIR_LIGHTS > 2
    if (c==2) return textureLod(gfxShadow2, q, 0.);
    #endif
    #if NUM_DIR_LIGHTS > 1
    if (c==1) return textureLod(gfxShadow1, q, 0.);
    #endif
    return textureLod(gfxShadow0, q, 0.);
  }
  float gfxPCF(int c, vec3 rel, vec3 N, float NoL){
    float texel = gfxG[7][c];              // metres per shadow texel
    float slope = sqrt(1.-NoL*NoL)/max(NoL,0.08);
    vec3 q = gfxShCoord(c, rel + N*(texel*(1.4+min(slope,4.)*0.75)+0.006));
    float inv = length(gfxG[9+c*3].xyz);    // metres -> uv
    float phi = gfxIGN(gl_FragCoord.xy)*6.2831853;
    float bias = (0.012+texel*0.6)/gfxG[8][c];
    float s = 0.;
    #if NUM_DIR_LIGHTS > 2
      const int NT = NUM_DIR_LIGHTS > 3 ? 16 : 11;
      float rad = 1.35*texel;
      if (c==0){                            // contact hardening: blocker search on the raw depth
        float bd = 0., bn = 0.;
        float sr = 0.22*inv;
        for (int i=0;i<6;i++){ float z = gfxRawDepth(textureLod(gfxShadowRaw0, q.xy+gfxVogel(i,6.,phi)*sr, 0.)); if (z < q.z-bias*1.5){ bd += z; bn += 1.; } }
        float dist = bn > 0. ? (q.z-bd/bn)*gfxG[8][0] : 0.;
        rad = clamp(dist*gfxG[6].z, 1.3*texel, 0.32);
      } else rad = 1.6*texel;
      rad *= inv;
      bias += rad/inv*0.35*min(slope,4.)/gfxG[8][c]*0.5;
      for (int i=0;i<NT;i++) s += gfxTap(c, vec3(q.xy+gfxVogel(i,float(NT),phi)*rad, q.z-bias));
      return s/float(NT);
    #elif NUM_DIR_LIGHTS == 2
      float rad = 1.5*texel*inv;
      for (int i=0;i<6;i++) s += gfxTap(c, vec3(q.xy+gfxVogel(i,6.,phi)*rad, q.z-bias));
      return s/6.;
    #else
      float h = 0.75*texel*inv;
      s  = gfxTap(c, vec3(q.xy+vec2(-h,-h), q.z-bias)); s += gfxTap(c, vec3(q.xy+vec2(h,-h), q.z-bias));
      s += gfxTap(c, vec3(q.xy+vec2(-h,h), q.z-bias));  s += gfxTap(c, vec3(q.xy+vec2(h,h), q.z-bias));
      return s*0.25;
    #endif
  }
  float gfxCloudShadow(vec3 wpos){
    vec2 p = (wpos.xz - gSunDir.xz*(1400./max(gSunDir.y,0.12)))*0.00022 + gTime*vec2(0.0009,0.0004);
    float n = textureLod(gfxNoise, p, 0.).r*0.65+textureLod(gfxNoise, p*2.7+0.3, 0.).g*0.35;
    return 1.-gfxG[6].y*smoothstep(0.5,0.68,n);
  }
  float gfxSunShadow(vec3 rel, vec3 N, float NoL){
    if (NoL <= 0.) return 0.;
    float res = 1.; bool hit = false;
    const int NC = NUM_DIR_LIGHTS;
    for (int c=0;c<NC;c++){
      vec3 q = gfxShCoord(c, rel);
      float m = max(abs(q.x-0.5),abs(q.y-0.5));
      if (m < 0.485 && q.z < 1.){
        res = gfxPCF(c, rel, N, NoL);
        float t = smoothstep(0.42,0.48,m);
        if (t > 0.){ float o = 1.; if (c+1<NC) o = gfxPCF(c+1, rel, N, NoL); res = mix(res,o,t); }
        break;
      }
    }
    return res*gfxCloudShadow(rel+cameraPosition);
  }
  uniform highp sampler2D gfxLampTex;
  uniform vec4 gfxL[${MAX_LAMPS * 2}];
  // irradiance on the ground plane from all street lamps outside the real-light pool
  vec3 gfxLampField(vec3 wpos, vec3 N){
    if (gfxG[21].w <= 0.) return vec3(0.);
    vec2 uv = (wpos.xz-gfxG[21].xy)*gfxG[21].z;
    if (max(abs(uv.x-0.5),abs(uv.y-0.5)) > 0.495) return vec3(0.);
    vec4 e = textureLod(gfxLampTex, uv, 0.);
    float y = e.a/max(e.r+e.g+e.b,1e-4)+gfxG[22].x;       // weighted lamp height
    float below = y-wpos.y;
    float k = smoothstep(-1.5,2.5,below)*mix(1.,0.35,smoothstep(1.,0.,N.y))*max(N.y*0.75+0.35,0.05);
    return e.rgb*k*gfxG[21].w*smoothstep(0.495,0.42,max(abs(uv.x-0.5),abs(uv.y-0.5)));
  }
  // low beam: wide, flat, with a sharp cut-off just below the horizon and a kick-up on the kerb (left) side
  vec3 gfxHeadlight(vec3 rel, out vec3 Lw){
    vec3 d = rel-gfxG[28].xyz; float r2 = dot(d,d); float r = sqrt(r2); d /= max(r,1e-3); Lw = -d;
    float f = dot(d,gfxG[29].xyz); if (f <= 0.02) return vec3(0.);
    float x = dot(d,gfxG[30].xyz)/f;
    float upY = dot(d, cross(gfxG[30].xyz,gfxG[29].xyz))/f;
    float cut = -0.012 + clamp(-x*0.18,0.,0.05) + gfxG[30].w*0.14;
    float v = smoothstep(cut+0.012,cut-0.012,upY)*exp(-pow(max(0.,cut-upY)*3.2,1.2));
    float hz = exp(-x*x*2.2)*0.9+exp(-x*x*22.)*1.5;
    float lobes = 0.85+0.15*cos(x*r*3.1415/max(gfxG[28].w*2.,0.5))*exp(-r*0.18);
    float aim = 0.38+pow(min(r,55.)*0.15,1.75);                  // a real lamp throws most of its light far down the road
    aim *= mix(.22,1.,smoothstep(1.5,13.,r));                  // no hot patch right under the nose
    return vec3(1.,0.975,0.93)*gfxG[29].w*v*hz*lobes*aim/(r2+3.)*smoothstep(190.,70.,r);
  }
#endif
#endif
`;

const DIRECT = /* glsl */`
#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )
{
  vec3 gfxN = inverseTransformDirection( normalize(vNormalGFX), viewMatrix );
  directLight.visible = true;
  directLight.direction = normalize( ( viewMatrix * vec4( gSunDir, 0.0 ) ).xyz );
  float gfxNoL = clamp( dot( normalize(vNormalGFX), directLight.direction ), 0., 1. );
  #ifdef GFX_TRANSLUCENT
    gfxNoL = abs( dot( normalize(vNormalGFX), directLight.direction ) )*0.8+0.2;
  #endif
  float gfxSh = gfxSunShadow( vGfxRel, gfxN, gfxNoL );
  #if NUM_DIR_LIGHTS > 1
    // average over the 2x2 quad: four times the shadow samples for free
    vec2 gfxSg = mod( floor( gl_FragCoord.xy ), 2. )*2.-1.;
    gfxSh = clamp( gfxSh - 0.5*dFdx( gfxSh )*gfxSg.x, 0., 1. ); gfxSh = clamp( gfxSh - 0.5*dFdy( gfxSh )*gfxSg.y, 0., 1. );
  #endif
  directLight.color = gSunCol * gfxSh;
  #ifdef GFX_SUNMASK
    directLight.color *= gfxSunMask;
  #endif
  RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
  #ifdef GFX_TRANSLUCENT
    float gfxBack = pow( clamp( dot( geometryViewDir, -directLight.direction ), 0., 1. ), 3. );
    float gfxWrap = clamp( dot( -geometryNormal, directLight.direction )*0.6+0.4, 0., 1. );
    reflectedLight.directDiffuse += directLight.color * gfxTransCol * ( gfxWrap*0.55 + gfxBack*1.3 ) * RECIPROCAL_PI;
  #endif
  if ( gNight > 0.01 ) {
    int gfxNL = int( gfxG[22].y );
    for ( int i = 0; i < ${MAX_LAMPS}; i ++ ) {
      if ( i >= gfxNL ) break;
      vec4 lp = gfxL[i*2]; vec4 lc = gfxL[i*2+1];
      vec3 d = lp.xyz - vGfxRel; float r2 = dot(d,d);
      if ( r2 > lp.w*lp.w ) continue;
      vec3 ld = d/sqrt(r2);
      float win = clamp(1.-r2/(lp.w*lp.w),0.,1.);
      directLight.direction = normalize( ( viewMatrix * vec4( ld, 0.0 ) ).xyz );
      directLight.color = lc.rgb * win*win/(r2+0.5) * smoothstep(-0.05,0.35,ld.y);
      RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
    }
    if ( gfxG[29].w > 0. ) {
      vec3 hl; vec3 hc = gfxHeadlight( vGfxRel, hl );
      if ( hc.g > 1e-4 ) {
        directLight.direction = normalize( ( viewMatrix * vec4( hl, 0.0 ) ).xyz );
        directLight.color = hc;
        RE_Direct( directLight, geometryPosition, geometryNormal, geometryViewDir, geometryClearcoatNormal, material, reflectedLight );
      }
    }
  }
}
#endif
`;

const OPAQUE_FRAG = /* glsl */`
#ifdef OPAQUE
  diffuseColor.a = 1.0;
#endif
#ifdef USE_TRANSMISSION
  diffuseColor.a *= material.transmissionAlpha;
#endif
{
  #if defined( RE_IndirectDiffuse ) && defined( OPAQUE )
    // fraction of ambient light goes to alpha so that the AO pass darkens ambient light only
    vec3 gfxInd = reflectedLight.indirectDiffuse + reflectedLight.indirectSpecular;
    float gfxTot = dot( outgoingLight, vec3(0.3,0.6,0.1) );
    diffuseColor.a = mix( 1.0, clamp( dot( gfxInd, vec3(0.3,0.6,0.1) ) / max( gfxTot, 1e-4 ), 0., 1. ), gfxG[4].w );
  #endif
  #ifdef USE_FOG
    vec3 gfxT3, gfxS; gfxFogTerms( vGfxRel, gfxT3, gfxS );
    #ifdef PREMULTIPLIED_ALPHA
      gfxS *= diffuseColor.a;
    #endif
    outgoingLight = outgoingLight * gfxT3 + gfxS;
    #ifdef OPAQUE
      diffuseColor.a = mix( 1.0, diffuseColor.a * gfxT3.g, gfxG[4].w );
    #endif
  #endif
}
outgoingLight = min( outgoingLight, vec3( 400.0 ) );
gl_FragColor = vec4( outgoingLight, diffuseColor.a );
`;

// Tone curve: Uchimura's "Gran Turismo" operator, applied half per channel and half hue preserving.
export const TONEMAP = /* glsl */`
vec3 gfxCurve(vec3 x){
  const float P=1.0, a=1.0, m=0.22, l=0.4, c=1.28, b=0.0;
  const float l0=((P-m)*l)/a, S0=m+l0, S1=m+a*l0, C2=(a*P)/(P-S1), CP=-C2/P;
  vec3 w0=1.-smoothstep(0.,m,x), w2=step(m+l0,x), w1=1.-w0-w2;
  vec3 T=m*pow(max(x,0.)/m,vec3(c))+b, S=P-(P-S1)*exp(CP*(x-S0)), L=m+a*(x-m);
  return T*w0+L*w1+S*w2;
}
vec3 gfxTone(vec3 c){
  c = max(c, 0.); c *= min(1., 9./max(max(c.r,c.g),max(c.b,1e-5)));      // emitters keep their hue: red lamps stay red
  vec3 pc = gfxCurve(c);
  float mx = max(max(c.r,c.g),max(c.b,1e-5));
  float t = gfxCurve(vec3(mx)).x;
  vec3 hp = c/mx*t;
  float sat = 1.-min(c.r,min(c.g,c.b))/mx; sat *= sat; sat *= sat;
  hp = mix(hp, vec3(t), smoothstep(0.55,1.35,mx/(mx+2.2)*1.6)*0.85*(1.-.8*sat));
  return clamp(mix(pc, hp, 0.42), 0., 1.);
}
vec3 gfxGrade(vec3 c){            // very light print grade: gentle contrast, slight saturation, neutral shadows
  float l = dot(c, vec3(0.2126,0.7152,0.0722));
  c = mix(vec3(l), c, 1.06);
  return clamp(c, 0., 1.);
}
`;

let installed = false;
export function install() {
  if (installed) return; installed = true;
  const C = THREE.ShaderChunk;
  C.fog_pars_vertex = `
#define GFX_REL
varying vec3 vGfxRel;
#ifndef GFX_COMMON
${COMMON}
#endif
`;
  C.project_vertex += `
#ifdef GFX_REL
  #define GFX_REL_DONE
  vGfxRel = mvPosition.xyz * mat3( viewMatrix );
#endif
`;
  C.fog_vertex = `
#if defined( GFX_REL ) && ! defined( GFX_REL_DONE ) && defined( USE_FOG )
  vGfxRel = mvPosition.xyz * mat3( viewMatrix );
#endif
`;
  C.fog_pars_fragment = FRAG_PARS;
  C.fog_fragment = '';
  C.shadowmap_pars_vertex = ''; C.shadowmap_vertex = ''; C.shadowmap_pars_fragment = '';
  C.shadowmask_pars_fragment = 'float getShadowMask(){ return 1.0; }';
  // geometric normal used for shadow offsets
  C.normal_fragment_begin += '\nvec3 vNormalGFX = normal;\n';
  const src = C.lights_fragment_begin;
  const a = src.indexOf('#if ( NUM_DIR_LIGHTS > 0 ) && defined( RE_Direct )');
  const b = src.indexOf('#if ( NUM_RECT_AREA_LIGHTS > 0 )');
  if (a < 0 || b < 0) throw new Error('gfx: three.js lights chunk changed, expected r180');
  C.lights_fragment_begin = src.slice(0, a) + DIRECT + src.slice(b);
  C.lights_fragment_maps = C.lights_fragment_maps
    .replace('radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness );', 'radiance += getIBLRadiance( geometryViewDir, geometryNormal, material.roughness ) * mix( 1., .3, gfxG[0].w );   // night sky-glow lights surfaces, but trees and houses hide it from mirrors')
    .replace('clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness );', 'clearcoatRadiance += getIBLRadiance( geometryViewDir, geometryClearcoatNormal, material.clearcoatRoughness ) * mix( 1., .3, gfxG[0].w );')
    .replace('iblIrradiance += getIBLIrradiance( geometryNormal );', `iblIrradiance += getIBLIrradiance( geometryNormal );
    #if NUM_DIR_LIGHTS > 0
      irradiance += gfxLampField( vGfxRel + cameraPosition, inverseTransformDirection( geometryNormal, viewMatrix ) );
    #endif`)
    + `
#ifdef GFX_RADIANCE
  GFX_RADIANCE
#endif
`;
  C.opaque_fragment = OPAQUE_FRAG;
  C.tonemapping_pars_fragment = C.tonemapping_pars_fragment.replace('vec3 CustomToneMapping( vec3 color ) { return color; }',
    TONEMAP + '\nvec3 CustomToneMapping( vec3 color ) { return gfxGrade( gfxTone( color * toneMappingExposure ) ); }');
  for (const k of ['basic', 'lambert', 'phong', 'standard', 'toon', 'matcap', 'points', 'dashed', 'sprite', 'physical', 'shadow']) addUniforms(THREE.ShaderLib[k].uniforms);
}

export function addUniforms(u) {
  u.gfxG = { value: G }; u.gfxL = { value: L };
  for (const k in TEX) u[k] = { value: TEX[k].value };
  return u;
}

// column-major Matrix4 * translate(cam) -> three rows
const _e = new Float64Array(16);
export function setRows(slot, m, cx, cy, cz, rows = 'xyz') {
  const e = m.elements;
  for (let i = 0; i < 16; i++) _e[i] = e[i];
  const r = rows === 'xyz' ? 0 : 1;
  for (let k = 0; k < 3; k++) {
    const j = r && k === 2 ? 3 : k, o = (slot + k) * 4;
    G[o] = _e[j]; G[o + 1] = _e[4 + j]; G[o + 2] = _e[8 + j];
    G[o + 3] = _e[j] * cx + _e[4 + j] * cy + _e[8 + j] * cz + _e[12 + j];
  }
}
