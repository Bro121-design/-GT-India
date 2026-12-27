// Procedural PBR texture sets, baked on the GPU into two texture arrays shared by all world materials:
//   gfxTexA: albedo.rgb (sRGB) + height,   gfxTexB: normal.xy, roughness, ambient occlusion
// getPBR(name) also gives stand-alone 2D textures. assets/tex/index.json (if present) replaces single layers.
import * as THREE from 'three';
import { NOISE } from './noise.js';
import { shared, TEX } from './globals.js';

// name, tile size in metres, height range in metres (stored 0..1 in alpha), GLSL body filling alb (linear), h (metres, 0..range), r, c (extra cavity 0..1)
const S = [];
const add = (name, scale, range, glsl) => S.push({ name, scale, range, glsl });

add('asphalt', 2.56, 0.006, `
  vec2 w1 = uv + 0.002*vec2(fbm(uv,40,2,3),fbm(uv,40,2,4));
  vec4 a = worley(w1, ivec2(150), .95, 11), b = worley(w1, ivec2(330), 1., 12);
  float big = smoothstep(.52,.30,a.x)*step(.34,a.z), sml = smoothstep(.55,.25,b.x);
  float bind = fbm(uv,64,4,5)*.5+.5, wear = smoothstep(.1,.75,fbm(uv,5,4,8)*.5+.5);
  h = .0022 + big*(.0016+.0012*fract(a.z*7.)) + sml*.0009 + bind*.0008;
  vec3 tar = vec3(.052,.052,.054)*(.75+.5*bind);
  float t = fract(a.z*13.7), t2 = fract(b.z*9.1);
  vec3 stoneA = mix(vec3(.17,.165,.158), vec3(.30,.285,.262), t); stoneA = mix(stoneA, vec3(.25,.20,.16), step(.86,t));
  vec3 stoneB = mix(vec3(.10,.10,.10), vec3(.21,.20,.19), t2);
  alb = mix(tar, stoneB, sml*(.45+.35*wear)); alb = mix(alb, stoneA, big*(.40+.45*wear));
  alb *= .92+.16*(fbm(uv,9,3,21)*.5+.5);
  r = mix(.90,.72,big*(.4+.6*wear)); r = mix(r,.95,(1.-sml)*(1.-big)*.5);
`);
// masks, not colours: r = cracks, g = tone (0.5 neutral), b = oil and tyre marks
add('roaddetail', 10.24, 0.02, `
  vec2 q = uv + .034*vec2(fbm(uv,5,6,31),fbm(uv,5,6,32)) + .0020*vec2(fbm(uv,60,2,33),fbm(uv,60,2,34));
  vec4 c1 = worley(q, ivec2(3,4), .95, 41); vec4 c2 = worley(q, ivec2(34), 1., 42);
  float m1 = smoothstep(-.05,.35,fbm(uv,3,2,43)), m2 = smoothstep(.42,.62,fbm(uv,2,3,44));
  float wd = .0014+.0040*(fbm(uv,20,2,45)*.5+.5);
  float k1 = (1.-smoothstep(wd*.5,wd*1.6,c1.w))*m1, k2 = (1.-smoothstep(.05,.14,c2.w))*m2;
  k1*=smoothstep(.30,.55,fbm(uv,14,3,39)*.5+.62); float crack = max(k1*.85,k2*.8);
  float tone = .5+.20*fbm(uv,3,4,46);
  float seal = 0.;
  for(int i=0;i<4;i++){ vec3 hh=h23(ivec2(i,7),47), h2=h23(ivec2(i,8),48); if(h2.z<.35) continue; vec2 ctr=hh.xy, sz=vec2(.05+.10*hh.z,.04+.08*h2.x);
    vec2 d=abs(fract(uv-ctr+.5)-.5)-sz+.002*fbm(uv,40,2,49); float dd=max(d.x,d.y); float in1=smoothstep(.002,-.002,dd); tone=mix(tone,.5+(h2.y>.5?-.24:.14)+.06*fbm(uv,30,3,50),in1); seal=max(seal,smoothstep(.0035,.001,abs(dd))); crack*=1.-in1*.9; }
  float oil=0.;
  for(int i=0;i<26;i++){ vec3 hh=h23(ivec2(i,3),51); float rr=.0018+.010*hh.z*hh.z*hh.z; vec2 d=fract(uv-hh.xy+.5)-.5; d*=vec2(1.,.6); float n=fbm(uv,50,3,52)*.35; oil=max(oil,smoothstep(1.15,.3,length(d)/rr+n)*(.35+.65*fract(hh.z*7.))); }
  float st=smoothstep(.25,.75,fbm(vec2(uv.x,uv.y),ivec2(26,2),4,53)); oil=max(oil,st*.30*smoothstep(-.1,.4,fbm(uv,2,2,54)));
  alb = vec3(crack, tone-.10*seal, max(oil,seal*.7));
  h = .012 - .008*crack + .0015*seal + .001*fbm(uv,14,3,55); r = .85;
`);
// board-marked raw concrete (beton brut): 15 cm planks with grain, lipping, blow holes, shutter lines
add('concrete', 4.8, 0.012, `
  float rows=32.; float row=floor(uv.y*rows), fy=fract(uv.y*rows); int ir=int(row);
  float off=h21(ivec2(ir,1),61); float len=2.; float xb=(uv.x+off)*len; int ib=int(floor(xb))-int(len)*int(floor(floor(xb)/len)); float fx=fract(xb);
  vec3 b=h23(ivec2(ir,ib),62);
  float grain=fbm(uv+vec2(0.,b.x),ivec2(5,190),4,63), grain2=fbm(uv,ivec2(12,420),2,64);
  float knot=0.; { vec4 k=worley(uv+vec2(b.y,0.),ivec2(10,32),.7,65); knot=smoothstep(.16,.05,k.x)*step(.86,k.z); }
  float edge=min(fy,1.-fy)/rows*4.8, joint=smoothstep(.006,.0015,edge), jx=smoothstep(.005,.0012,min(fx,1.-fx)/len*4.8);
  float pour=min(fract(uv.y*4.),1.-fract(uv.y*4.))/4.*4.8, pl=smoothstep(.012,.004,pour);
  vec4 hole=worley(uv,ivec2(70),1.,66); float bh=smoothstep(.23,.10,hole.x)*step(.80,hole.z);
  vec2 tg=fract(uv*vec2(4.))-.5; float tie=smoothstep(.020,.014,length(tg)*1.2);
  float mott=fbm(uv,4,5,67);
  h=.007+(b.z-.5)*.0032+grain*.0011+grain2*.0005-.0012*bh*2.-joint*.0022-jx*.0015+pl*.0018-tie*.006+.0008*knot;
  alb=vec3(.395,.380,.352)*(1.+.16*(b.x-.5)+.10*grain+.12*mott); alb=mix(alb,alb*vec3(1.04,.99,.90),smoothstep(.0,.6,mott));
  float drip=smoothstep(.15,.7,fbm(uv,ivec2(46,3),4,68)*.5+.5*fbm(uv,ivec2(9,2),2,69)+.2); alb*=1.-.26*drip;
  alb*=1.-.42*joint-.25*jx-.5*bh-.35*tie; alb*=1.-.12*pl; r=.86+.08*grain-.05*mott;
`);
// exposed red brick, English-garden-ish running bond, 230 x 75 mm with raked joints
add('brick', 1.92, 0.014, `
  float rows=24.; float row=floor(uv.y*rows), fy=fract(uv.y*rows); int ir=int(row); bool head=(ir%6)==5;
  float cols=head?16.:8.; float x=uv.x*cols+(((ir&1)==1)?.5:0.)+(head?.25:0.); int ic=int(floor(x)); ic=ic-int(cols)*int(floor(float(ic)/cols)); float fx=fract(x);
  vec3 b=h23(ivec2(ic,ir),71), b2=h23(ivec2(ic,ir),72);
  vec2 sz=vec2(1.92/cols,1.92/rows); vec2 wob=.0014*vec2(fbm(uv,60,3,73),fbm(uv,60,3,74));
  vec2 d=abs((vec2(fx,fy)-.5)*sz+wob)-(sz*.5-vec2(.0052,.0050)-.0012*b2.xy); float sd=length(max(d+.004,0.))+min(max(d.x,d.y)+.004,0.)-.004;
  float br=smoothstep(.0012,-.0018,sd), gr=fbm(uv,90,3,75), pit=smoothstep(.22,.08,worley(uv,ivec2(110),1.,76).x);
  h=mix(.0035+.0012*fbm(uv,120,3,77), .0105+.0016*(b.x-.5)+.0010*gr-.0016*pit, br);
  vec3 c=mix(vec3(.36,.118,.062),vec3(.27,.082,.050),b.x); c=mix(c,vec3(.42,.175,.095),step(.80,b.y)); c=mix(c,vec3(.165,.062,.050),step(.92,b.z));
  c*=.88+.26*b2.z+.13*gr; c=mix(c,c*.72,pit*.6); c=mix(c,vec3(.50,.43,.36),smoothstep(.45,.95,fbm(uv,6,4,78))*.16);
  vec3 mo=vec3(.36,.335,.295)*(.85+.25*fbm(uv,80,3,79)); alb=mix(mo,c,br); r=mix(.95,.84,br);
`);
// painted cement plaster, neutral so that styles tint it
add('plaster', 3.2, 0.006, `
  float a=fbm(uv,5,5,81), t=fbm(uv,ivec2(20,30),4,82), f=fbm(uv,170,3,83);
  vec2 q=uv+.02*vec2(fbm(uv,5,4,84),fbm(uv,5,4,85)); float ck=(1.-smoothstep(.002,.007,worley(q,ivec2(4),.9,86).w))*smoothstep(.15,.5,fbm(uv,3,2,87));
  float fl=smoothstep(.55,.62,fbm(uv,9,5,88));
  h=.0035+.0007*a+.0006*t+.00035*f-.0010*ck-.0009*fl;
  alb=vec3(.80,.79,.765)*(1.+.045*a+.035*t+.02*f); alb*=1.-.35*ck; alb=mix(alb,vec3(.56,.54,.50),fl*.55); r=.80+.06*t-.04*fl;
`);
// 200 x 100 mm interlocking pavers, mostly grey with some red
add('paving', 2.4, 0.012, `
  float rows=24.; float row=floor(uv.y*rows), fy=fract(uv.y*rows); int ir=int(row); float cols=12.; float x=uv.x*cols+(((ir&1)==1)?.5:0.); int ic=int(floor(x)); ic=ic-12*int(floor(float(ic)/12.)); float fx=fract(x);
  vec3 b=h23(ivec2(ic,ir),91), b2=h23(ivec2(ic,ir),92); vec2 sz=vec2(.2,.1); vec2 loc=(vec2(fx,fy)-.5)*sz;
  vec2 d=abs(loc+.0007*vec2(fbm(uv,70,2,93),fbm(uv,70,2,94)))-(sz*.5-.0022); float sd=length(max(d+.006,0.))+min(max(d.x,d.y)+.006,0.)-.006;
  float br=smoothstep(.0008,-.0045,sd), g=fbm(uv,130,3,95); vec4 ag=worley(uv,ivec2(260),1.,96);
  h=.002+br*.0070+(b.x-.5)*.0016+dot(loc,(b2.xy-.5))*.05*br+.0005*g;
  vec3 c=mix(vec3(.30,.292,.275),vec3(.235,.228,.215),b.x); c=mix(c,vec3(.30,.135,.095),step(.84,b.y));
  c*=.90+.22*b.z+.10*g; c=mix(c,vec3(.40,.38,.34),smoothstep(.3,.1,ag.x)*.35*step(.5,ag.z));
  float dirt=smoothstep(.0,.8,fbm(uv,4,4,97)*.5+.5); c=mix(c,vec3(.20,.165,.12),.35*dirt);
  alb=mix(mix(vec3(.115,.098,.072),vec3(.075,.095,.035),smoothstep(.2,.6,fbm(uv,6,3,98))),c,smoothstep(.1,.7,br)); r=mix(.97,.82,br);
`);
add('kerb', 1.6, 0.008, `
  float a=fbm(uv,6,5,101), f=fbm(uv,140,3,102); vec4 p=worley(uv,ivec2(46),1.,103); float bh=smoothstep(.24,.08,p.x)*step(.72,p.z);
  float chip=smoothstep(.42,.55,fbm(uv,7,4,104)); vec4 ag=worley(uv,ivec2(120),1.,105);
  h=.005+.0007*a+.0005*f-.0022*bh-.0020*chip*(.6+.6*ag.x);
  alb=vec3(.40,.385,.355)*(1.+.12*a+.08*f); alb*=1.-.45*bh; alb=mix(alb,mix(vec3(.30,.28,.25),vec3(.44,.40,.34),ag.z),chip*.7);
  alb*=1.-.22*smoothstep(.1,.7,fbm(uv,ivec2(18,4),4,106)); r=.86+.05*a;
`);
// lawn seen from above: seven layers of random blades, the highest wins
add('grass', 2.0, 0.05, `
  h=.004+.006*(fbm(uv,20,3,111)*.5+.5); alb=vec3(.045,.036,.020)*(1.+.4*fbm(uv,60,3,112)); float cl=fbm(uv,6,4,113)*.5+.5, dry=smoothstep(.40,.80,fbm(uv,4,3,114)*.5+.5);
  for(int l=0;l<7;l++){ float N=l<3?38.:52.; vec2 p=uv*N; ivec2 i=ivec2(floor(p)); vec2 f=p-vec2(i);
    for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ ivec2 o=ivec2(x,y); vec3 q=h23(wrap(i+o,ivec2(int(N))),120+l), q2=h23(wrap(i+o,ivec2(int(N))),140+l);
      vec2 v=f-vec2(o)-q.xy; float an=q.z*6.2831853; vec2 dr=vec2(cos(an),sin(an)); float len=.55+.75*q2.x; float t=dot(v,dr)/len; float bend=(q2.y-.5)*.5; float sd=dot(v,vec2(-dr.y,dr.x))-bend*t*t*len;
      float wd=.075*(1.-t*t)*(.7+.6*q2.z); if(t<0.||t>1.||abs(sd)>wd) continue;
      float hh=.010+.030*sqrt(t)*(.5+.5*q2.x)*(.55+.45*cl)+.0010*float(l);
      if(hh>h){ h=hh-.010*sq(sd/max(wd,.001))*.3; float y2=q2.z; vec3 g=mix(vec3(.060,.108,.020),vec3(.135,.205,.040),t*.7+.3*y2); g=mix(g,vec3(.30,.255,.105),step(.80-.45*dry,q2.y)*.85); alb=g*(.60+.55*t)*(.85+.3*cl); }
    } }
  r=.80;
`);
add('soil', 2.4, 0.03, `
  float a=fbm(uv,5,6,151), b=fbm(uv,40,4,152); vec4 p=worley(uv,ivec2(34),1.,153), g=worley(uv,ivec2(110),1.,154);
  float peb=smoothstep(.36,.12,p.x)*step(.66,p.z), gr=smoothstep(.45,.15,g.x)*step(.4,g.z);
  h=.010+.006*a+.0028*b+.0055*peb+.0016*gr;
  alb=mix(vec3(.205,.150,.098),vec3(.31,.238,.160),a*.5+.5)*(1.+.18*b); alb=mix(alb,mix(vec3(.24,.21,.18),vec3(.40,.36,.31),fract(p.z*17.)),peb*.8); alb=mix(alb,alb*1.22,gr*.5);
  for(int l=0;l<2;l++){ vec2 q=uv*22.; ivec2 i=ivec2(floor(q)); vec2 f=q-vec2(i); for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ ivec2 o=ivec2(x,y); vec3 k=h23(wrap(i+o,ivec2(22)),160+l); if(k.z<.72) continue; vec2 v=f-vec2(o)-k.xy; float an=k.z*91.; v=mat2(cos(an),-sin(an),sin(an),cos(an))*v; float s=length(v*vec2(1.,3.2))-.28; if(s<0.){ alb=mix(vec3(.24,.155,.065),vec3(.34,.25,.10),k.x)*(1.-.35*smoothstep(.02,.0,abs(v.y))); h+=.0035; } } }
  r=.94;
`);
add('bark', 1.2, 0.03, `
  vec2 q=uv+vec2(.03*fbm(uv,ivec2(6,4),3,171),0.); float rd=ridged(q,ivec2(11,3),4,172); vec4 c=worley(q+.01*vec2(fbm(uv,20,3,173)),ivec2(15,5),.9,174);
  float pl=smoothstep(.02,.22,c.w); float f=fbm(uv,ivec2(60,24),4,175);
  h=.004+.016*pl*(.6+.4*rd)+.0028*f; alb=mix(vec3(.075,.058,.042),mix(vec3(.225,.180,.138),vec3(.30,.262,.215),c.z),pl)*(1.+.28*f); alb=mix(alb,vec3(.17,.185,.10),smoothstep(.35,.7,fbm(uv,4,4,176))*.35); r=.93;
`);
// roof terrace: lime-washed brick-bat screed, weathered with moss and stains
add('terrace', 3.2, 0.008, `
  float a=fbm(uv,4,6,181), f=fbm(uv,120,3,182); vec2 g=abs(fract(uv*4.)-.5); float j=smoothstep(.488,.497,max(g.x,g.y));
  h=.005+.0010*a+.0005*f-.0022*j; alb=vec3(.40,.375,.335)*(1.+.22*a+.08*f); alb=mix(alb,vec3(.145,.135,.115),smoothstep(.10,.65,fbm(uv,7,5,183))*.62); alb*=1.-.35*j; alb=mix(alb,vec3(.34,.21,.155),smoothstep(.2,.6,fbm(uv,3,4,184))*.30); r=.90;
`);

export const LAYERS = Object.fromEntries(S.map((s, i) => [s.name, i]));
export const SURF = Object.fromEntries(S.map(s => [s.name, s]));
export const ALIAS = { ground: 'grass', sidewalk: 'paving', roof: 'terrace', buildingPlaster: 'plaster', buildingConcrete: 'concrete', buildingBrick: 'brick', marking: 'asphalt' };

const VS = 'out vec2 vUv; void main(){ vUv=position.xy*0.5+0.5; gl_Position=vec4(position.xy,0.,1.); }';
const fsMat = (fs, uniforms = {}, defines = {}) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: VS, fragmentShader: fs, uniforms, defines, depthTest: false, depthWrite: false, toneMapped: false, fog: false });

export class FSQuad {
  constructor(renderer) {
    this.r = renderer; this.cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.mesh = new THREE.Mesh(g, null); this.mesh.frustumCulled = false; this.mesh.matrixAutoUpdate = false;
  }
  draw(mat, target, layer = 0) {
    const r = this.r, ac = r.autoClear; r.autoClear = false;
    r.setRenderTarget(target, layer); this.mesh.material = mat; r.render(this.mesh, this.cam); r.autoClear = ac;
  }
}

export class TextureLab {
  constructor(renderer, size, aniso) {
    this.r = renderer; this.size = size; this.aniso = aniso; this.quad = new FSQuad(renderer);
    const gl = renderer.getContext(); this.float = !!gl.getExtension('EXT_color_buffer_float');
    const opt = { depthBuffer: false, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false, anisotropy: aniso, type: THREE.UnsignedByteType, format: THREE.RGBAFormat };
    this.rtA = new THREE.WebGLArrayRenderTarget(size, size, S.length, { ...opt, colorSpace: THREE.SRGBColorSpace });
    this.rtB = new THREE.WebGLArrayRenderTarget(size, size, S.length, opt);
    for (const t of [this.rtA.texture, this.rtB.texture]) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = aniso; }
    this.rtA.texture.colorSpace = THREE.SRGBColorSpace;
    this.opt = opt; this.cache = {};
    TEX.gfxTexA = { value: shared(this.rtA.texture) }; TEX.gfxTexB = { value: shared(this.rtB.texture) };
    this.noiseRT = new THREE.WebGLRenderTarget(256, 256, { ...opt, generateMipmaps: true, anisotropy: 1 });
    TEX.gfxNoise = { value: shared(this.noiseRT.texture) };
    this.leafRT = null;
  }
  tmpTarget() {
    if (!this.tmp) this.tmp = new THREE.WebGLRenderTarget(this.size, this.size, { count: 2, depthBuffer: false, type: this.float ? THREE.FloatType : THREE.HalfFloatType, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter, wrapS: THREE.RepeatWrapping, wrapT: THREE.RepeatWrapping });
    return this.tmp;
  }
  surfMat(s) {
    return fsMat(`precision highp float; precision highp int; in vec2 vUv; layout(location=0) out vec4 o0; layout(location=1) out vec4 o1;
      ${NOISE}
      void main(){ vec2 uv=vUv; vec3 alb=vec3(.5); float h=0., r=.8; { ${s.glsl} }
      o0=vec4(clamp(alb,0.,1.),clamp(r,.03,1.)); o1=vec4(h,0.,0.,1.); }`);
  }
  resolve(s, target, which, layer) {
    // which 0: albedo + height, 1: normal + rough + ao, 2: ORM (separate set)
    const t = this.tmpTarget();
    if (!this.resMat) this.resMat = fsMat(`precision highp float; uniform sampler2D t0,t1; uniform float res,scale,range; uniform int which; in vec2 vUv; out vec4 o;
      float H(ivec2 p){ int n=int(res); p=ivec2((p.x+n)%n,(p.y+n)%n); return texelFetch(t1,p,0).r; }
      void main(){ ivec2 p=ivec2(gl_FragCoord.xy); vec4 a=texelFetch(t0,p,0); float h=H(p);
        if(which==0){ o=vec4(a.rgb,clamp(h/range,0.,1.)); return; }
        float px=scale/res;
        float dx=(H(p+ivec2(1,0))-H(p-ivec2(1,0)))*2.+(H(p+ivec2(1,1))-H(p+ivec2(-1,1)))+(H(p+ivec2(1,-1))-H(p+ivec2(-1,-1)));
        float dy=(H(p+ivec2(0,1))-H(p-ivec2(0,1)))*2.+(H(p+ivec2(1,1))-H(p+ivec2(1,-1)))+(H(p+ivec2(-1,1))-H(p+ivec2(-1,-1)));
        vec3 n=normalize(vec3(-dx/(8.*px),-dy/(8.*px),1.));
        float oc=0.,w=0.; for(int k=0;k<24;k++){ float an=float(k)*2.39996; float rd=1.5+float(k)*.9; vec2 d=vec2(cos(an),sin(an))*rd; float dh=H(p+ivec2(round(d)))-h; oc+=clamp(dh/(rd*px),0.,1.2); w+=1.; }
        float ao=clamp(1.-1.35*oc/w,.15,1.);
        if(which==1) o=vec4(n.xy*.5+.5,a.a,ao); else if(which==2) o=vec4(ao,a.a,0.,1.); else o=vec4(n*.5+.5,1.); }`,
      { t0: { value: null }, t1: { value: null }, res: { value: this.size }, scale: { value: 1 }, range: { value: 1 }, which: { value: 0 } });
    const u = this.resMat.uniforms; u.t0.value = t.textures[0]; u.t1.value = t.textures[1]; u.scale.value = s.scale; u.range.value = s.range; u.which.value = which;
    this.quad.draw(this.resMat, target, layer);
  }
  // bake every layer, one per call to step so that a loading bar can move
  *bake() {
    const noise = fsMat(`precision highp float; precision highp int; in vec2 vUv; out vec4 o; ${NOISE}
      void main(){ vec2 uv=vUv; vec4 w=worley(uv,ivec2(9),1.,205); o=vec4(fbm(uv,4,6,201)*.5+.5, fbm(uv,8,5,202)*.5+.5, vnoise(uv*64.,ivec2(64),203), clamp(w.x,0.,1.)); }`);
    this.quad.draw(noise, this.noiseRT); this.mip(this.noiseRT); noise.dispose(); yield 'noise';
    for (let i = 0; i < S.length; i++) {
      const m = this.surfMat(S[i]); this.quad.draw(m, this.tmpTarget()); m.dispose();
      this.resolve(S[i], this.rtA, 0, i); this.resolve(S[i], this.rtB, 1, i); yield S[i].name;
    }
    this.mip(this.rtA); this.mip(this.rtB); this.r.setRenderTarget(null);
  }
  mip(rt) {
    const gl = this.r.getContext(), p = this.r.properties.get(rt.texture), arr = rt.isWebGLArrayRenderTarget; const tt = arr ? gl.TEXTURE_2D_ARRAY : gl.TEXTURE_2D;
    this.r.state.bindTexture(tt, p.__webglTexture);
    gl.texParameteri(tt, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.generateMipmap(tt); this.r.state.unbindTexture();
  }
  // stand-alone 2D set for meshes with ordinary UVs (1 UV unit = scale metres)
  getPBR(name) {
    const key = LAYERS[name] !== undefined ? name : ALIAS[name]; const s = SURF[key]; if (!s) return null;
    if (this.cache[key]) return this.cache[key];
    const o = { ...this.opt, generateMipmaps: false }; const mk = (cs) => { const t = new THREE.WebGLRenderTarget(this.size, this.size, { ...o, colorSpace: cs }); return t; };
    const a = mk(THREE.SRGBColorSpace), n = mk(THREE.NoColorSpace), m = mk(THREE.NoColorSpace);
    const mat = this.surfMat(s); this.quad.draw(mat, this.tmpTarget()); mat.dispose();
    this.resolve(s, a, 0, 0); this.resolve(s, n, 3, 0); this.resolve(s, m, 2, 0); [a, n, m].forEach(t => this.mip(t)); this.r.setRenderTarget(null);
    return this.cache[key] = { map: a.texture, normalMap: n.texture, ormMap: m.texture, scale: s.scale };
  }
  // leaf cluster with alpha: rgb + coverage, plus normal/thickness
  leaves() {
    if (this.leafRT) return this.leafRT;
    const sz = Math.min(1024, this.size); const o = { ...this.opt, wrapS: THREE.ClampToEdgeWrapping, wrapT: THREE.ClampToEdgeWrapping, generateMipmaps: true, count: 1 };
    const body = (which) => fsMat(`precision highp float; precision highp int; in vec2 vUv; out vec4 o; ${NOISE}
      void main(){ vec2 p=vUv*2.-1.; float A=0.; vec3 C=vec3(.055,.085,.022); vec3 N=vec3(0.,0.,1.); float best=-9.;
        for(int i=0;i<96;i++){ vec3 h=h23(ivec2(i,1),301), k=h23(ivec2(i,2),302); float an=h.x*6.2831853, rad=sqrt(h.y)*.74; vec2 c=vec2(cos(an),sin(an))*rad;
          float dir=an+(k.x-.5)*2.2; vec2 d=vec2(cos(dir),sin(dir)); vec2 v=p-c; float L=.17+.10*k.y; float t=dot(v,d)/L; float s=dot(v,vec2(-d.y,d.x))/L; s-=(k.z-.5)*.35*t*t;
          if(t<-.05||t>1.) continue; float w=.30*pow(clamp(t,0.,1.),.55)*pow(clamp(1.-t,0.,1.),.75)*1.5; float e=w-abs(s); if(e<0.) continue; float z=k.z+h.z*.3;
          if(z>best){ best=z; A=1.; float mid=smoothstep(.028,.0,abs(s)), vein=smoothstep(.75,1.,abs(sin((t*1.3-abs(s)*1.6)*26.)))*.5; vec3 g=mix(vec3(.050,.098,.018),vec3(.125,.190,.038),k.x*.75+.25*t); g=mix(g,vec3(.27,.24,.06),step(.93,h.z)*.7);
            C=g*(1.+.45*mid+.12*vein)*(.70+.4*z); vec2 tl=(h.xy-.5)*.9; N=normalize(vec3(tl+vec2(-d.y,d.x)*s*1.6,1.)); } }
        { float tw=1.; for(int j=0;j<5;j++){ float an=float(j)*1.2566+.3; vec2 d=vec2(cos(an),sin(an)); float t=dot(p,d), s=abs(dot(p,vec2(-d.y,d.x))+.05*sin(t*7.+float(j))); if(t>0.&&t<.72&&s<.010*(1.2-t)&&best<.6){ A=1.; C=vec3(.10,.075,.045);} } }
        ${which ? 'o=vec4(N*.5+.5,A);' : 'o=vec4(C,A);'} }`);
    const a = new THREE.WebGLRenderTarget(sz, sz, { ...o, colorSpace: THREE.SRGBColorSpace }), n = new THREE.WebGLRenderTarget(sz, sz, o);
    let m = body(0); this.quad.draw(m, a); m.dispose(); m = body(1); this.quad.draw(m, n); m.dispose(); this.mip(a); this.mip(n); this.r.setRenderTarget(null);
    return this.leafRT = { map: a.texture, normalMap: n.texture };
  }
  // scanned layers (Poly Haven, CC0; built by tools/gfx/build_textures.py) take the place of the generated ones. A file that fails to load leaves its generated layer in use.
  // index.json: { layer: { map, normalMap, ormMap (ao, roughness, height), scale } }, names without the size suffix, optional "hdri"
  async loadOverrides(base) {
    let j; try { const r = await fetch(base + 'index.json'); if (!r.ok) return null; j = await r.json(); } catch { return null; }
    const TL = new THREE.TextureLoader(), suf = (this.size > 512 ? '_1k' : '') + '.webp'; const load = (f, cs) => TL.loadAsync(base + f + suf).then(t => { t.colorSpace = cs; t.generateMipmaps = false; t.minFilter = THREE.LinearFilter; return t; });
    const m = fsMat(`precision highp float; uniform sampler2D a,n,m; uniform int which; in vec2 vUv; out vec4 o; void main(){ vec3 q=texture(m,vUv).rgb; o=which==0?vec4(texture(a,vUv).rgb,q.b):vec4(texture(n,vUv).xy,q.g,q.r); }`, { a: { value: null }, n: { value: null }, m: { value: null }, which: { value: 0 } }), u = m.uniforms;
    await Promise.all(Object.entries(j).map(async ([key, f]) => {
      if (LAYERS[key] === undefined || !f.map) return;
      try {
        const t = await Promise.all([load(f.map, THREE.SRGBColorSpace), load(f.normalMap, THREE.NoColorSpace), load(f.ormMap, THREE.NoColorSpace)]);
        u.a.value = t[0]; u.n.value = t[1]; u.m.value = t[2]; u.which.value = 0; this.quad.draw(m, this.rtA, LAYERS[key]); u.which.value = 1; this.quad.draw(m, this.rtB, LAYERS[key]);
        SURF[key].scale = f.scale || SURF[key].scale; (this.scanned ||= []).push(key); for (const x of t) x.dispose();
      } catch (e) { console.warn('gfx: scanned layer not loaded:', key); }
    }));
    m.dispose(); this.mip(this.rtA); this.mip(this.rtB); this.r.setRenderTarget(null);
    return j;
  }
}
export { fsMat };
