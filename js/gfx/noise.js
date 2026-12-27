// Tileable procedural noise for the texture baker (GLSL ES 3.0, integer hashing so it is identical on every GPU).
export const NOISE = /* glsl */`
uvec3 pcg3(uvec3 v){ v=v*1664525u+1013904223u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; v^=v>>16u; v.x+=v.y*v.z; v.y+=v.z*v.x; v.z+=v.x*v.y; return v; }
vec3 h33(ivec3 p){ return vec3(pcg3(uvec3(p)))*(1./4294967295.); }
vec3 h23(ivec2 p, int s){ return h33(ivec3(p,s)); }
float h21(ivec2 p, int s){ return h33(ivec3(p,s)).x; }
ivec2 wrap(ivec2 p, ivec2 per){ return ivec2(p.x - per.x*int(floor(float(p.x)/float(per.x))), p.y - per.y*int(floor(float(p.y)/float(per.y)))); }
vec2 q5(vec2 f){ return f*f*f*(f*(f*6.-15.)+10.); }
// gradient noise, -1..1, p in cells, tiles after per cells
float gnoise(vec2 p, ivec2 per, int s){
  ivec2 i=ivec2(floor(p)); vec2 f=p-vec2(i), u=q5(f); float r[4];
  for(int k=0;k<4;k++){ ivec2 o=ivec2(k&1,k>>1); float a=h21(wrap(i+o,per),s)*6.2831853; r[k]=dot(vec2(cos(a),sin(a)),f-vec2(o)); }
  return mix(mix(r[0],r[1],u.x),mix(r[2],r[3],u.x),u.y)*1.41;
}
float vnoise(vec2 p, ivec2 per, int s){
  ivec2 i=ivec2(floor(p)); vec2 f=p-vec2(i), u=q5(f);
  return mix(mix(h21(wrap(i,per),s),h21(wrap(i+ivec2(1,0),per),s),u.x),mix(h21(wrap(i+ivec2(0,1),per),s),h21(wrap(i+ivec2(1,1),per),s),u.x),u.y);
}
// fbm in uv space (0..1 tile), n = base cells per tile, result about -1..1
float fbm(vec2 uv, ivec2 n, int oct, int s){ float a=.5,r=0.; for(int i=0;i<oct;i++){ r+=a*gnoise(uv*vec2(n),n,s+i*17); n*=2; a*=.5; } return r*1.35; }
float fbm(vec2 uv, int n, int oct, int s){ return fbm(uv,ivec2(n),oct,s); }
float ridged(vec2 uv, ivec2 n, int oct, int s){ float a=.5,r=0.; for(int i=0;i<oct;i++){ float g=1.-abs(gnoise(uv*vec2(n),n,s+i*17)); r+=a*g*g; n*=2; a*=.5; } return r; }
// worley: x F1, y F2, z cell random, w distance to the cell edge
vec4 worley(vec2 uv, ivec2 n, float jit, int s){
  vec2 p=uv*vec2(n); ivec2 i=ivec2(floor(p)); vec2 f=p-vec2(i); float d1=9.,d2=9.; vec2 mr=vec2(0.); ivec2 mo=ivec2(0); float id=0.;
  for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ ivec2 o=ivec2(x,y); vec3 h=h23(wrap(i+o,n),s); vec2 r=vec2(o)+.5+(h.xy-.5)*jit-f; float d=dot(r,r); if(d<d1){d2=d1;d1=d;mr=r;mo=o;id=h.z;} else if(d<d2) d2=d; }
  float e=9.;
  for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++){ ivec2 o=mo+ivec2(x,y); vec3 h=h23(wrap(i+o,n),s); vec2 r=vec2(o)+.5+(h.xy-.5)*jit-f; if(dot(mr-r,mr-r)>1e-5) e=min(e,dot(.5*(mr+r),normalize(r-mr))); }
  return vec4(sqrt(d1),sqrt(d2),id,e);
}
float sq(float x){ return x*x; }
float lin(float a,float b,float x){ return clamp((x-a)/(b-a),0.,1.); }
`;
