// All materials of the contract. World surfaces read the shared texture arrays with world-space tiling (no UVs needed).
import * as THREE from 'three';
import { LAYERS, SURF } from './textures.js';
import { TEX } from './globals.js';
import { FACADE, FACADE_PARS } from './building.js';

const NL = Object.keys(LAYERS).length;
export const invScale = new Float32Array(NL), syncScale = () => { for (const k in LAYERS) invScale[LAYERS[k]] = 1 / SURF[k].scale; }; syncScale();
const Lx = Object.fromEntries(Object.entries(LAYERS).map(([k, v]) => ['L_' + k.toUpperCase(), v]));
const sub = s => s.replace(/\$\{(L_[A-Z]+)\}/g, (_, k) => Lx[k]);

const PARS = /* glsl */`
uniform highp sampler2DArray gfxTexA, gfxTexB; uniform highp sampler2D gfxRefl; uniform float gfxInvS[${NL}];
float gfxSunMask = 1.;
struct Srf { vec3 a; float h; vec3 n; float r; float o; };
// camera-relative coordinates keep sub-millimetre precision 7 km from the origin
vec2 gfxUV(vec2 rel, vec2 cam, float s){ return rel*s + fract(cam*s); }
const mat2 GR = mat2(.8,.6,-.6,.8);
vec2 gfxUVr(vec2 rel, vec2 cam, float s){ return (GR*rel)*s + fract((GR*cam)*s); }
Srf gfxMk(vec4 a, vec4 b){ Srf s; s.a=a.rgb; s.h=a.a; vec2 n=b.xy*2.-1.; s.n=vec3(n,sqrt(max(.02,1.-dot(n,n)))); s.r=b.z; s.o=b.w; return s; }
Srf gfxTap(int l, vec2 uv){ return gfxMk(texture(gfxTexA,vec3(uv,float(l))), texture(gfxTexB,vec3(uv,float(l)))); }
Srf gfxTapG(int l, vec2 uv, vec2 dx, vec2 dy){ return gfxMk(textureGrad(gfxTexA,vec3(uv,float(l)),dx,dy), textureGrad(gfxTexB,vec3(uv,float(l)),dx,dy)); }
Srf gfxMix(Srf a, Srf b, float k){ a.a=mix(a.a,b.a,k); a.h=mix(a.h,b.h,k); a.n=mix(a.n,b.n,k); a.r=mix(a.r,b.r,k); a.o=mix(a.o,b.o,k); return a; }
// two scales and orientations blended by low-frequency noise: no visible repeat
Srf gfxTap2(int l, vec3 W, float s){
  Srf a = gfxTap(l, gfxUV(vGfxRel.xz,cameraPosition.xz,s));
  #if NUM_DIR_LIGHTS > 1
    float k = smoothstep(.42,.58,texture(gfxNoise,W.xz*.061).r); Srf b = gfxTap(l, gfxUVr(vGfxRel.xz,cameraPosition.xz,s*.83)+.37); b.n.xy = b.n.xy*GR; a = gfxMix(a,b,k);
  #endif
  return a;
}
float gfxPuddleMask(vec3 W, float h){ float n = texture(gfxNoise,W.xz*.0173).r*.62+texture(gfxNoise,W.xz*.071+.31).g*.38; float t = mix(.30,.50,gPuddle); return smoothstep(t+.035,t-.035,n+(h-.5)*.05)*step(.02,gPuddle); }
void gfxWetten(inout vec3 alb, inout float r, inout vec3 n, vec3 N, vec3 W, float porous, float h, out float pud){
  pud = 0.; if (gWet < .01) return; float up = smoothstep(.75,.97,N.y); pud = gfxPuddleMask(W,h)*up;
  float w = gWet*mix(.55,1.,up); alb *= mix(1., mix(1.,.46,porous), w); r = mix(r, mix(r*.5,.20,.55), w*.85); n = normalize(mix(n, N, w*.30));
  alb = mix(alb, alb*.72, pud); r = mix(r, .035, pud); n = normalize(mix(n, N, pud*.985));
}
float sReflMask = 0.;
vec3 gfxPlanar(vec3 env, vec3 nV, float rough){
  if (gPass > .5 || sReflMask <= 0.) return env; if (gfxG[4].z <= 0.) return env*mix(1.,.42,sReflMask);   // no mirror pass: assume buildings hide part of the sky
  vec4 p = vec4(vGfxRel,1.); float off = abs(dot(gfxG[5],p)); vec3 q = vec3(dot(gfxG[25],p),dot(gfxG[26],p),dot(gfxG[27],p)); if (q.z <= .05) return env;
  vec2 uv = q.xy/q.z; vec3 pn = normalize((viewMatrix*vec4(gfxG[5].xyz,0.)).xyz); vec2 d = (nV-pn).xy; uv += d*vec2(-.16,.28)/(1.+q.z*.015);
  float lod = rough*7.5; vec3 c = textureLod(gfxRefl,uv,lod).rgb;
  #if NUM_DIR_LIGHTS > 2
    float s = rough*.085; c = c*.4 + (textureLod(gfxRefl,uv+vec2(0.,s),lod).rgb + textureLod(gfxRefl,uv-vec2(0.,s*.6),lod).rgb)*.3;
  #endif
  vec2 e = smoothstep(vec2(0.),vec2(.04),uv)*smoothstep(vec2(1.),vec2(.96),uv);
  return mix(env, c, e.x*e.y*smoothstep(1.4,.35,off)*gfxG[4].z*sReflMask);
}
`;
// surface body must set sAlb, sN (world), sRough, sMetal, sAO, and may set sReflMask
const HEAD = /* glsl */`float sRough=.8, sMetal=0., sAO=1., sPud=0.; vec3 sN, sAlb; vec3 W=vGfxRel+cameraPosition; vec3 N=normalize(inverseTransformDirection(vNormal,viewMatrix)); sN=N;
#ifdef DOUBLE_SIDED
  if(!gl_FrontFacing) N=-N; sN=N;
#endif
`;
const PROBE = /* glsl */`
uniform samplerCube gfxProbe; varying vec3 vObj; varying vec3 vObjN; uniform mat3 normalMatrix;
vec3 gfxProbeS(vec3 env, vec3 nV, vec3 vV, float r){ float k=gfxG[31].w; if(k<=0.||gPass>.5) return env; vec3 R=inverseTransformDirection(reflect(-vV,nV),viewMatrix); return mix(env, textureLod(gfxProbe,R,r*6.5).rgb, k*smoothstep(1.,.5,r)); }
float gh13(vec3 p){ uvec3 v=uvec3(ivec3(floor(p)))*uvec3(1664525u,22695477u,1103515245u)+1013904223u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; v^=v>>16u; v.x+=v.y*v.z; v.y+=v.z*v.x; return float((v.x^v.y)&0xffffffu)/16777215.; }
`;

const BIAS = k => `{ float d=length(mvPosition.xyz); mvPosition.xyz *= ${k}; gl_Position = projectionMatrix*mvPosition; }`;
export const LAYER_BIAS = { ground: `{ float d=length(mvPosition.xyz); float s=.015*smoothstep(15.,90.,d)+1.6e-7*d*d; mvPosition.xyz -= (viewMatrix*vec4(0.,s,0.,0.)).xyz; mvPosition.xyz *= 1.0004+1.1e-6*d; gl_Position = projectionMatrix*mvPosition; }`, over: BIAS('1.-.0012-1.4e-6*d'), over2: BIAS('1.-.0022-2.2e-6*d') };

export class Materials {
  constructor(gfx) {
    this.gfx = gfx; this.all = []; const m = this.mats = {};
    const S = (o) => this.surface(o);
    const simple = (layer, extra = '') => ({ name: layer, body: sub(`{ vec3 q=abs(N); vec2 uv; vec3 T,B; float s=gfxInvS[\${L_${layer.toUpperCase()}}]; Srf t;
        if(q.y>.62){ T=vec3(1.,0.,0.); B=vec3(0.,0.,1.); t=gfxTap2(\${L_${layer.toUpperCase()}},W,s); }
        else { if(q.x>q.z){ T=vec3(0.,0.,1.); uv=gfxUV(vGfxRel.zy,cameraPosition.zy,s); } else { T=vec3(1.,0.,0.); uv=gfxUV(vGfxRel.xy,cameraPosition.xy,s); } B=vec3(0.,1.,0.); t=gfxTap(\${L_${layer.toUpperCase()}},uv); }
        float mv=texture(gfxNoise,(W.xz+W.y*.7)*.043).r; sAlb=t.a*diffuseColor.rgb*mix(.84,1.16,mv); sN=normalize(T*t.n.x+B*t.n.y+N*t.n.z); sRough=t.r; sAO=t.o; ${extra} gfxWetten(sAlb,sRough,sN,N,W,.8,t.h,sPud); sReflMask=max(sPud,gWet*.5)*step(.8,N.y); }`) });

    // ---- roads
    const ASPH = sub(`
      float s0=gfxInvS[\${L_ASPHALT}]; Srf t=gfxTap2(\${L_ASPHALT},W,s0); float dist=length(vGfxRel);
      vec2 du=gfxUVr(vGfxRel.xz,cameraPosition.xz,gfxInvS[\${L_ROADDETAIL}]); Srf dt=gfxTap(\${L_ROADDETAIL},du); float m1=texture(gfxNoise,W.xz*.0091).r, m2=texture(gfxNoise,W.xz*.043+.2).g;
      float crack=dt.a.r*smoothstep(.36,.56,m1), tone=dt.a.g, oil=dt.a.b*.75;
      float worn=smoothstep(.42,.60,m2)*.6; float dirt=0.;
      #ifdef GFX_ROADCOORD
      if(vRoad.z>0.5){ float lanes=max(1.,vRoad.w), lw=2.*vRoad.z/lanes; float lx=(fract((vRoad.x+vRoad.z)/lw)-.5)*lw; float tr=exp(-pow((abs(lx)-.82)/.30,2.)); worn=max(worn*.5,tr*.95); oil=max(oil,exp(-pow(lx/.28,2.))*.30*(.5+m2)); dirt=smoothstep(.75,.05,vRoad.z-abs(vRoad.x)); }
      #endif
      sAlb=t.a*mix(.80,1.26,m1)*mix(.90,1.12,m2)*(.55+.90*tone); sAlb=mix(sAlb,sAlb*vec3(1.16,1.14,1.10),worn*.55); sAlb*=1.-.80*crack; sAlb=mix(sAlb,vec3(.016,.016,.017),oil*.55); sAlb=mix(sAlb,vec3(.23,.185,.13),dirt*.45*(.4+.8*m2));
      vec3 tn=normalize(vec3(t.n.xy*mix(.55,.30,worn)+dt.n.xy*.6,t.n.z)); sN=normalize(vec3(tn.x,0.,tn.y)+N*tn.z); sRough=clamp(t.r-.13*worn-.30*oil+.05*dirt,.3,1.); sAO=t.o*(1.-.4*crack);`);
    m.asphalt = S({ name: 'asphalt', road: true, body: `{ ${ASPH} gfxWetten(sAlb,sRough,sN,N,W,.62,t.h-.4*crack+.25*tone,sPud); sReflMask=max(sPud,gWet*.85); }`, refl: true });
    const mark = (col, name) => S({ name, road: true, bias: 'over', body: `{ ${ASPH} float wr=texture(gfxNoise,W.xz*.37).g*.55+texture(gfxNoise,W.xz*1.9).g*.45; float pw=smoothstep(.30,.42,wr+t.h*.16-.05*worn-.22*crack+.04); vec3 pc=${col}*mix(.74,1.04,texture(gfxNoise,W.xz*.21).r)*(.90+.18*t.h); pc=mix(pc,vec3(.22,.20,.17),smoothstep(.55,.75,texture(gfxNoise,W.xz*.9).r)*.4); sAlb=mix(sAlb,pc*diffuseColor.rgb,pw*.93); sRough=mix(sRough,.62,pw); sN=normalize(mix(sN,N,pw*.45)); gfxWetten(sAlb,sRough,sN,N,W,.25,t.h,sPud); sReflMask=max(sPud,gWet*.85); }`, refl: true, poly: -2 });
    m.marking = mark('vec3(.70,.70,.67)', 'marking'); m.markingYellow = mark('vec3(.70,.43,.055)', 'markingYellow');
    m.sidewalk = S({ ...simple('paving'), name: 'sidewalk', refl: true });
    m.kerb = S({ name: 'kerb', road: true, refl: true, body: sub(`{ vec3 q=abs(N); float s=gfxInvS[\${L_KERB}]; Srf t; vec3 T,B; vec3 tg=normalize(cross(vec3(0.,1.,0.),N)+vec3(1e-4,0.,0.)); 
        if(q.y>.7){ T=vec3(1.,0.,0.); B=vec3(0.,0.,1.); t=gfxTap(\${L_KERB},gfxUV(vGfxRel.xz,cameraPosition.xz,s)); } else { T=q.x>q.z?vec3(0.,0.,1.):vec3(1.,0.,0.); B=vec3(0.,1.,0.); t=gfxTap(\${L_KERB},q.x>q.z?gfxUV(vGfxRel.zy,cameraPosition.zy,s):gfxUV(vGfxRel.xy,cameraPosition.xy,s)); }
        float al=q.y>.7?0.:dot(W,tg); float pt=q.y>.7?0.:1.; 
        #ifdef GFX_ROADCOORD
        if(vRoad.z>.5){ al=vRoad.y; pt=1.; }
        #endif
        sAlb=t.a*mix(.82,1.12,texture(gfxNoise,W.xz*.05).r); float n=texture(gfxNoise,W.xz*.8+W.y).g; float pa=pt*gfxKerbPaint*smoothstep(.34,.46,n+.12*t.h)*smoothstep(.40,.50,texture(gfxNoise,W.xz*.0043).r+.06); float f=fwidth(al)+1e-4; float a1=fract(al*.5); float st=smoothstep(0.,f*.5,a1)*smoothstep(.5+f*.5,.5,a1); vec3 pc=mix(vec3(.030),mix(vec3(.66,.44,.06),vec3(.66),step(.5,texture(gfxNoise,W.xz*.0021+.4).r)),st); sAlb=mix(sAlb,pc*(.8+.3*n),pa*.88);
        float jt=q.y>.7?1.:smoothstep(.004,.012,abs(fract(al/.9)-.5)*.9); sAlb*=.55+.45*jt; sAlb=mix(sAlb,vec3(.20,.165,.12),smoothstep(.45,.75,n)*.35); sN=normalize(T*t.n.x+B*t.n.y+N*t.n.z); sRough=t.r; sAO=t.o*mix(.75,1.,jt); gfxWetten(sAlb,sRough,sN,N,W,.7,t.h,sPud); sReflMask=gWet*.4*step(.8,N.y); }`), pars: 'uniform float gfxKerbPaint;', uniforms: { gfxKerbPaint: { value: 1 } } });
    m.sidewalk.name = 'sidewalk';
    // ---- plain world surfaces
    m.buildingPlaster = S(simple('plaster')); m.buildingConcrete = S(simple('concrete')); m.buildingBrick = S(simple('brick')); m.roof = S(simple('terrace')); m.bark = S(simple('bark'));
    m.metal = S({ name: 'metal', color: 0xb9bec2, body: '{ float a=texture(gfxNoise,(W.xz+W.yy)*.9).g,b=texture(gfxNoise,(W.xy+W.zz)*.23).r; sAlb=diffuseColor.rgb*(.80+.35*b); float ru=smoothstep(.62,.80,a*.5+b*.55); sAlb=mix(sAlb,vec3(.20,.095,.045),ru*.7); sMetal=mix(.85,.05,ru); sRough=mix(.36+.25*a,.9,ru); }' });
    m.ground = this.makeGround(this.white(), 0, 0, 1e6); this._bld = null;
    // ---- vegetation
    const lf = gfx.lab.leaves();
    m.treeLeaf = S({ name: 'treeLeaf', std: { map: lf.map, alphaTest: 0.42, side: THREE.DoubleSide }, keepMap: true, translucent: 'sAlb*vec3(.85,.98,.42)', wind: '.035', body: '{ sAlb=diffuseColor.rgb*mix(.72,1.30,texture(gfxNoise,W.xz*.11+W.y*.07).r); vec3 q=texture(gfxLeafN,vMapUv).xyz*2.-1.; sN=normalize(N+(T3(N)*vec3(q.xy,0.))*.75); sRough=.52; sAO=.55+.45*smoothstep(.0,.35,dot(diffuseColor.rgb,vec3(.6))+.12); }', pars: 'uniform sampler2D gfxLeafN; mat3 T3(vec3 n){ vec3 t=normalize(cross(vec3(0.,1.,.01),n)); return mat3(t,cross(n,t),n); }', uniforms: { gfxLeafN: { value: lf.normalMap } }, coverage: true });
    m.grassBlade = S({ name: 'grassBlade', std: { side: THREE.DoubleSide }, uvv: true, translucent: 'sAlb*vec3(.62,.66,.30)', wind: 'grass', body: '{ float t=clamp(vGUv.y,0.,1.); float m=texture(gfxNoise,W.xz*.027).r, m2=texture(gfxNoise,W.xz*.31).g; vec3 c=mix(vec3(.036,.056,.015),vec3(.098,.138,.040),t); c=mix(c,vec3(.30,.255,.11),smoothstep(.50,.72,m*.55+m2*.45)*.75*t); sAlb=c*diffuseColor.rgb*1.05; sN=normalize(mix(N,vec3(0.,1.,0.),.72)); sRough=.68; sAO=mix(.35,1.,t); }' });
    // ---- water
    m.water = S({ name: 'water', refl: true, body: `{ float d=length(vGfxRel); vec2 p=gfxUV(vGfxRel.xz,cameraPosition.xz,1./128.)*128.; vec2 w=vec2(gTime*.35,gTime*.22); float f1=1./(1.+d*d*.0006);
        vec2 e=vec2(.35,0.); 
        #define WH(o) (texture(gfxNoise,(p+(o)+w)/8.).g*.55+texture(gfxNoise,(p+(o)-w.yx*1.3)/3.2).g*.30+texture(gfxNoise,(p+(o)+w*2.1)/32.).r*1.0)
        float h0=WH(vec2(0.)),hx=WH(e.xy),hz=WH(e.yx); vec2 g=vec2(h0-hx,h0-hz)*.42*f1*(1.+gWet*1.2); sN=normalize(vec3(g.x,1.,g.y)); float fr=pow(1.-clamp(-vGfxRel.y/d,0.,1.),4.); sAlb=mix(vec3(.030,.050,.042),vec3(.045,.062,.050),h0); sRough=mix(.045,.14,1.-f1); sReflMask=1.; }` });
    // ---- car
    m.carPaint = (color) => this.carPaint(color);
    m.carGlass = this.car({ name: 'carGlass', glass: true, std: { color: 0x0b1012, roughness: 0.03, metalness: 0, transparent: true, opacity: 0.38, side: THREE.FrontSide, envMapIntensity: 1 }, body: '' });
    m.carbon = this.car({ name: 'carbon', std: { color: 0xffffff, roughness: 0.38, metalness: 0.25, clearcoat: 1, clearcoatRoughness: 0.05 }, body: `{ vec3 q=abs(N0); vec2 p=q.y>q.x&&q.y>q.z?vObj.xz:(q.x>q.z?vObj.zy:vObj.xy); float S=430.; vec2 c=p*S; float fw=max(fwidth(c.x),fwidth(c.y)); vec2 i=floor(c); vec2 f=fract(c)-.5; float over=step(1.5,mod(i.x+i.y,4.)); float cr=over>.5?f.y:f.x; vec2 tl=over>.5?vec2(0.,cr*1.1):vec2(cr*1.1,0.); float k=clamp(1.6-fw*2.2,0.,1.); vec3 T=normalize(cross(N0,vec3(.02,.03,1.))),B=cross(N0,T); float aniso=over>.5?abs(dot(V0,T)):abs(dot(V0,B)); diffuseColor.rgb=mix(vec3(.022),mix(vec3(.010),vec3(.050),pow(1.-aniso,2.)+.25*(1.-abs(cr)*2.)),k); cN=normalize(N0+(T*tl.x+B*tl.y)*.45*k); }` });
    m.rubber = this.car({ name: 'rubber', std: { color: 0x141414, roughness: 0.86, metalness: 0 }, body: '{ float n=gh13(floor(vObj*1400.)); float d=texture(gfxNoise,vObj.zy*3.1).g; diffuseColor.rgb*=.85+.25*n; diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.10,.088,.070),smoothstep(.50,.80,d)*.30); roughnessFactor=clamp(.90-.12*d,.4,1.); }' });
    m.brakeDisc = this.car({ name: 'brakeDisc', std: { color: 0x8d8f92, roughness: 0.34, metalness: 0.92 }, body: '{ float r=length(vObj.yz); float g=sin(r*5200.)*.5+.5; float k=clamp(1.-fwidth(r*5200.)*.25,0.,1.); diffuseColor.rgb*=mix(1.,.82+.3*g,k)*(.86+.2*sin(r*310.)); vec2 a=vec2(atan(vObj.z,vObj.y),r); vec2 h=vec2(fract(a.x*48./6.2831853+floor(r*62.)*.33)-.5,fract(r*62.)-.5); float hole=smoothstep(.20,.13,length(h*vec2(r*6.28/48.*62.,1.))); diffuseColor.rgb*=1.-.9*hole*clamp(1.4-fwidth(r)*190.,0.,1.); }' });
    m.headlight = this.car({ name: 'headlight', std: { color: 0xdfe6ea, roughness: 0.08, metalness: 0.4, emissive: 0xfff6e6, emissiveIntensity: 1.2, clearcoat: 1, clearcoatRoughness: 0.03 }, body: '' });
    m.taillight = this.car({ name: 'taillight', std: { color: 0x3a0506, roughness: 0.12, metalness: 0, emissive: 0xff0a05, emissiveIntensity: 0.25, clearcoat: 1, clearcoatRoughness: 0.03 }, body: '' });
    m.glass = this.car({ name: 'glass', std: { color: 0x10181a, roughness: 0.05, metalness: 0.0, envMapIntensity: 1.6 }, body: '' });
    m.lampGlow = new THREE.MeshBasicMaterial({ color: 0xfff0d8, name: 'lampGlow' }); m.lampGlow.color.setRGB(0.6, 0.6, 0.58);       // brightened at night by Gfx.setTime
    for (const k in m) if (m[k].isMaterial) m[k].name = m[k].name || k;
  }
  white() { if (!this._w) { this._w = new THREE.DataTexture(new Uint8Array([255, 0, 0, 0]), 1, 1); this._w.needsUpdate = true; } return this._w; }

  surface({ name, body, std = {}, color, road, bias, poly, refl, keepMap, translucent, wind, pars = '', uniforms = {}, uvv, coverage, defines }) {
    const mat = new THREE.MeshStandardMaterial({ color: color ?? 0xffffff, roughness: 1, metalness: 0, ...std }); mat.name = name; if (poly) { mat.polygonOffset = true; mat.polygonOffsetFactor = poly; mat.polygonOffsetUnits = poly * 2; }
    mat.defines = { ...mat.defines, ...(defines || {}) }; if (road) mat.defines.GFX_ROADCOORD = ''; if (translucent) { mat.defines.GFX_TRANSLUCENT = ''; mat.defines.gfxTransCol = `(${translucent})`; } if (refl) mat.defines.GFX_RADIANCE = 'radiance = gfxPlanar( radiance, geometryNormal, material.roughness );';
    mat.defines.GFX_SUNMASK = ''; mat.userData.gfx = true;
    mat.onBeforeCompile = (sh) => {
      Object.assign(sh.uniforms, { gfxInvS: { value: invScale } }, uniforms); let v = sh.vertexShader, f = sh.fragmentShader;
      const vp = (road ? '\n#ifdef GFX_ROADCOORD\nattribute vec4 aRoad; varying vec4 vRoad;\n#endif\n' : '') + (uvv ? '\n#if !defined(USE_UV)\n#endif\nvarying vec2 vGUv;\n' : '');
      v = v.replace('#include <common>', '#include <common>' + vp);
      let after = ''; if (road) after += '\n#ifdef GFX_ROADCOORD\n vRoad=aRoad;\n#endif\n'; if (uvv) after += '\n vGUv=uv;\n';
      if (wind) { const w = wind === 'grass' ? '{ vec3 wp=(vGfxRel+cameraPosition); float g=sin(gfxG[24].w*1.7+wp.x*.35+wp.z*.27)*.6+sin(gfxG[24].w*3.9+wp.x*1.3-wp.z*.9)*.25+.5; float k=uv.y*uv.y*gfxG[24].z*.10; vec3 o=vec3(gfxG[24].x,0.,gfxG[24].y)*g*k; o.y=-k*g*.35; mvPosition.xyz+=mat3(viewMatrix)*o; gl_Position=projectionMatrix*mvPosition; }'
        : `{ vec3 wp=(vGfxRel+cameraPosition); float g=sin(gfxG[24].w*1.3+wp.x*.21+wp.z*.17)+.5*sin(gfxG[24].w*4.1+wp.x*2.3+wp.y*1.9); vec3 o=vec3(gfxG[24].x,.25*g,gfxG[24].y)*g*${wind}*gfxG[24].z; mvPosition.xyz+=mat3(viewMatrix)*o; gl_Position=projectionMatrix*mvPosition; }`; after += w; }
      if (bias) after += LAYER_BIAS[bias]; v = v.replace('#include <project_vertex>', '#include <project_vertex>\n' + after);
      f = f.replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\n' + PARS + (road ? '\n#ifdef GFX_ROADCOORD\nvarying vec4 vRoad;\n#endif\n' : '') + (uvv ? 'varying vec2 vGUv;\n' : '') + pars);
      f = f.replace('#include <map_fragment>', keepMap ? `#include <map_fragment>\n { vec2 ts=vec2(textureSize(map,0)); vec2 g=fwidth(vMapUv*ts); diffuseColor.a*=1.+.22*max(0.,log2(max(g.x,g.y))); }` : '');
      const main = HEAD + body + '\ndiffuseColor.rgb=sAlb;\n'; f = f.replace('#include <alphahash_fragment>', '#include <alphahash_fragment>\n' + (body === 'FACADE' ? sub(FACADE) : main));
      f = f.replace('#include <roughnessmap_fragment>', 'float roughnessFactor = sRough;').replace('#include <metalnessmap_fragment>', 'float metalnessFactor = sMetal;');
      f = f.replace('#include <normal_fragment_maps>', 'normal = normalize( ( viewMatrix * vec4( sN, 0.0 ) ).xyz );');
      f = f.replace('#include <aomap_fragment>', '{ reflectedLight.indirectDiffuse *= sAO; float nv=saturate(dot(geometryNormal,geometryViewDir)); reflectedLight.indirectSpecular *= computeSpecularOcclusion(nv,sAO,material.roughness); reflectedLight.directDiffuse *= mix(1.,sAO,.35); }');
      sh.vertexShader = v; sh.fragmentShader = f;
    };
    const key = name + (road ? 'r' : ''); mat.customProgramCacheKey = () => 'gfx-' + key; this.all.push(mat);
    if (coverage) this.cover = (this.cover || []).concat(mat); return mat;
  }
  // with road coordinates (aRoad attribute): gfx.mats.asphalt.withRoad etc.
  makeGround(splat, ox, oz, size) {
    if (!splat) splat = this.white(); splat.wrapS = splat.wrapT = THREE.ClampToEdgeWrapping;
    const u = { gfxSplat: { value: splat }, gfxSplatO: { value: new THREE.Vector3(ox, oz, 1 / size) } };
    const mat = this.surface({ name: 'ground', bias: 'ground', refl: true, uniforms: u, pars: 'uniform sampler2D gfxSplat; uniform vec3 gfxSplatO;', body: sub(`{
      float d=length(vGfxRel); vec2 wob=(vec2(texture(gfxNoise,W.xz*.33).g,texture(gfxNoise,W.xz*.33+.5).g)-.5)*1.6+(vec2(texture(gfxNoise,W.xz*.047).r,texture(gfxNoise,W.xz*.047+.5).r)-.5)*3.; vec4 sp=texture(gfxSplat,(W.xz+wob*smoothstep(400.,60.,d)-gfxSplatO.xy)*gfxSplatO.z); float sm=sp.r+sp.g+sp.b+sp.a; sp=sm>.02?sp/sm:vec4(0.,1.,0.,0.);
      float m1=texture(gfxNoise,W.xz*.0063).r, m2=texture(gfxNoise,W.xz*.029+.13).g, m3=texture(gfxNoise,W.xz*.0017+.4).r;
      Srf g=gfxTap2(\${L_GRASS},W,gfxInvS[\${L_GRASS}]), s=gfxTap2(\${L_SOIL},W,gfxInvS[\${L_SOIL}]); Srf p=gfxTap(\${L_PAVING},gfxUV(vGfxRel.xz,cameraPosition.xz,gfxInvS[\${L_PAVING}]));
      // lawns: green to straw, bare worn spots
      float dry=smoothstep(.44,.66,m1*.55+m2*.45); g.a*=mix(vec3(.92,1.02,.86),vec3(1.42,1.16,.96),dry)*mix(.80,1.18,m3)*1.12; sp.g+=sp.r*smoothstep(.62,.74,m2*.6+m1*.4)*.9;
      Srf f=g; { vec2 c=floor(W.xz/vec2(74.,46.)); float h=fract(sin(dot(c,vec2(12.9898,78.233)))*43758.5453); float rows=sin((h>.5?W.x:W.z)*7.4); rows*=smoothstep(140.,20.,d); vec3 cr=h<.40?vec3(.075,.125,.026):(h<.72?vec3(.27,.215,.095):vec3(.185,.135,.085)); f.a=cr*(.75+.5*g.h)*(1.+.22*rows)*mix(.8,1.2,m2); f.h=clamp(g.h+.15*rows,0.,1.); vec2 e=abs(fract(W.xz/vec2(74.,46.))-.5); float bund=smoothstep(.482,.492,max(e.x,e.y)); f.a=mix(f.a,vec3(.16,.13,.07),bund); }
      // height-aware blend
      vec4 hh=vec4(g.h+.10,s.h*.8,p.h+.05,f.h+.08)+sp*1.9; hh*=step(.004,sp); float mx=max(max(hh.x,hh.y),max(hh.z,hh.w))-mix(.28,.9,smoothstep(20.,160.,d)); vec4 k=max(hh-mx,0.); k/=dot(k,vec4(1.))+1e-5;
      sAlb=g.a*k.x+s.a*mix(.85,1.12,m2)*k.y+p.a*mix(.85,1.10,m1)*k.z+f.a*k.w; vec3 tn=g.n*k.x+s.n*k.y+p.n*k.z+g.n*k.w; sRough=g.r*k.x+s.r*k.y+p.r*k.z+.85*k.w; sAO=g.o*k.x+s.o*k.y+p.o*k.z+g.o*k.w; sAO=mix(sAO,1.,.15); sN=normalize(vec3(tn.x,0.,tn.y)+N*max(tn.z,.25)); float h=dot(k,vec4(g.h,s.h,p.h,f.h));
      gfxWetten(sAlb,sRough,sN,N,W,mix(.55,.75,k.y),h-.5*(k.x+k.w),sPud); sRough=mix(sRough,max(sRough,.45),(k.x+k.w)*(1.-sPud)); sReflMask=max(sPud,gWet*.45*k.z); }`) });
    mat.userData.splat = u; mat.dispose_ = mat.dispose; return mat;
  }
  makeBuilding() {
    if (this._bld) return this._bld; const mat = this.surface({ name: 'building', body: 'FACADE', pars: FACADE_PARS, refl: true, defines: { GFX_SPECDIR: '' } }); const base = mat.onBeforeCompile;
    mat.onBeforeCompile = (sh, r) => { base(sh, r); sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 aFacade; attribute vec2 aInfo; varying vec4 vFac; flat varying vec2 vInf; flat varying vec2 vFs;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvFac=aFacade; vInf=aInfo; vFs=aFacade.zw;'); };
    return this._bld = mat;
  }
  car({ name, std, body, pars = '', glass }) {
    const phys = std.clearcoat !== undefined; const mat = phys ? new THREE.MeshPhysicalMaterial(std) : new THREE.MeshStandardMaterial(std); mat.name = name; mat.userData.gfx = true;
    mat.defines = { ...mat.defines, GFX_RADIANCE: 'radiance = gfxProbeS( radiance, geometryNormal, geometryViewDir, material.roughness );' + (phys ? ' clearcoatRadiance = gfxProbeS( clearcoatRadiance, geometryClearcoatNormal, geometryViewDir, material.clearcoatRoughness );' : '') }; if (glass) mat.premultipliedAlpha = true;
    mat.onBeforeCompile = (sh) => {
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vObj, vObjN;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvObj=position; vObjN=objectNormal;');
      let f = sh.fragmentShader.replace('#include <clipping_planes_pars_fragment>', '#include <clipping_planes_pars_fragment>\n' + PROBE + pars);
      f = f.replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n{ vec3 N0=normalize(vObjN); vec3 nv0=normalize(vNormal); vec3 V0=normalize(normalize(vViewPosition)*normalMatrix); vec3 cN=N0; ' + (body || '') + ' vec3 dN=cN-N0; if(dot(dN,dN)>1e-9) normal=normalize(normal+normalMatrix*dN); }');
      if (glass) f = f.replace('#include <opaque_fragment>', '{ float s=dot(totalSpecular,vec3(.33)); outgoingLight=totalDiffuse*diffuseColor.a+totalSpecular; float nv=saturate(dot(normal,normalize(vViewPosition))); diffuseColor.a=clamp(diffuseColor.a+.6*pow(1.-nv,5.),0.,1.); }\n#include <opaque_fragment>').replace('#include <premultiplied_alpha_fragment>', '');
      sh.fragmentShader = f;
    }; mat.customProgramCacheKey = () => 'gfxcar-' + name; this.all.push(mat); return mat;
  }
  // three-layer paint: coloured base with metallic flake under a clear coat; works for solid colours too (flake is subtle)
  carPaint(color = 0xd6dbe0, { flake = 0.55, metalness = 0.42, roughness = 0.40 } = {}) {
    const m = this.car({ name: 'paint', std: { color, roughness, metalness, clearcoat: 1, clearcoatRoughness: 0.02 }, pars: 'uniform float gfxFlake;', body: `{ float px=length(fwidth(vObj)); float S=clamp(.72/max(px,1e-5),40.,1700.); float l=log2(S), f0=exp2(floor(l)), k=fract(l); vec3 a=floor(vObj*f0), b=floor(vObj*f0*2.); vec3 ra=vec3(gh13(a),gh13(a+17.3),gh13(a+41.7))-.5, rb=vec3(gh13(b),gh13(b+17.3),gh13(b+41.7))-.5; vec3 fl=mix(ra,rb,k)*gfxFlake; normal=normalize(normal+normalMatrix*fl*(.26*smoothstep(.006,.0006,px)+.012)); float sp=mix(ra.x,rb.x,k); diffuseColor.rgb*=1.+sp*(.05+.20*smoothstep(.006,.0006,px))*gfxFlake; float fr=pow(1.-saturate(dot(nv0,normalize(vViewPosition))),2.); diffuseColor.rgb*=mix(1.,.80,fr); }` });
    const b = m.onBeforeCompile; m.userData.flake = { value: flake }; m.onBeforeCompile = (sh) => { b(sh); sh.uniforms.gfxFlake = m.userData.flake; }; return m;
  }
}
