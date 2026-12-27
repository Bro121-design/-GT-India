// Physically based sky: Rayleigh + Mie + ozone with multiple scattering (after Hillaire 2020), ray-marched soft clouds baked
// into a panorama, sun / moon colours from the same atmosphere, and a PMREM environment refreshed only when needed.
import * as THREE from 'three';
import { NOISE } from './noise.js';
import { TEX, shared, SKYUV, I, set4, TONEMAP } from './globals.js';
import { fsMat } from './textures.js';

const LAT = 30.7333 * Math.PI / 180, LON = 76.7794, DAY = 273;      // 30 September: sun 10 degrees up at 17:15 IST
export const E0 = [12.0, 11.7, 11.3];                               // solar irradiance outside the atmosphere, engine units
const RAY = [5.802e-3, 13.558e-3, 33.1e-3], OZO = [0.650e-3, 1.881e-3, 0.085e-3]; // per km
const MIE_S = 3.996e-3, MIE_A = 0.55e-3;

export function sunDirection(hour, out) {
  const dec = 23.45 * Math.PI / 180 * Math.sin(2 * Math.PI * (284 + DAY) / 365);
  const B = 2 * Math.PI * (DAY - 81) / 364, eot = 9.87 * Math.sin(2 * B) - 7.53 * Math.cos(B) - 1.5 * Math.sin(B);
  const st = hour + (eot + 4 * (LON - 82.5)) / 60, H = (st - 12) * Math.PI / 12;
  const e = -Math.cos(dec) * Math.sin(H), n = Math.sin(dec) * Math.cos(LAT) - Math.cos(dec) * Math.cos(H) * Math.sin(LAT);
  const u = Math.sin(dec) * Math.sin(LAT) + Math.cos(dec) * Math.cos(H) * Math.cos(LAT);
  return out.set(e, u, -n).normalize();
}
export function transmittance(mu, turb, out) {      // from 0.3 km altitude towards cos zenith mu
  const R = 6360, r0 = R + 0.32; const b = r0 * mu, disc = b * b - r0 * r0 + 6460 * 6460; const tMax = -b + Math.sqrt(disc);
  let or = 0, om = 0, oz = 0; const N = 64;
  for (let i = 0; i < N; i++) { const a = i / N, c = (i + 1) / N; const t0 = a * a * tMax, t1 = c * c * tMax, t = (t0 + t1) / 2, dt = t1 - t0; const h = Math.max(0, Math.sqrt(r0 * r0 + t * t + 2 * r0 * t * mu) - R);
    or += Math.exp(-h / 8) * dt; om += Math.exp(-h / 1.2) * dt; oz += Math.max(0, 1 - Math.abs(h - 25) / 15) * dt; }
  const block = Math.min(1, Math.max(0, (mu + 0.018) / 0.026));      // soft horizon cut
  for (let k = 0; k < 3; k++) out[k] = Math.exp(-(RAY[k] * or + (MIE_S + MIE_A) * turb * om + OZO[k] * oz)) * block;
  return out;
}

const ATMO = /* glsl */`
const float RG=6360.0, RT=6460.0;
const vec3 bR=vec3(${RAY.join(',')}), bO=vec3(${OZO.join(',')}); const float bMs=${MIE_S}, bMa=${MIE_A};
uniform float turb;
float hitTop(float r,float mu){ return -r*mu+sqrt(max(0.,r*r*(mu*mu-1.)+RT*RT)); }
float hitGround(float r,float mu){ float d=r*r*(mu*mu-1.)+RG*RG; if(d<0.||mu>=0.) return -1.; return -r*mu-sqrt(d); }
void medium(float h,out vec3 sR,out float sM,out vec3 ext){ float dR=exp(-h/8.), dM=exp(-h/1.2)*turb, dO=max(0.,1.-abs(h-25.)/15.); sR=bR*dR; sM=bMs*dM; ext=sR+vec3((bMs+bMa)*dM)+bO*dO; }
vec2 tUV(float r,float mu){ float H=sqrt(RT*RT-RG*RG), rho=sqrt(max(0.,r*r-RG*RG)); float d=hitTop(r,mu), dmin=RT-r, dmax=rho+H; return vec2((d-dmin)/(dmax-dmin), rho/H); }
`;
const SCAT = /* glsl */`
uniform sampler2D tLUT, mLUT;
vec3 Tr(float r,float mu){ return textureLod(tLUT, tUV(r,mu), 0.).rgb; }
vec3 TrSun(float r,float mu){ float hz=-sqrt(max(0.,1.-sq2(RG/r))); return Tr(r,max(mu,hz))*smoothstep(hz-.012,hz+.012,mu); }
float phR(float c){ return .0596831*(1.+c*c); }
float phM(float c){ float g=.78; float g2=g*g; return .1193662*(1.-g2)/(2.+g2)*(1.+c*c)/pow(1.+g2-2.*g*c,1.5); }
`;

export class Sky {
  constructor(renderer, quad) {
    this.r = renderer; this.q = quad; this.sunDir = new THREE.Vector3(0, 1, 0); this.trueSun = new THREE.Vector3(0, 1, 0); this.sunCol = [0, 0, 0]; this.turb = 2.6; this.cover = 0.42; this.night = 0; this.exposure = 1;
    const hf = { type: THREE.HalfFloatType, format: THREE.RGBAFormat, depthBuffer: false, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, generateMipmaps: false };
    this.hf = hf;
    this.tRT = new THREE.WebGLRenderTarget(256, 64, hf); this.mRT = new THREE.WebGLRenderTarget(32, 32, hf);
    this.vRT = new THREE.WebGLRenderTarget(256, 128, { ...hf, wrapS: THREE.RepeatWrapping });
    this.vRT2 = new THREE.WebGLRenderTarget(256, 128, { ...hf, wrapS: THREE.RepeatWrapping });      // the same for the hour being painted ahead
    TEX.gfxSkyTex = { value: shared(this.vRT.texture) };
    const sq2 = 'float sq2(float x){return x*x;}\n';
    this.tMat = fsMat(`precision highp float; in vec2 vUv; out vec4 o; ${ATMO}
      void main(){ float H=sqrt(RT*RT-RG*RG), rho=H*vUv.y; float r=sqrt(rho*rho+RG*RG); float dmin=RT-r,dmax=rho+H,d=dmin+vUv.x*(dmax-dmin); float mu=d<=0.?1.:clamp((H*H-rho*rho-d*d)/(2.*r*d),-1.,1.);
        vec3 od=vec3(0.); float dt=d/40.; for(int i=0;i<40;i++){ float t=(float(i)+.5)*dt; float h=sqrt(r*r+t*t+2.*r*t*mu)-RG; vec3 a,e; float m; medium(max(h,0.),a,m,e); od+=e*dt; } o=vec4(exp(-od),1.); }`, { turb: { value: 2.6 } });
    this.mMat = fsMat(`precision highp float; in vec2 vUv; out vec4 o; ${sq2}${ATMO}${SCAT}
      void main(){ float mus=vUv.x*2.-1.; float r=RG+max(.01,vUv.y*100.*.98); vec3 L2=vec3(0.),F=vec3(0.); vec3 sd=vec3(sqrt(1.-mus*mus),mus,0.);
        for(int j=0;j<48;j++){ float cy=1.-2.*(float(j)+.5)/48.; float ph=float(j)*2.39996; float sy=sqrt(1.-cy*cy); vec3 d=vec3(cos(ph)*sy,cy,sin(ph)*sy); float tg=hitGround(r,cy); float tm=tg>0.?tg:hitTop(r,cy); vec3 T=vec3(1.); float dt=tm/16.;
          for(int i=0;i<16;i++){ float t=(float(i)+.4)*dt; vec3 p=vec3(0.,r,0.)+d*t; float pr=length(p); vec3 sR,ex; float sM; medium(max(pr-RG,0.),sR,sM,ex); vec3 st=exp(-ex*dt); vec3 s=sR+sM; vec3 sun=TrSun(pr,dot(p,sd)/pr); L2+=T*(s*sun*.0795775-s*sun*.0795775*st)/ex; F+=T*(s-s*st)/ex; T*=st; }
          if(tg>0.){ vec3 p=vec3(0.,r,0.)+d*tg; float nl=max(0.,dot(normalize(p),sd)); L2+=T*TrSun(RG+.01,nl)*nl*.25/3.14159; } }
        L2/=48.; F/=48.; o=vec4(L2/(1.-F),1.); }`, { turb: { value: 2.6 }, tLUT: { value: this.tRT.texture }, mLUT: { value: null } });
    this.vMat = fsMat(`precision highp float; in vec2 vUv; out vec4 o; ${sq2}${ATMO}${SCAT}${SKYUV} uniform vec3 sunDir,E0; uniform vec4 nightC; uniform float tw;
      void main(){ vec3 d=gfxSkyDir(vUv); float r=RG+.35; float mu=d.y; float tg=hitGround(r,mu); float tm=tg>0.?tg:hitTop(r,mu); float c=dot(d,sunDir); float pR=phR(c),pM=phM(c); vec3 L=vec3(0.),T=vec3(1.); const int N=40; float pt=0.;
        for(int i=0;i<N;i++){ float a=(float(i)+1.)/float(N); float t1=a*a*tm; float dt=t1-pt; float t=pt+dt*.4; pt=t1; vec3 p=vec3(0.,r,0.)+d*t; float pr=length(p); vec3 sR,ex; float sM; medium(max(pr-RG,0.),sR,sM,ex); float ms=dot(p,sunDir)/pr; vec3 sun=TrSun(pr,ms); vec3 psi=textureLod(mLUT,vec2(ms*.5+.5,clamp((pr-RG)/98.,0.,1.)),0.).rgb; vec3 S=sun*(sR*pR+sM*pM)+psi*(sR+sM); vec3 st=exp(-ex*dt); L+=T*(S-S*st)/ex; T*=st; }
        L*=E0*tw*mix(vec3(1.),vec3(.58,.96,1.16),clamp((tw-1.)/6.,0.,1.)); if(tg>0.) L+=T*E0*max(sunDir.y,0.)*.15/3.14159*TrSun(RG+.01,max(sunDir.y,0.));
        // night: airglow plus a warm city glow low on the horizon
        float hz=exp(-max(d.y,0.)*5.5); { float lm=dot(L,vec3(.3,.6,.1)); L=mix(L,lm*vec3(1.07,.975,.93),.30*exp(-max(d.y,0.)*5.)); } L+=nightC.a*(nightC.rgb*(.45+.75*hz)+vec3(.0150,.0100,.0062)*hz*hz);
        o=vec4(max(L,0.),1.); }`, { turb: { value: 2.6 }, tLUT: { value: this.tRT.texture }, mLUT: { value: this.mRT.texture }, sunDir: { value: this.trueSun }, E0: { value: new THREE.Vector3(...E0) }, tw: { value: 1 }, nightC: { value: new THREE.Vector4(0.0011, 0.0017, 0.0036, 0) } });
    this.panoSize = [1024, 384]; this.panoA = null; this.panoB = null; this.panoC = null; this.A = this.C = this.raw = this.baking = null; this.mix = 0; this.strips = 30; this.vol = null; this.strip = -1; this.steps = 30; this.pmrem = new THREE.PMREMGenerator(renderer);
    this.eqRT = new THREE.WebGLRenderTarget(1024, 512, hf); this.eqRT.texture.mapping = THREE.EquirectangularReflectionMapping; this.envRT = null; this.hdri = null;
    this.makeMesh();
  }
  setSize(w, h, steps) {
    if (this.panoA && this.panoSize[0] === w) { this.steps = steps; return; }
    this.panoSize = [w, h]; this.steps = steps; this.A = this.C = this.raw = this.baking = null; this.strip = -1; this.mix = 0; if (this.skyU) this.skyU.mixP.value = 0; { const e = w < 1500 ? 512 : 1024; if (this.eqRT.width !== e) this.eqRT.setSize(e, e / 2), this.envRT?.dispose(), this.envRT = null; } for (const k of ['panoA', 'panoB', 'panoC']) { if (this[k]) this[k].dispose(); this[k] = new THREE.WebGLRenderTarget(w, h, { ...this.hf, wrapS: THREE.RepeatWrapping }); }
    if (this.cMat) { this.cMat.dispose(); this.cMat = null; } this.dirty = true;
  }
  makeVolume() {
    const n = 64; this.vol = new THREE.WebGL3DRenderTarget(n, n, n, { ...this.hf, type: THREE.UnsignedByteType });
    const t = this.vol.texture; t.wrapS = t.wrapT = t.wrapR = THREE.RepeatWrapping; t.minFilter = t.magFilter = THREE.LinearFilter; t.generateMipmaps = false;
    const m = fsMat(`precision highp float; precision highp int; in vec2 vUv; out vec4 o; uniform float z; ${NOISE}
      ivec3 wr(ivec3 p,int n){ return ((p%n)+n)%n; }
      float w3(vec3 p,int n,int s){ p*=float(n); ivec3 i=ivec3(floor(p)); vec3 f=p-vec3(i); float d=9.; for(int a=-1;a<=1;a++)for(int b=-1;b<=1;b++)for(int c=-1;c<=1;c++){ ivec3 k=ivec3(a,b,c); vec3 h=h33(wr(i+k,n)+ivec3(0,0,s*97)); vec3 q=vec3(k)+h-f; d=min(d,dot(q,q)); } return 1.-clamp(sqrt(d),0.,1.); }
      float g3(vec3 p,int n,int s){ p*=float(n); ivec3 i=ivec3(floor(p)); vec3 f=p-vec3(i),u=f*f*f*(f*(f*6.-15.)+10.); float r=0.; for(int k=0;k<8;k++){ ivec3 o3=ivec3(k&1,(k>>1)&1,k>>2); vec3 g=h33(wr(i+o3,n)+ivec3(s*31,0,0))*2.-1.; float w=mix(1.-u.x,u.x,float(o3.x))*mix(1.-u.y,u.y,float(o3.y))*mix(1.-u.z,u.z,float(o3.z)); r+=w*dot(g,f-vec3(o3)); } return r; }
      void main(){ vec3 p=vec3(vUv,z); float pf=0.,a=.5; int n=4; for(int i=0;i<4;i++){ pf+=a*g3(p,n,i+1); n*=2; a*=.5; } pf=clamp(pf*1.1+.5,0.,1.);
        float w=w3(p,4,1)*.625+w3(p,8,2)*.25+w3(p,16,3)*.125; float pw=clamp((pf-(1.-w)*.55)/(1.-(1.-w)*.55),0.,1.); float d=w3(p,8,4)*.625+w3(p,16,5)*.25+w3(p,32,6)*.125; o=vec4(pw,d,pf,1.); }`, { z: { value: 0 } });
    for (let i = 0; i < n; i++) { m.uniforms.z.value = (i + 0.5) / n; this.q.draw(m, this.vol, i); } m.dispose();
  }
  cloudMat() {
    const N = this.steps;
    return this.cMat = fsMat(`precision highp float; precision highp sampler3D; in vec2 vUv; out vec4 o; float sq2(float x){return x*x;} ${ATMO}${SCAT}${SKYUV}
      uniform sampler3D vol; uniform sampler2D sky,noise2; uniform vec3 sunDir,E0,moonL; uniform vec4 par; // cover, seed, night, wet
      const float H0=1.7,H1=3.0;
      vec3 panoDir(vec2 uv){ float a=(uv.x-.5)*6.2831853; float e=uv.y*uv.y*1.5908-.02; return vec3(cos(a)*cos(e),sin(e),sin(a)*cos(e)); }
      float dens(vec3 p,bool fine){ float h=length(p)-RG; float y=(h-H0)/(H1-H0); if(y<0.||y>1.) return 0.; vec2 q=p.xz+par.y*vec2(31.,17.);
        float cv=textureLod(noise2,q*.0125,0.).r*.55+textureLod(noise2,q*.041+.37,0.).g*.45; cv=smoothstep(.72-par.x*.46,.98-par.x*.40,cv+.10);
        float prof=smoothstep(0.,.10,y)*smoothstep(1.,.25+.35*cv,y); float n=textureLod(vol,vec3(q.x,h*1.25,q.y)*.21,0.).r; float d=clamp((n-(1.-cv*prof))/max(cv*prof,.05),0.,1.)*cv;
        if(fine&&d>0.){ float e=textureLod(vol,vec3(q.x,h,q.y)*.93,0.).g; d=clamp(d-(1.-e)*.46*(1.-d*.8),0.,1.); } return d*smoothstep(0.,.22,d); }
      float hg(float c,float g){ return .0795775*(1.-g*g)/pow(1.+g*g-2.*g*c,1.5); }
      float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
      void main(){ vec3 d=panoDir(vUv); vec3 bg=textureLod(sky,gfxSkyUV(d),0.).rgb; vec3 col=vec3(0.); float T=1.; float c=dot(d,sunDir);
        vec3 ro=vec3(0.,RG+.35,0.); float b=dot(ro,d), cc=dot(ro,ro);
        float t0=-b+sqrt(b*b-cc+sq2(RG+H0)), t1=-b+sqrt(b*b-cc+sq2(RG+H1)); t1=min(t1,t0+14.);
        vec3 Es=E0*TrSun(RG+2.3,max(sunDir.y,-.02))+moonL; vec3 zen=textureLod(sky,vec2(.5,.93),0.).rgb; vec3 hzs=textureLod(sky,gfxSkyUV(normalize(vec3(d.x,.12,d.z))),0.).rgb;
        if(d.y>.004&&t0<70.){ float dt=(t1-t0)/${N}.; float t=t0+dt*(.25+.5*ign(gl_FragCoord.xy)); float far=exp(-t0*.036); vec3 acc=vec3(0.);
          float ph=mix(hg(c,.78),hg(c,-.25),.28)+hg(c,.93)*.15;
          for(int i=0;i<${N};i++){ vec3 p=ro+d*t; float s=dens(p,true); if(s>.001){ float ls=0.,dl=.09,tl=0.; for(int j=0;j<${N > 24 ? 5 : 3};j++){ tl+=dl; ls+=dens(p+sunDir*tl,false)*dl; dl*=1.75; }
              float ext=s*11.; float od=ls*13.; float y=(length(p)-RG-H0)/(H1-H0); float beer=exp(-od)+.35*exp(-od*.28)+.12*exp(-od*.08); float pw=1.-.55*exp(-s*7.);
              vec3 L=Es*beer*ph*pw*2.1+(zen*(.55+.75*y)+hzs*(.55-.2*y))*1.35; float a=exp(-ext*dt); acc+=T*(1.-a)*L; T*=a; if(T<.01) break; } t+=dt; }
          acc=mix(hzs*(1.-T),acc,far); T=mix(1.,T,mix(.55,1.,far)); acc=mix(acc*.55,acc,1.); col=acc; }
        // high thin cirrus
        if(d.y>.02){ float tc=(-b+sqrt(b*b-cc+sq2(RG+9.))); vec2 q=(d*tc).xz; q=mat2(.86,.5,-.5,.86)*q; float n=textureLod(noise2,q*vec2(.0035,.013)+par.y,0.).r*.6+textureLod(noise2,q*vec2(.012,.05),0.).g*.4; float ci=smoothstep(.50,.86,n)*.30*smoothstep(.02,.14,d.y)*(1.-par.z*.7); vec3 Lc=Es*(hg(c,.72)+.05)*1.3+zen*.55; bg=mix(bg,bg*(1.-ci)+Lc*ci,1.); }
        o=vec4(bg*T+col,T); }`, { turb: { value: this.turb }, tLUT: { value: this.tRT.texture }, mLUT: { value: this.mRT.texture }, vol: { value: this.vol.texture }, sky: { value: this.vRT2.texture }, noise2: TEX.gfxNoise, sunDir: { value: this.sunDir }, E0: { value: new THREE.Vector3(...E0) }, moonL: { value: new THREE.Vector3() }, par: { value: new THREE.Vector4() } });
  }
  makeMesh() {
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 1, 3, -1, 1, -1, 3, 1]), 3));
    this.skyU = { pano: { value: null }, pano2: { value: null }, mixP: { value: 0 }, sunD: { value: this.trueSun }, sunL: { value: new THREE.Vector3() }, moonD: { value: new THREE.Vector3(0.45, 0.62, 0.64).normalize() }, nightA: { value: 0 }, fogMix: { value: new THREE.Vector4() }, sky: TEX.gfxSkyTex, gain: { value: 1 } };
    const m = new THREE.ShaderMaterial({ uniforms: this.skyU, depthWrite: false, depthTest: true, fog: false,
      vertexShader: `varying vec3 vD; void main(){ vec2 p=position.xy; vec3 v=vec3((p.x+projectionMatrix[2][0])/projectionMatrix[0][0],(p.y+projectionMatrix[2][1])/projectionMatrix[1][1],-1.); vD=v*mat3(viewMatrix); gl_Position=vec4(p,1.,1.); }`,
      fragmentShader: `varying vec3 vD; uniform sampler2D pano,pano2,sky; uniform vec3 sunD,sunL,moonD; uniform float nightA,gain,mixP; uniform vec4 fogMix; ${SKYUV}
        vec4 bic(sampler2D pano,vec2 uv){ vec2 s=vec2(textureSize(pano,0)); vec2 p=uv*s-.5,f=fract(p); p-=f; vec2 w0=(1.-f)*(1.-f)*(1.-f)/6.,w1=(4.-6.*f*f+3.*f*f*f)/6.,w3=f*f*f/6.,w2=1.-w0-w1-w3; vec2 g0=w0+w1,g1=w2+w3; vec2 a=(p-.5+w1/g0)/s+0./s,b=(p+1.5+w3/g1)/s; a=(p+vec2(-.5)+w1/g0)/s; b=(p+vec2(1.5)+w3/g1)/s;
          return (textureLod(pano,a,0.)*g0.x+textureLod(pano,vec2(b.x,a.y),0.)*g1.x)*g0.y+(textureLod(pano,vec2(a.x,b.y),0.)*g0.x+textureLod(pano,b,0.)*g1.x)*g1.y; }
        float hs(vec3 p){ p=fract(p*.3183099+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); }
        void main(){ vec3 d=normalize(vD); float e=asin(clamp(d.y,-1.,1.)); vec2 uv=vec2(atan(d.z,d.x)*.15915494+.5, sqrt(clamp(e+.02,0.,1.5908)/1.5908)); vec4 c=bic(pano,uv); if(mixP>.001) c=mix(c,bic(pano2,uv),mixP);
          float cs=dot(d,sunD); float a=acos(clamp(cs,-1.,1.)); float disc=smoothstep(.0056,.0044,a); float mu=clamp(1.-a/.0050,0.,1.); vec3 col=c.rgb+sunL*c.a*c.a*disc*(.45+.55*sqrt(mu))*smoothstep(-.012,.004,d.y);
          if(nightA>.01){ vec3 q=d*210.; vec3 i=floor(q); float s=hs(i); vec3 f=fract(q)-.5; float st=step(.9935,s)*smoothstep(.30,.02,length(f))*smoothstep(.03,.35,d.y); col+=vec3(.9,.95,1.1)*st*.05*fract(s*917.)*c.a*c.a*nightA;
            float ma=acos(clamp(dot(d,moonD),-1.,1.)); col+=vec3(.85,.9,1.)*nightA*c.a*(smoothstep(.0085,.0076,ma)*.35+.010*exp(-ma*26.)); }
          float fg=1.-exp(-fogMix.x/max(d.y+.012,.012)); vec3 fc=textureLod(sky,gfxSkyUV(normalize(vec3(d.x,max(d.y,0.)*.6+.035,d.z))),0.).rgb; col=mix(col,fc,clamp(fg,0.,1.));
          gl_FragColor=vec4(min(col*gain,vec3(400.)),0.);
          #include <tonemapping_fragment>
          #include <colorspace_fragment>
          #if defined( TONE_MAPPING )
          gl_FragColor.a=1.;
          #endif
        }` });
    this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; this.mesh.renderOrder = 900; this.mesh.name = 'gfx-sky'; this.mesh.matrixAutoUpdate = false; this.mesh.castShadow = false;
    this.mesh.raycast = () => {};
  }
  /** everything that follows from the hour as plain numbers: sun, moon, colours, camera exposure */
  compute(hour, wet = this.wet || 0, fog = this.fog || 0) {
    hour = ((hour % 24) + 24) % 24; const S = { hour, wet, fog, trueSun: new THREE.Vector3(), sunDir: new THREE.Vector3(), sunCol: [0, 0, 0] }; sunDirection(hour, S.trueSun); const el = Math.asin(S.trueSun.y), deg = S.deg = el * 180 / Math.PI; const ss = (a, b, x) => { x = Math.min(1, Math.max(0, (x - a) / (b - a))); return x * x * (3 - 2 * x); };
    S.night = ss(0.5, -8, deg); S.tw = 1 + 9 * ss(-1.5, -8, deg) * ss(-19, -11, deg); const T = transmittance(Math.sin(el), this.turb, []), dim = S.dim = 1 - 0.35 * wet - 0.5 * fog; S.moon = ss(-3, -8, deg);
    if (deg > -2.5) { S.sunDir.copy(S.trueSun); if (S.sunDir.y < 0.03) { S.sunDir.y = 0.03; S.sunDir.normalize(); } for (let k = 0; k < 3; k++) S.sunCol[k] = E0[k] * T[k] * dim; }
    else { S.sunDir.copy(this.skyU.moonD.value); const m = 0.030 * S.moon * dim; S.sunCol = [0.72 * m, 0.85 * m, 1.1 * m]; }
    S.trueE = [E0[0] * T[0], E0[1] * T[1], E0[2] * T[2]];
    // camera exposure: incident light metering with partial adaptation, so noon stays brighter than dusk
    const Eh = (S.trueE[1] * 0.9 * Math.max(Math.sin(el), 0) + 1.55 * ss(-9, 45, deg) ** 1.15 + 0.004) * (1 - 0.25 * wet); S.exposure = Math.min(5.2, 1.55 * Math.pow(Eh, -0.56)); return S;
  }
  _view(S, rt) { const u = this.vMat.uniforms; if (!this.luts) { this.luts = true; this.q.draw(this.tMat, this.tRT); this.q.draw(this.mMat, this.mRT); } u.sunDir.value = S.trueSun; u.tw.value = S.tw; u.nightC.value.w = S.night; this.q.draw(this.vMat, rt); }
  /** the light of this very moment: cheap, called several times a second while the clock runs */
  apply(S) {
    this.trueSun.copy(S.trueSun); this.sunDir.copy(S.sunDir); this.sunCol = S.sunCol; this.trueE = S.trueE; this.night = S.night; this.exposure = S.exposure; this.wet = S.wet; this.fog = S.fog; this._view(S, this.vRT);
    this.skyU.nightA.value = S.night; this.skyU.fogMix.value.x = 0.0007 + 0.06 * S.fog * S.fog; this.skyU.sunL.value.set(...S.trueE).multiplyScalar(26 * S.dim); this.envK = this.envS ? this.envS.exposure / S.exposure : 1;
  }
  _paint(S) {                                                // start painting the cloud panorama of an hour, a strip per frame
    if (!this.vol) this.makeVolume(); if (!this.cMat) this.cloudMat(); this.baking = S; this._view(S, this.vRT2); const cu = this.cMat.uniforms, k = S.deg > -2.5 ? 1 : 0;
    cu.turb.value = this.turb; cu.sunDir.value = S.sunDir; cu.E0.value.set(E0[0] * k, E0[1] * k, E0[2] * k); cu.moonL.value.set(0.6, 0.75, 1.0).multiplyScalar(0.03 * S.moon); cu.par.value.set(Math.min(0.95, this.cover + 0.30 * S.wet), 0.137, S.night, S.wet); this.strip = 0;
  }
  /** jump to an hour. now = true paints at once, otherwise the clouds follow over the next second */
  setTime(hour, wet, fog, now) {
    const S = this.compute(hour, wet, fog), key = [hour.toFixed(3), wet.toFixed(2), fog.toFixed(2)].join(); this.apply(S); if (key === this.key && !this.dirty) return; this.key = key; this.dirty = false; this.jump = true; this.raw = this.C = null; this.mix = this.skyU.mixP.value = 0;
    this._paint(S); if (now) while (this.strip >= 0) this.tick(true);
  }
  tick(all) {
    if (this.strip < 0) return false; const [w, h] = this.panoSize, NS = all ? 1 : this.strips, rt = this.panoB, y0 = Math.floor(h * this.strip / NS), y1 = Math.floor(h * (this.strip + 1) / NS);
    if (y1 > y0) { rt.scissorTest = true; rt.scissor.set(0, y0, w, y1 - y0); this.q.draw(this.cMat, rt); rt.scissorTest = false; } this.r.setRenderTarget(null); if (++this.strip < NS) return false;
    this.strip = -1; const S = this.baking; this.baking = null; if (!this.jump) { this.raw = S; return false; }
    this.jump = false; this._soften(this.panoA); this.A = S; this.skyU.pano.value = this.panoA.texture; this.bakeEnv(S); this.r.setRenderTarget(null); return true;
  }
  _soften(to) {
    const [w, h] = this.panoSize; if (!this.sMat) this.sMat = fsMat(`precision highp float; uniform sampler2D t; uniform vec2 px; in vec2 vUv; out vec4 o; void main(){ vec4 s=vec4(0.); float w=0.; for(int y=-2;y<=2;y++) for(int x=-2;x<=2;x++){ float k=exp(-float(x*x+y*y)*.42); s+=textureLod(t,vUv+vec2(float(x),float(y))*px,0.)*k; w+=k; } o=s/w; }`, { t: { value: null }, px: { value: new THREE.Vector2() } });
    this.sMat.uniforms.t.value = this.panoB.texture; this.sMat.uniforms.px.value.set(1 / w, 1 / h); this.q.draw(this.sMat, to); this.r.setRenderTarget(null);
  }
  /* running clock. Panorama A shows the last painted hour, C the next one; the sky cross-fades from A to C while the hour after that is painted into B.
     Twilight changes fast and gets close steps, full night hardly changes. Returns true when the light from the sky was renewed. */
  static pace(h) { return h >= 5 && h < 19.6 ? 1 / 36 : 1 / 17; }       // hours per second: a day of about 8.5 minutes, a night of about 2.7
  static step(h) { return h >= 5 && h < 7.4 || h >= 17 && h < 19.7 ? .1 : h >= 7.4 && h < 17 ? Math.min(.35, Math.max(.05, 17 - h)) : Math.min(1.2, Math.max(.1, ((5 - h) % 24 + 24) % 24)); }
  get visual() { return !this.A ? 12 : this.C ? this.A.hour + ((this.C.hour - this.A.hour + 24) % 24) * this.mix : this.A.hour; }
  run(dt) {
    if (!this.A || this.jump) return this.tick(false); let env = false; if (this.strip >= 0) this.tick(false);
    if (!this.C) { if (this.raw) { this._soften(this.panoC); this.C = this.raw; this.raw = null; this.mix = 0; this.skyU.pano2.value = this.panoC.texture; this.envDue = true; } }
    else if (this.envDue) { this.envDue = false; this.bakeEnv(this.C); this.r.setRenderTarget(null); env = true; }
    else { const d = (this.C.hour - this.A.hour + 24) % 24 || .1; this.mix += dt * Sky.pace(this.visual) / d; if (this.mix >= 1) { [this.panoA, this.panoC] = [this.panoC, this.panoA]; this.A = this.C; this.C = null; this.mix = 0; this.skyU.pano.value = this.panoA.texture; this.key = ''; } }
    this.skyU.mixP.value = this.mix; if (!this.raw && this.strip < 0) { const h = (this.C || this.A).hour; this._paint(this.compute(h + Sky.step(h))); } return env;
  }
  bakeEnv(S = this.envS || this.A) {
    this.envS = S; this.envK = S.exposure / this.exposure;
    if (!this.eqMat) this.eqMat = new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, depthTest: false, depthWrite: false, toneMapped: false, fog: false,
      uniforms: { pano: { value: null }, sky: { value: this.vRT2.texture }, sunD: { value: this.sunDir }, sunE: { value: new THREE.Vector3() }, hdri: { value: null }, hd: { value: new THREE.Vector4(0, 0, 1, 0) }, lamp: { value: 0 } },
      vertexShader: `out vec2 vUv; flat out vec3 vE; uniform sampler2D sky; ${SKYUV} void main(){ vUv=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); vE=vec3(0.); for(int i=0;i<64;i++){ float z=(float(i)+.5)/64.; float r=sqrt(z); float y=sqrt(1.-z); float a=float(i)*2.39996; vE+=textureLod(sky,gfxSkyUV(vec3(cos(a)*r,y,sin(a)*r)),0.).rgb; } vE*=3.14159/64.; }`,
      fragmentShader: `precision highp float; in vec2 vUv; flat in vec3 vE; out vec4 o; uniform sampler2D pano,sky,hdri; uniform vec3 sunD,sunE; uniform vec4 hd; uniform float lamp; ${SKYUV}
        void main(){ float a=(vUv.x-.5)*6.2831853,e=(vUv.y-.5)*3.14159265; vec3 d=vec3(cos(a)*cos(e),sin(e),sin(a)*cos(e)); vec3 c;
          if(hd.x>.5){ c=min(textureLod(hdri,vec2(fract(vUv.x+hd.y),vUv.y),0.).rgb*hd.z,vec3(30.)); }
          else { c=textureLod(pano,vec2(vUv.x,sqrt(clamp(max(e,0.)+.02,0.,1.5908)/1.5908)),0.).rgb; vec3 hz=textureLod(sky,gfxSkyUV(normalize(vec3(d.x,.05,d.z))),0.).rgb;
            vec3 g=(sunE*max(sunD.y,0.)+vE)*vec3(.150,.140,.112)/3.14159+lamp*vec3(.010,.0085,.006); 
            // a soft skyline: trees and buildings hide the lowest few degrees of sky and bounce warm light
            vec3 wall=(sunE*(.35+.30*clamp(-dot(normalize(d.xz+1e-4),normalize(sunD.xz+1e-4)),-1.,1.))+vE*.5)*vec3(.150,.150,.108)/3.14159+lamp*vec3(.014,.012,.008);
            float low=smoothstep(.0,-.10,e); vec3 gg=mix(mix(wall,hz,.25),g,smoothstep(-.02,-.22,e)); c=mix(c,gg,smoothstep(.055,.015,e));
            // night: light of the surrounding city that reaches every surface (not drawn in the visible sky)
            c+=lamp*mix(vec3(.030,.0225,.0155),vec3(.0125,.0125,.0150),smoothstep(-.1,.75,d.y))*mix(1.,.62,smoothstep(0.,-.3,d.y)); }
          o=vec4(c,1.); }` });
    const u = this.eqMat.uniforms; u.pano.value = (S === this.C ? this.panoC : this.panoA).texture; u.sunD.value = S.sunDir; u.sunE.value.set(...S.sunCol); u.lamp.value = S.night;
    if (this.hdri) { u.hdri.value = this.hdri.tex; u.hd.value.set(1, this.hdri.rot || 0, this.hdri.gain || 1, 0); } else u.hd.value.x = 0;
    this.q.draw(this.eqMat, this.eqRT); this.envRT = this.pmrem.fromEquirectangular(this.eqRT.texture, this.envRT); this.envVersion = (this.envVersion || 0) + 1;
  }
}
