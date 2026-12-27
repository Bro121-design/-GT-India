// Procedural facades for merged building geometry. Everything is analytic in the fragment shader: each bay/storey is a
// recessed box that is ray-cast (true parallax, reveals, slabs), with its own sun shadow, glazing, interior room and night light.
export const FACADE_PARS = /* glsl */`
varying vec4 vFac; flat varying vec2 vInf; flat varying vec2 vFs;
float bh1(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
float boxD(vec2 p, vec2 h){ vec2 d=abs(p)-h; return max(d.x,d.y); }
const float F_BW[10]=float[10](3.6,3.4,3.6,3.4,4.6,1.5,3.8,6.0,3.2,3.6);
const float F_SH[10]=float[10](3.5,3.1,3.2,3.2,3.4,3.6,3.05,4.6,2.9,3.5);
`;

export const FACADE = /* glsl */`
float sRough=.85, sMetal=0., sAO=1., sPud=0.; vec3 sN; vec3 sEm=vec3(0.); vec3 sAlb;
{
  vec3 N=normalize(inverseTransformDirection(vNormal,viewMatrix)); vec3 W=vGfxRel+cameraPosition; sN=N;
  int st=int(clamp(floor(vFs.x+.5),0.,9.)); float seed=vFs.y; float H=max(vInf.y,2.5), Ln=max(vInf.x,.3);
  if(vFac.y<-.01||N.y>.7){                                          // ---- roof terrace
    float s=gfxInvS[${'${L_TERRACE}'}]; vec2 uv=gfxUV(vGfxRel.xz,cameraPosition.xz,s); Srf t=gfxTap(${'${L_TERRACE}'},uv); float m=texture(gfxNoise,W.xz*.017+seed).r;
    sAlb=t.a*mix(.62,1.18,m)*mix(vec3(1.),vec3(1.12,.92,.82),step(.7,seed)*.6); if(st==7){ float r=sin(W.x*22.); sAlb=vec3(.36,.37,.37)*mix(.8,1.05,m)*(.9+.1*r); sMetal=.35; t.r=.5; }
    sN=normalize(vec3(t.n.x,t.n.z*1.6,t.n.y)); sRough=t.r; sAO=t.o; gfxWetten(sAlb,sRough,sN,N,W,.8,t.h,sPud);
  } else {
    vec3 T=normalize(cross(vec3(0.,1.,0.),N)+vec3(1e-5,0.,0.)); float al=dot(vGfxRel,T);
    if(dFdx(al)*dFdx(vFac.x)+dFdy(al)*dFdy(vFac.x)<0.) T=-T;
    float u=vFac.x, v=max(vFac.y,0.); vec2 fw2=max(abs(dFdx(vec2(u,v)))+abs(dFdy(vec2(u,v))),1e-4); float fw=max(fw2.x,fw2.y);
    vec3 vd=normalize(vGfxRel); vec3 vt=vec3(dot(vd,T),vd.y,max(-dot(vd,N),.06)); vec3 sd=vec3(dot(gSunDir,T),gSunDir.y,dot(gSunDir,N));
    float r1=bh1(vec2(seed*917.,1.)), r2=bh1(vec2(seed*713.,2.)), r3=bh1(vec2(seed*331.,3.));
    // ---- grid of storeys and bays
    float par=st==5||st==7?.25:(H>4.5?.75:.3); float nS=max(1.,floor((H-par)/F_SH[st]+.45)); float sh=(H-par)/nS; float bwT=F_BW[st]*(.9+.25*r1); float nB=max(1.,floor(Ln/bwT+.5)); float bw=Ln/nB;
    float fl=min(floor(v/sh),nS-1.); bool parapet=v>nS*sh; float bi=clamp(floor(u/bw),0.,nB-1.); vec2 p=vec2(u-(bi+.5)*bw, v-(fl+.5)*sh); float hc=bh1(vec2(bi+seed*57.,fl+seed*91.)), hb=bh1(vec2(bi+seed*31.,7.)), hf=bh1(vec2(fl+seed*17.,9.));
    // ---- wall finish
    int lay=${'${L_PLASTER}'}; vec3 tint=vec3(1.);
    if(st==0){ lay=${'${L_CONCRETE}'}; tint=vec3(1.02,1.,.97)*mix(.88,1.10,r2); } else if(st==1){ lay=${'${L_BRICK}'}; tint=mix(vec3(.92),vec3(1.12,1.02,.96),r2); }
    else if(st==2) tint=mix(vec3(.98,.98,.96),vec3(.90,.92,.93),r2); else if(st==3) tint=r2<.35?vec3(.98,.86,.62):(r2<.65?vec3(.94,.80,.66):(r2<.85?vec3(.90,.88,.74):vec3(.93,.72,.58)));
    else if(st==4){ lay=r1<.55?${'${L_CONCRETE}'}:${'${L_PLASTER}'}; tint=r1<.55?vec3(1.05,1.02,.97):vec3(.88,.85,.79); } else if(st==5){ tint=vec3(.55,.56,.58); }
    else if(st==6) tint=r2<.4?vec3(.94,.88,.78):(r2<.7?vec3(.86,.80,.74):vec3(.90,.91,.90)); else if(st==7) tint=r2<.5?vec3(.48,.56,.62):vec3(.66,.66,.62);
    else if(st==8){ lay=r1<.42?${'${L_BRICK}'}:${'${L_PLASTER}'}; tint=r1<.42?vec3(.95):(r2<.3?vec3(.62,.78,.80):(r2<.55?vec3(.95,.72,.66):(r2<.8?vec3(.93,.90,.80):vec3(.70,.80,.62)))); } else if(st==9){ lay=${'${L_BRICK}'}; tint=vec3(1.04,.98,.95); }
    // ---- opening of this bay (centre, half size), recess depth, back type: 0 window 1 shopfront 2 balcony 3 jaali 4 curtain wall 5 door 6 roller shutter 7 brise-soleil
    vec2 oc=vec2(0.), oh=vec2(0.); float D=.16; int bt=0; float shade=0.; bool frame=false; float edge=min(u,Ln-u); bool has=Ln>1.7&&!parapet&&bw>1.1;
    if(st==0){ bt=7; oh=vec2(bw*.5-.16,sh*.5-.17); D=1.15; if(r1>.72){ bt=0; oh=vec2(bw*.5-.10,.75); oc.y=.15; D=.45; } if(fl<.5&&r3<.5){ oh.y=sh*.5-.12; D=2.2; bt=1; } }
    else if(st==5){ bt=4; oh=vec2(bw*.5-.03,sh*.5-.03); D=.05; }
    else if(st==4){ frame=true; if(fl<.5){ bt=1; oh=vec2(bw*.5-.23,sh*.5-.22); oc.y=-.22; D=2.3; } else { bt=0; oh=vec2(bw*.5-.32,.82); oc.y=.12; D=.40; if(r3<.35){ bt=2; oh=vec2(bw*.5-.25,sh*.5-.62); oc.y=.45; D=1.2; } } }
    else if(st==7){ if(hb<.30){ bt=6; oh=vec2(min(bw*.5-.4,1.9),min(2.,sh*.5-.3)); oc.y=-sh*.5+oh.y; D=.14; if(fl>.5) has=false; } else { bt=0; oh=vec2(bw*.5-.6,.42); oc.y=sh*.5-.95; D=.06; } }
    else if(st==6){ if(mod(bi+floor(r1*2.),2.)<.5){ bt=2; oh=vec2(bw*.5-.16,sh*.5-.60); oc.y=.46; D=1.45; } else { bt=0; oh=vec2(.78,.68); oc.y=.18; D=.14; shade=.40; } }
    else if(st==9){ frame=true; bt=0; oh=vec2(bw*.5-.55,.78); oc.y=.22; D=.42; if(hf<.22){ bt=3; oh=vec2(bw*.5-.35,sh*.5-.5); oc.y=0.; D=.30; } }
    else { // houses 1 2 3 8
      float ww=st==8?.50:mix(.62,.95,bh1(vec2(seed*211.,4.))); oh=vec2(min(ww,bw*.5-.35),.66); oc=vec2((hb-.5)*max(0.,bw-2.*ww-.9),.10); D=.15; shade=.45;
      if(fl<.5&&hb<.24&&Ln>5.){ bt=5; oh=vec2(.52,1.08); oc=vec2(0.,-sh*.5+1.08); D=.20; shade=.75; }
      else if(fl>.5&&hb>.62&&st!=8&&Ln>6.){ bt=2; oh=vec2(bw*.5-.14,sh*.5-.58); oc=vec2(0.,.42); D=1.25; shade=0.; }
      else if(hb>.44&&hb<.54){ bt=3; oh=vec2(.42,sh*.5-.35); oc=vec2(0.); D=.12; shade=0.; }
      else if(hc<.10) has=false; if(st==8&&hc<.38) has=false; }
    if(Ln<3.2&&bt!=4&&bt!=7&&hc<.55) has=false;
    float od=has?boxD(p-oc,oh):1.; vec2 q=p-oc; float A=1.-smoothstep(-fw*.5,fw*.5,od);        // coverage of the opening
    // ---- wall surface
    float is=gfxInvS[lay]; vec2 wuv=vec2(u,v)*is+vec2(r1,floor(r2*8.)/8.); vec2 dx=dFdx(wuv), dy=dFdy(wuv); Srf w=gfxTapG(lay,wuv,dx,dy);
    vec3 alb=w.a*tint; vec3 nt=w.n; float ro=w.r, ao=w.o; float slab=0.;
    if(frame||st==1){ float bd=min(p.y+sh*.5,sh*.5-p.y); float ths=frame?.26:.11; float col=frame?bw*.5-abs(p.x):9.; float fd=min(bd-ths,col-(st==4?.23:.20)); slab=1.-smoothstep(-fw*.5,fw*.5,fd); if(slab>.01){ Srf c=gfxTapG(${'${L_KERB}'},wuv*.55,dx*.55,dy*.55); vec3 ca=c.a*(st==4?vec3(1.10,1.07,1.01):vec3(1.02)); alb=mix(alb,ca,slab); nt=mix(nt,c.n,slab); ro=mix(ro,c.r,slab); ao*=mix(1.,.80,smoothstep(.07,0.,abs(fd))*(1.-slab)); } }
    if(st==7){ float rb=sin(u*25.13); nt=normalize(vec3(cos(u*25.13)*.55*clamp(1.-fw*6.,0.,1.),0.,1.)); alb=vec3(.60)*tint*(.88+.10*rb); ro=.48; sMetal=.35; ao=.9; }
    if(parapet){ float cap=smoothstep(H-.10-fw,H-.10,v); alb=mix(alb,alb*1.12,cap); }
    // weathering: streaks from the parapet and sills, splash zone, large soft variation
    { float n1=texture(gfxNoise,vec2(u*.23+seed*7.,v*.018+seed)).g, n2=texture(gfxNoise,vec2(u,v)*.031+seed*3.).r; float top=smoothstep(3.4,0.,H-v); float str=smoothstep(.50,.74,n1)*(.25+.75*top); if(has&&bt!=4) str=max(str,smoothstep(.46,.68,n1)*smoothstep(1.1,0.,-q.y-oh.y)*step(q.y,-oh.y)*step(abs(q.x),oh.x+.1)*.8);
      float k=st==0?.50:(st==5?.05:(st==8?.55:.34)); alb*=1.-k*str; alb*=mix(.86,1.10,n2); alb=mix(alb,alb*vec3(.66,.58,.46),smoothstep(.75,0.,v)*(.45+.4*n1)); }
    float mask=1.;
    // chajja (sun shade) over windows: lighter lip, contact darkening and its cast shadow on the wall
    if(has&&shade>0.){ float ys=oc.y+oh.y+.10; float hx=oh.x+.22; float lip=boxD(p-vec2(oc.x,ys+.045),vec2(hx,.05)); float l=1.-smoothstep(-fw*.5,fw*.5,lip); alb=mix(alb,vec3(.44,.43,.40)*mix(vec3(1.),tint,.5),l); if(l>.5) nt=vec3(0.,.25,.97);
      if(p.y<ys&&sd.z>0.&&sd.y>0.){ float t=(ys-p.y)/sd.y; float zz=t*sd.z; float xx=p.x+t*sd.x-oc.x; float s=smoothstep(shade+.03+fw,shade-.03,zz)*smoothstep(hx+.05,hx-.05,abs(xx)); mask*=1.-s*(1.-l); } ao*=1.-.45*smoothstep(.5,0.,ys-p.y)*step(p.y,ys)*step(abs(p.x-oc.x),hx); }
    vec3 nw=vec3(nt.xy,nt.z); vec3 em=vec3(0.); float metal=sMetal;
    // ---- inside the opening
    if(A>.003){
      vec3 o=vec3(q,0.); vec3 hN=vec3(0.,0.,1.); vec3 hp; bool back=true; float DD=D;
      #if NUM_DIR_LIGHTS > 1
        vec3 iv=1./vec3(abs(vt.x)<1e-4?1e-4:vt.x,abs(vt.y)<1e-4?1e-4:vt.y,vt.z); float tx=(sign(vt.x)*oh.x-q.x)*iv.x, ty=(sign(vt.y)*oh.y-q.y)*iv.y, tz=DD*iv.z; float th=max(min(tx,min(ty,tz)),0.); hp=o+vt*th;
        if(bt!=4&&(tz>tx||tz>ty)){ back=false; hN=tx<ty?vec3(-sign(vt.x),0.,0.):vec3(0.,-sign(vt.y),0.); }
      #else
        hp=vec3(q,DD);
      #endif
      vec3 ia=alb, in3=hN; float ir=.85, io=1., im=0.; vec3 ie=vec3(0.); vec3 lt=vec3(1.,.80,.55); float lit=step(bh1(vec2(hc*77.,hb*31.)),st==4?.50:(st==5?.34:.36))*gNight*(.45+.55*bh1(vec2(hc*19.,hb*3.))); lt=mix(lt,vec3(.86,.95,1.),step(.6,bh1(vec2(hc,3.)))); 
      float dep=clamp(hp.z/max(DD,.05),0.,1.);
      if(!back){ ia=w.a*tint; if(st==4||st==9||st==0) ia=vec3(.36,.35,.32); if(lay==${'${L_BRICK}'}&&!frame) ia=mix(ia,vec3(.40,.39,.36),.5); io=mix(.85,.42,dep); if(bt==1||bt==2) ie+=lt*lit*.10*dep; }
      else {
        vec2 b=hp.xy; float fa=max(fw,.004); vec3 glass=vec3(.018,.024,.026); float gm=0.; bool room=false;
        if(bt==0||bt==7){ // framed window; brise-soleil cells have a painted panel below the glazing
          float bot=bt==7?-oh.y+.85:-oh.y; float np=max(2.,floor(oh.x*2./.85+.5)); if(bt==0&&oh.x<1.05) np=2.; float cw=oh.x*2./np; float cx=(fract((b.x+oh.x)/cw)-.5)*cw; float d=min(cw*.5-abs(cx)-.028,min(oh.y-b.y-.04,b.y-bot-.04)); d=min(d,oh.x-abs(b.x)-.04); if(bt==7) d=min(d,abs(b.y-(oh.y-.55))-.025); float g=smoothstep(-fa,fa,d);
          vec3 fc=st==0?vec3(.20,.16,.12):(st==1||st==9?vec3(.10,.075,.05):(r3<.5?vec3(.52,.52,.50):vec3(.16,.11,.07))); if(bt==7&&b.y<bot){ g=0.; float pk=bh1(vec2(hc*13.,hb*7.)); fc=pk<.10?vec3(.42,.06,.045):(pk<.18?vec3(.55,.40,.05):(pk<.25?vec3(.06,.20,.12):(pk<.30?vec3(.05,.12,.28):vec3(.33,.32,.29)))); }
          room=g>.5; ia=mix(fc,glass,g); ir=mix(.55,.07,g); gm=g; if(st==8||st==1||st==2||st==3){ float gr=smoothstep(.012+fa,.012,abs(fract(b.y/.14)-.5)*.14)*.0+smoothstep(.010+fa,.010-fa*.2,abs((fract(b.x/.13)-.5)*.13)); gr*=clamp(1.-fw*14.,0.,1.); ia=mix(ia,vec3(.10),gr*.8*g); ir=mix(ir,.6,gr*g); }
          io=mix(.55,.92,smoothstep(0.,.35,oh.y-b.y)); 
        } else if(bt==1){ // shop front behind the verandah: glazing, shutters, fascia sign
          float sy=oh.y-.75; float cw=oh.x*2./3.; float cx=(fract((b.x+oh.x)/cw)-.5)*cw; if(b.y>sy){ float h=bh1(vec2(hb*91.,seed)); vec3 sc=.5+.5*cos(6.283*(h+vec3(0.,.33,.67))); sc=mix(sc*sc,vec3(.75),step(.75,h))*.55; float ty2=(b.y-sy-.36)/.24; float gl=step(abs(ty2),.55)*step(.35,texture(gfxNoise,vec2(b.x*.45+hb*9.,.3+floor(ty2*3.)*.13)).b)*step(abs(b.x),oh.x*.62)*clamp(1.-fw*5.,0.,1.); ia=mix(sc,vec3(.80,.78,.72),gl); ie+=ia*gNight*1.1; ir=.45; }
          else if(st==4&&bh1(vec2(bi+seed*3.,floor((b.x+oh.x)/cw)))<.30-.16*gNight){ ia=vec3(.34,.36,.37)*(.8+.2*sin(b.y*62.*clamp(1.-fw*8.,0.,1.))); ir=.5; im=.4; }
          else { float g=smoothstep(-fa,fa,min(cw*.5-abs(cx)-.03,b.y+oh.y-.12)); ia=mix(vec3(.28),glass,g); ir=mix(.5,.06,g); gm=g; room=g>.5; lit=max(lit,step(hb,.8)*gNight); }
          io=.55;
        } else if(bt==2){ // balcony: wall with a glazed door behind the parapet
          float d=min(.85-abs(b.x+(hb-.5)*.9),oh.y-.22-b.y); float g=smoothstep(-fa,fa,d); float fr=smoothstep(fa,-fa,abs(abs(b.x+(hb-.5)*.9)-.42)-.03); ia=mix(tint*w.a*.95,mix(glass,vec3(.25,.18,.12),fr),g); ir=mix(.85,.08,g*(1.-fr)); gm=g*(1.-fr); room=gm>.5; io=.62; ie+=lt*lit*.05; }
        else if(bt==5){ vec2 c=abs(fract((b+oh)/vec2(.52,.72))-.5)*vec2(.52,.72); float pn=smoothstep(.03,.0,abs(max(c.x-.20,c.y-.29))); ia=mix(vec3(.20,.095,.045),vec3(.12,.07,.04),r3)*(1.-.35*pn); ir=.42; }
        else if(bt==6){ float s=sin(b.y*48.); s*=clamp(1.-fw*7.,0.,1.); ia=vec3(.30,.34,.36)*(.85+.15*s); in3=normalize(vec3(0.,cos(b.y*48.)*.4*clamp(1.-fw*7.,0.,1.),1.)); ir=.45; im=.5; }
        else if(bt==4){ float sp=smoothstep(fa,-fa,b.y+oh.y-.85); vec3 gt=r2<.4?vec3(.10,.17,.20):(r2<.75?vec3(.13,.16,.18):vec3(.09,.14,.12)); ia=mix(gt,gt*.75,sp); ir=mix(.05,.16,sp); im=.82; gm=1.-sp; room=false; io=1.; float wob=texture(gfxNoise,vec2(bi*.37+seed,fl*.21)).b-.5; in3=normalize(vec3(wob*.018+(hc-.5)*.012,(hb-.5)*.014,1.)); lit*=1.-sp; }
        if(bt==3){ // jaali: perforated screen in the wall plane
          vec2 c=(fract(q/.22)-.5)*.22; float hs=.075-max(abs(c.x),abs(c.y)); if(st==1||st==8) hs=.075-(abs(c.x)+abs(c.y)); float g=smoothstep(-fa,fa,hs); g=mix(g,.42,smoothstep(.05,.16,fw)); ia=mix(vec3(.40,.385,.35),vec3(.012),g); in3=vec3(0.,0.,1.); ir=.9; io=mix(1.,.5,g); hp.z=0.; ie+=lt*lit*.25*g; }
        #if NUM_DIR_LIGHTS > 2
        if(room&&gm>.5&&fw<.05){ // interior room, 3.4 m deep, seen through the glass
          vec3 R=vec3(1.7,1.35,3.4); vec3 ro=vec3((fract((b.x+hc*3.)/3.4)-.5)*3.4,clamp(b.y,-1.3,1.3),0.); vec3 ir3=1./vec3(abs(vt.x)<1e-3?1e-3:vt.x,abs(vt.y)<1e-3?1e-3:vt.y,vt.z); vec3 tt=(vec3(sign(vt.x),sign(vt.y),1.)*vec3(R.xy,R.z)-ro)*ir3; float t=min(tt.x,min(tt.y,tt.z)); vec3 h=ro+vt*t; vec3 wc=mix(vec3(.55,.50,.42),vec3(.45,.50,.50),hc); if(t==tt.y) wc=vt.y<0.?vec3(.22,.16,.11):vec3(.62); if(t==tt.z){ wc*=.8; if(boxD(h.xy-vec2(.5-hc,-.55),vec2(.7,.5))<0.) wc=vec3(.16,.10,.07); }
          float cur=smoothstep(.02,-.02,oh.x-abs(b.x)-.28*bh1(vec2(hc,5.))*2.); vec3 cc=mix(vec3(.55,.50,.42),vec3(.40,.22,.16),hb)*(.8+.2*sin(b.x*46.)); float fall=1./(1.+.35*t*t); ia+=wc*.030*fall*(1.-gNight); ie+=mix(wc*(.35+.65*fall),cc*.7,cur)*lt*lit*.60; ia=mix(ia,cc*.30,cur*.8); }
        else
        #endif
        ie+=lt*lit*gm*(.18+.12*bh1(vec2(hc,8.)))*(st==5?.55:1.)*(.75+.5*clamp((b.y+oh.y)/(2.*oh.y),0.,1.));
      }
      // sun inside the recess: does the ray towards the sun leave through the opening?
      float im1=1.; if(D>.08&&bt!=3&&bt!=4){ if(sd.z<=.01) im1=0.; else { vec2 e=hp.xy+sd.xy*(hp.z/sd.z); im1=1.-smoothstep(-.02,.03+fw,boxD(e,oh)); } }
      if(bt==2||bt==1||bt==7) io*=mix(1.,.72,dep);
      alb=mix(alb,ia,A); nw=normalize(mix(nw,in3,A)); ro=mix(ro,ir,A); ao=mix(ao,io,A); em=mix(em,ie,A); metal=mix(metal,im,A); mask=mix(mask,im1,A);
    }
    // far away the pattern dissolves into its average instead of shimmering
    { float k=smoothstep(.55,1.9,fw); vec3 av=mix(w.a*tint*.92,vec3(.10,.11,.12),has?clamp(oh.x*oh.y*4./(bw*sh),0.,.8)*(st==5?.3:.62):0.); alb=mix(alb,av,k); ro=mix(ro,.7,k); nw=normalize(mix(nw,vec3(0.,0.,1.),k)); mask=mix(mask,.82,k); em=mix(em,vec3(1.,.8,.55)*gNight*.035,k); }
    sN=normalize(T*nw.x+vec3(0.,1.,0.)*nw.y+N*max(nw.z,.0)); if(nw.z<.3) sN=normalize(sN+N*.15);
    sAlb=alb; sRough=ro; sMetal=metal; sAO=ao; sEm=em; gfxSunMask=mask;
    sAlb*=mix(1.,.72,gWet*.8*(1.-A)); sRough=mix(sRough,min(sRough,.45),gWet*.5*(1.-A));
  }
  diffuseColor.rgb=sAlb; totalEmissiveRadiance+=sEm;
}
`;
