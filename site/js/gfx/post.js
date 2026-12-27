// Post chain (medium and up): AO + volumetric shafts in ONE half-res pass, joint bilateral blur, bloom pyramid,
// one full-res resolve (motion blur + AO + shafts + bloom + tone curve + grade + vignette) and FXAA.
import * as THREE from 'three';
import { fsMat } from './textures.js';
import { G, L, GN, TEX, COMMON, SKYUV, FOG_GLSL, TONEMAP, I } from './globals.js';

const RECON = /* glsl */`
uniform highp sampler2D tDepth; uniform vec4 proj; uniform vec2 nf; uniform mat3 camRot; // proj = 1/P00, 1/P11, P20, P21
float linZ(float d){ return nf.x*nf.y/(nf.y-d*(nf.y-nf.x)); }
vec3 viewPos(vec2 uv,float z){ return vec3(((uv*2.-1.)+proj.zw)*proj.xy*z,-z); }
float IGN(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(0.06711056,0.00583715)))); }
`;
const GLOB = COMMON.replace('#define gCam cameraPosition', '') + `uniform highp sampler2D gfxSkyTex;\n${SKYUV}${FOG_GLSL.replaceAll('cameraPosition', 'camPos')}`;

export class Post {
  constructor(renderer, quad) {
    this.r = renderer; this.q = quad; const hf = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false }; this.hf = hf;
    this.w = this.h = 0; this.samples = -1; this.bloom = []; this.dbg = 0;
    this.aoA = new THREE.WebGLRenderTarget(4, 4, { ...hf, minFilter: THREE.NearestFilter, magFilter: THREE.NearestFilter }); this.aoB = new THREE.WebGLRenderTarget(4, 4, hf);
    this.ldr = new THREE.WebGLRenderTarget(4, 4, { ...hf, type: THREE.UnsignedByteType });
    this.u = { tDepth: { value: null }, proj: { value: new THREE.Vector4() }, nf: { value: new THREE.Vector2() }, camRot: { value: new THREE.Matrix3() }, camPos: { value: new THREE.Vector3() }, gfxG: { value: G }, gfxSkyTex: TEX.gfxSkyTex, texel: { value: new THREE.Vector2() }, tHDR: { value: null }, tAO: { value: null }, tBloom: { value: null }, tRefl: TEX.gfxRefl,
      reproj: { value: new THREE.Matrix4() }, carInv: { value: new THREE.Matrix4() }, carPrev: { value: new THREE.Matrix4() }, carMin: { value: new THREE.Vector3(-1.05, 0.035, -2.5) }, carMax: { value: new THREE.Vector3(1.05, 1.6, 2.6) }, par: { value: new THREE.Vector4() }, par2: { value: new THREE.Vector4() }, dbg: { value: 0 }, frame: { value: 0 } };
    for (let i = 0; i < 4; i++) this.u['gfxShadow' + i] = TEX['gfxShadow' + i];
    this.prevVP = new THREE.Matrix4(); this.prevCam = new THREE.Vector3(); this.prevCar = new THREE.Matrix4(); this.hasPrev = false; this.car = null;
    this.downM = fsMat(`precision highp float; uniform sampler2D t; uniform vec2 px; uniform float first,cap; in vec2 vUv; out vec4 o;
      vec3 S(vec2 d){ vec3 c=textureLod(t,vUv+d*px,0.).rgb; return c*min(1.,cap/max(max(c.r,c.g),max(c.b,1e-4))); } float K(vec3 c){ return 1./(1.+.35*max(c.r,max(c.g,c.b))); }
      void main(){ vec3 e=S(vec2(0.)); vec3 a=S(vec2(-1.,-1.)),b=S(vec2(1.,-1.)),c=S(vec2(-1.,1.)),d=S(vec2(1.,1.)); vec3 f=S(vec2(-2.,0.)),g=S(vec2(2.,0.)),h=S(vec2(0.,-2.)),i=S(vec2(0.,2.));
        if(first>.5){ float wa=K(a),wb=K(b),wc=K(c),wd=K(d),we=K(e)*1.5; o=vec4((a*wa+b*wb+c*wc+d*wd+e*we)/(wa+wb+wc+wd+we),1.); }
        else o=vec4(e*.20+(a+b+c+d)*.14+(f+g+h+i)*.06,1.); }`, { t: { value: null }, px: { value: new THREE.Vector2() }, first: { value: 0 }, cap: { value: 10 } });
    this.upM = fsMat(`precision highp float; uniform sampler2D t,b; uniform vec2 px; uniform float k; in vec2 vUv; out vec4 o; vec3 S(vec2 d){ return textureLod(t,vUv+d*px,0.).rgb; }
      void main(){ vec3 c=S(vec2(0.))*4.+(S(vec2(1.,0.))+S(vec2(-1.,0.))+S(vec2(0.,1.))+S(vec2(0.,-1.)))*2.+S(vec2(1.,1.))+S(vec2(-1.,1.))+S(vec2(1.,-1.))+S(vec2(-1.,-1.)); o=vec4(mix(textureLod(b,vUv,0.).rgb,c/16.,k),1.); }`, { t: { value: null }, b: { value: null }, px: { value: new THREE.Vector2() }, k: { value: 0.6 } });
    this.fxaaM = fsMat(`precision highp float; uniform sampler2D t; uniform vec2 px; in vec2 vUv; out vec4 o;
      float Lm(vec2 u){ vec3 c=textureLod(t,u,0.).rgb; return dot(c,vec3(.299,.587,.114)); }
      void main(){ vec2 u=vUv; vec4 cc=textureLod(t,u,0.); float M=dot(cc.rgb,vec3(.299,.587,.114)); float N=Lm(u+vec2(0.,px.y)),S=Lm(u-vec2(0.,px.y)),E=Lm(u+vec2(px.x,0.)),W=Lm(u-vec2(px.x,0.));
        float mx=max(M,max(max(N,S),max(E,W))),mn=min(M,min(min(N,S),min(E,W))),rg=mx-mn; if(rg<max(.035,mx*.11)){ o=vec4(cc.rgb,1.); return; }
        float NE=Lm(u+px),NW=Lm(u+vec2(-px.x,px.y)),SE=Lm(u+vec2(px.x,-px.y)),SW=Lm(u-px);
        float eh=abs(NW+SW-2.*W)+2.*abs(N+S-2.*M)+abs(NE+SE-2.*E), ev=abs(NW+NE-2.*N)+2.*abs(W+E-2.*M)+abs(SW+SE-2.*S); bool hz=eh>=ev;
        float l1=hz?S:W,l2=hz?N:E; float g1=abs(l1-M),g2=abs(l2-M); float st=hz?px.y:px.x; float la; if(g1>=g2){ st=-st; la=.5*(l1+M); } else la=.5*(l2+M); float gs=max(g1,g2)*.25;
        vec2 cu=u; if(hz) cu.y+=st*.5; else cu.x+=st*.5; vec2 of=hz?vec2(px.x,0.):vec2(0.,px.y); vec2 a=cu-of,b=cu+of; float ea=Lm(a)-la,eb=Lm(b)-la; bool ra=abs(ea)>=gs,rb=abs(eb)>=gs; 
        for(int i=0;i<8;i++){ float k=i<3?1.:(i<6?2.:4.); if(!ra){ a-=of*k; ea=Lm(a)-la; ra=abs(ea)>=gs; } if(!rb){ b+=of*k; eb=Lm(b)-la; rb=abs(eb)>=gs; } if(ra&&rb) break; }
        float da=hz?u.x-a.x:u.y-a.y, db=hz?b.x-u.x:b.y-u.y; bool dl=da<db; float ds=min(da,db),ln=da+db; bool sm=M<la; bool ok=((dl?ea:eb)<0.)!=sm; float off=ok?.5-ds/ln:0.;
        float av=(2.*(N+S+E+W)+NE+NW+SE+SW)/12.; float sb=clamp(abs(av-M)/rg,0.,1.); sb=(-2.*sb+3.)*sb*sb; off=max(off,sb*sb*.55); vec2 fu=u; if(hz) fu.y+=off*st; else fu.x+=off*st; o=vec4(textureLod(t,fu,0.).rgb,1.); }`, { t: { value: null }, px: { value: new THREE.Vector2() } });
  }
  configure(q) {                                             // q: tier description from quality.js
    this.cfg = q; for (const k of ['aoM', 'blurM', 'finM']) if (this[k]) { this[k].dispose(); this[k] = null; } this.w = 0; this.hasPrev = false; if (!q.post) return;
    const nc = q.cascades, u = this.u;
    this.aoM = fsMat(`precision highp float; precision highp sampler2DShadow; in vec2 vUv; out vec4 o; uniform vec3 camPos; ${GLOB} ${RECON} uniform vec2 texel; uniform vec4 par; uniform float frame;
      ${Array.from({ length: nc }, (_, i) => `uniform highp sampler2DShadow gfxShadow${i};`).join('')}
      float vis(vec3 rel){ vec4 p=vec4(rel,1.); vec3 q; ${Array.from({ length: nc }, (_, i) => `q=vec3(dot(gfxG[${9 + i * 3}],p),dot(gfxG[${10 + i * 3}],p),dot(gfxG[${11 + i * 3}],p)); if(max(abs(q.x-.5),abs(q.y-.5))<.49&&q.z<1.) return textureLod(gfxShadow${i},q-vec3(0.,0.,.0002),0.);`).join('\n')} return 1.; }
      vec2 fullSz; vec3 VP(vec2 u){ u=(floor(u*fullSz)+.5)/fullSz; return viewPos(u,linZ(textureLod(tDepth,u,0.).r)); }   // exact full-res texel centres: no banding
      void main(){ fullSz=vec2(textureSize(tDepth,0)); vec2 u=(floor(vUv*fullSz)+.5)/fullSz; float dz=textureLod(tDepth,u,0.).r; float z=linZ(dz); vec3 P=viewPos(u,z); vec2 pc=gl_FragCoord.xy; float mh=.015+z*max(.0045,22./(proj.y*fullSz.y));   // ignore steps as low as the depth bias of road markings
         float ao=1.; ivec2 ip=ivec2(pc)&3; float n4=float((ip.x*5+ip.y*7+((ip.x^ip.y)&1)*3)%16)/16.;
        ${q.ao ? `if(dz<1.&&z<260.){
          vec3 px1=VP(u+vec2(texel.x,0.))-P,px0=P-VP(u-vec2(texel.x,0.)),py1=VP(u+vec2(0.,texel.y))-P,py0=P-VP(u-vec2(0.,texel.y));
          vec3 N=normalize(cross(abs(px1.z)<abs(px0.z)?px1:px0,abs(py1.z)<abs(py0.z)?py1:py0)); vec3 V=normalize(-P);
          float RW=1.9; float rp=min(RW/(z*2.*proj.y),.16); float asp=texel.x/texel.y; float vs=0.;
          for(int s=0;s<${q.aoSlices};s++){ float ph=(float(s)+n4)*3.14159265/${q.aoSlices}.; vec2 om=vec2(cos(ph),sin(ph)); vec3 D=vec3(om,0.); vec3 oD=D-dot(D,V)*V; vec3 ax=cross(D,V); vec3 pN=N-ax*dot(N,ax)/max(dot(ax,ax),1e-5); float ln=length(pN); float sg=sign(dot(oD,pN)); float cn=clamp(dot(pN,V)/max(ln,1e-4),0.,1.); float n=sg*acos(cn); float sn=sin(n);
            float c0=cos(n+1.5707963),c1=cos(n-1.5707963);
            for(int k=0;k<${q.aoSteps};k++){ float t=(float(k)+fract(n4*7.+.35))/${q.aoSteps}.; t=t*t+.012; vec2 off=vec2(om.x*asp,om.y)*rp*t; 
              vec3 a=VP(u+off)-P; float la=length(a); c0=max(c0,mix(-1.,dot(a,V)/max(la,1e-4),clamp(1.3-la/RW,0.,1.)*smoothstep(mh*.4,mh,dot(a,N)))); vec3 b=VP(u-off)-P; float lb=length(b); c1=max(c1,mix(-1.,dot(b,V)/max(lb,1e-4),clamp(1.3-lb/RW,0.,1.)*smoothstep(mh*.4,mh,dot(b,N)))); }
            float h0=-acos(clamp(c1,-1.,1.)),h1=acos(clamp(c0,-1.,1.)); h0=n+max(h0-n,-1.5707963); h1=n+min(h1-n,1.5707963); vs+=ln*.25*((cn+2.*h0*sn-cos(2.*h0-n))+(cn+2.*h1*sn-cos(2.*h1-n))); }
          ao=clamp(vs/${q.aoSlices}.,0.,1.); ao=mix(ao,1.,smoothstep(120.,260.,z)); }` : ''}
        float sh=0.; ${q.shafts ? `if(gfxG[3].y>0.){ vec3 rel=camRot*P; float d=length(rel); vec3 v=rel/d; float D=min(d,170.); float dt=D/${q.shaftSteps}.; float w=0.,acc=0.; float n5=fract(n4+IGN(floor(pc/4.))*.0);
          for(int i=0;i<${q.shaftSteps};i++){ float t=(float(i)+n5)*dt; float y=camPos.y-gfxG[3].x+v.y*t; float dn=gfxG[2].x*exp(-max(y,0.)*gfxG[2].y)+gfxG[2].z*exp(clamp(-y*gfxG[2].w,-20.,3.)); float k=dn*exp(-dn*t); w+=k; acc+=k*(1.-vis(v*t)); }
          sh=acc/max(w,1e-7); }` : ''}
        o=vec4(ao,sh,min(z,6e4),1.); }`, u);
    this.blurM = fsMat(`precision highp float; uniform sampler2D tAO; uniform vec2 texel; in vec2 vUv; out vec4 o; void main(){ ivec2 p=ivec2(gl_FragCoord.xy); ivec2 mx=textureSize(tAO,0)-1; vec3 c=texelFetch(tAO,p,0).xyz; vec2 s=vec2(0.); float w=0.; vec2 g; { float a=texelFetch(tAO,min(p+ivec2(1,0),mx),0).z-c.z,b=c.z-texelFetch(tAO,max(p-ivec2(1,0),ivec2(0)),0).z,d=texelFetch(tAO,min(p+ivec2(0,1),mx),0).z-c.z,e=c.z-texelFetch(tAO,max(p-ivec2(0,1),ivec2(0)),0).z; g=vec2(abs(a)<abs(b)?a:b,abs(d)<abs(e)?d:e); }   // follow the surface slope, or grazing ground keeps its noise rows
        for(int y=-2;y<=1;y++) for(int x=-2;x<=1;x++){ vec3 q=texelFetch(tAO,clamp(p+ivec2(x,y),ivec2(0),mx),0).xyz; float k=exp(-abs(q.z-c.z-dot(g,vec2(x,y)))/(.03*c.z+.02))+1e-3; s+=q.xy*k; w+=k; } o=vec4(s/w,c.z,1.); }`, { tAO: { value: null }, texel: { value: new THREE.Vector2() } });
    const T = q.mbTaps;
    this.finM = fsMat(`precision highp float; in vec2 vUv; out vec4 o; uniform vec3 camPos; ${GLOB} ${RECON} ${TONEMAP}
      uniform sampler2D tHDR,tAO,tBloom,tRefl; uniform vec2 texel; uniform mat4 reproj,carInv,carPrev; uniform vec3 carMin,carMax; uniform vec4 par,par2; uniform float frame; uniform int dbg; // par: exposure, blur, bloom, vignette  par2: ao strength, shaft, grain, sharpen
      vec2 aoAt(vec2 u,float z){ float tl=min(fwidth(z)*2.5,.03*z); // bilateral upsample from half res
        vec2 sz=vec2(textureSize(tAO,0)); vec2 f=u*sz-.5; vec2 i=floor(f); f-=i; vec2 s=vec2(0.); float w=0.; for(int k=0;k<4;k++){ vec2 d=vec2(float(k&1),float(k>>1)); vec3 q=texelFetch(tAO,ivec2(clamp(i+d,vec2(0.),sz-1.)),0).xyz; float b=mix(1.-f.x,f.x,d.x)*mix(1.-f.y,f.y,d.y)*(1./(.02+max(0.,abs(q.z-z)-tl)/z*8.)); s+=q.xy*b; w+=b; } return s/max(w,1e-5); }
      float hash(vec2 p){ return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453); }
      void main(){ vec2 u=vUv; float dz=textureLod(tDepth,u,0.).r; float z=linZ(dz); vec3 rel=camRot*viewPos(u,z); vec4 c=textureLod(tHDR,u,0.); vec2 as=aoAt(u,min(z,6e4));
        ${T ? `vec2 vel=vec2(0.); if(par.y>0.){ vec3 lc=(carInv*vec4(rel,1.)).xyz; bool car=all(greaterThan(lc,carMin))&&all(lessThan(lc,carMax)); vec4 pc=car?carPrev*vec4(lc,1.):reproj*vec4(rel,1.); vec2 pu=pc.xy/max(pc.w,1e-3)*.5+.5; vel=(u-pu)*par.y; if(pc.w<.05) vel=vec2(0.); float l=length(vel*vec2(1.,texel.x/texel.y)); vel*=min(1.,.045/max(l,1e-5)); 
          if(l>texel.x*.75){ float j=hash(gl_FragCoord.xy+frame*7.13)-.5; vec4 sc=c; vec2 sa=as; float w=1.; for(int i=0;i<${T};i++){ float t=(float(i)+.5+j)/${T}.-.5; vec2 q=clamp(u+vel*t,vec2(0.001),vec2(.999)); vec3 a=textureLod(tAO,q,0.).xyz; float k=smoothstep(-.12,-.02,(a.z-z)/max(z,.1)); if(!car){ vec3 r2=camRot*viewPos(q,a.z); vec3 l2=(carInv*vec4(r2,1.)).xyz; if(all(greaterThan(l2,carMin))&&all(lessThan(l2,carMax))) k=0.; } sc+=textureLod(tHDR,q,0.)*k; sa+=a.xy*k; w+=k; } c=sc/w; as=sa/w; } }` : ''}
        float ao=mix(1.,as.x,par2.x); vec3 hdr=c.rgb*mix(vec3(1.),vec3(ao)+(1.-ao)*ao*.12,c.a);
        ${q.shafts ? `if(gfxG[3].y>0.){ vec3 v=normalize(rel); vec3 T3,S; gfxFogTerms(v*min(length(rel),170.),T3,S); float cs=max(dot(v,gSunDir),0.); float fr=mix(.42,.95,cs*cs*cs)*gfxG[3].y; hdr=max(hdr-S*as.y*fr,hdr*.04); }` : ''}
        vec3 bl=textureLod(tBloom,u,0.).rgb; hdr=mix(hdr,bl,par.z);
        vec2 q=(u-.5)*vec2(1.,.82); hdr*=1.-par.w*smoothstep(.12,.52,dot(q,q)*1.7); 
        vec3 t=gfxGrade(gfxTone(hdr*par.x)); t=mix(t*12.92,1.055*pow(max(t,1e-5),vec3(1./2.4))-.055,step(.0031308,t)); t+=(hash(gl_FragCoord.xy+frame)-.5)*(1.5/255.+par2.z);
        if(dbg==1) t=vec3(as.x); else if(dbg==2) t=vec3(as.y); else if(dbg==3) t=vec3(fract(z*.1)); else if(dbg==4) t=pow(textureLod(tRefl,vec2(1.-u.x,u.y),0.).rgb*par.x,vec3(.4545)); else if(dbg==5) t=vec3(c.a); else if(dbg==6) t=pow(bl*par.x,vec3(.4545));
        ${T ? 'else if(dbg==7) t=vec3(abs(vel)*20.,0.);' : ''}
        o=vec4(t,1.); }`, u);
  }
  resize(w, h) {
    const q = this.cfg; if (this.w === w && this.h === h) return; this.w = w; this.h = h; const mk = (rt, a, b) => { if (rt.width !== a || rt.height !== b) rt.setSize(a, b); };
    if (!this.hdr || this.samples !== q.msaa) { if (this.hdr) { this.hdr.depthTexture.dispose(); this.hdr.dispose(); } this.samples = q.msaa; this.hdr = new THREE.WebGLRenderTarget(w, h, { ...this.hf, depthBuffer: true, samples: q.msaa }); this.hdr.depthTexture = new THREE.DepthTexture(w, h, THREE.UnsignedIntType); } else mk(this.hdr, w, h);
    const a = Math.max(8, Math.round(w * q.aoScale)), b = Math.max(8, Math.round(h * q.aoScale)); mk(this.aoA, a, b); mk(this.aoB, a, b); mk(this.ldr, w, h);
    for (let i = 0; i < q.bloomMips; i++) { const s = 2 << i, bw = Math.max(2, Math.round(w / s)), bh = Math.max(2, Math.round(h / s)); if (!this.bloom[i]) this.bloom[i] = { d: new THREE.WebGLRenderTarget(bw, bh, this.hf), u: new THREE.WebGLRenderTarget(bw, bh, this.hf) }; mk(this.bloom[i].d, bw, bh); mk(this.bloom[i].u, bw, bh); }
    this.hasPrev = false;
  }
  setMatrices(cam, dt) {
    const u = this.u, P = cam.projectionMatrix.elements; u.proj.value.set(1 / P[0], 1 / P[5], P[8], P[9]); u.nf.value.set(cam.near, cam.far); u.camRot.value.setFromMatrix4(cam.matrixWorld); const e = cam.matrixWorld.elements; u.camPos.value.set(e[12], e[13], e[14]);
    const vp = this._vp || (this._vp = new THREE.Matrix4()), t = this._t || (this._t = new THREE.Matrix4()), rv = this._rv || (this._rv = new THREE.Matrix4()); vp.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse);
    // rotation-only VP, translation handled as camera delta in double precision
    rv.copy(cam.matrixWorldInverse); rv.elements[12] = rv.elements[13] = rv.elements[14] = 0; rv.premultiply(cam.projectionMatrix);
    if (!this.hasPrev) { this.prevVP.copy(rv); this.prevCam.copy(u.camPos.value); }
    t.makeTranslation(u.camPos.value.x - this.prevCam.x, u.camPos.value.y - this.prevCam.y, u.camPos.value.z - this.prevCam.z); u.reproj.value.multiplyMatrices(this.prevVP, t);
    if (this.car) { const m = this.car.matrixWorld; if (!this.hasPrev) this.prevCar.copy(m); t.makeTranslation(u.camPos.value.x, u.camPos.value.y, u.camPos.value.z); u.carInv.value.copy(m).invert().multiply(t); t.makeTranslation(-this.prevCam.x, -this.prevCam.y, -this.prevCam.z).multiply(this.prevCar); u.carPrev.value.multiplyMatrices(this.prevVP, t); this.prevCar.copy(m); }
    else { u.carInv.value.identity(); u.carInv.value.elements[13] = -1e6; }
    this.prevVP.copy(rv); this.prevCam.copy(u.camPos.value); this.hasPrev = true; u.frame.value = (u.frame.value + 1) % 64;
  }
  render(cam, dt, o) {
    const u = this.u, q = this.cfg, Q = this.q; this.setMatrices(cam, dt); u.tDepth.value = this.hdr.depthTexture; u.tHDR.value = this.hdr.texture;
    if (q.ao || q.shafts) { u.texel.value.set(1 / this.aoA.width, 1 / this.aoA.height); Q.draw(this.aoM, this.aoA); this.blurM.uniforms.tAO.value = this.aoA.texture; Q.draw(this.blurM, this.aoB); }
    u.tAO.value = this.aoB.texture; const n = q.bloomMips; let src = this.hdr; const d = this.downM.uniforms; d.cap.value = 14 / o.exposure;        // limit in exposed units: lamps get the same halo by day and by night
    for (let i = 0; i < n; i++) { d.t.value = src.texture; d.px.value.set(1 / src.width, 1 / src.height); d.first.value = i ? 0 : 1; Q.draw(this.downM, this.bloom[i].d); src = this.bloom[i].d; }
    const b = this.upM.uniforms; for (let i = n - 2; i >= 0; i--) { b.t.value = src.texture; b.b.value = this.bloom[i].d.texture; b.px.value.set(1 / src.width, 1 / src.height); b.k.value = 0.50; Q.draw(this.upM, this.bloom[i].u); src = this.bloom[i].u; } u.tBloom.value = src.texture;
    u.texel.value.set(1 / this.w, 1 / this.h); u.par.value.set(o.exposure, Math.min(1.4, o.motionBlur * (1 / 96) / Math.max(dt, 1e-3)), o.bloom, o.vignette); u.par2.value.set(o.ao, 1, 0, 0); u.dbg.value = o.debug | 0;
    if (q.fxaa) { Q.draw(this.finM, this.ldr); const f = this.fxaaM.uniforms; f.t.value = this.ldr.texture; f.px.value.set(1 / this.w, 1 / this.h); Q.draw(this.fxaaM, null); } else Q.draw(this.finM, null);
  }
}
