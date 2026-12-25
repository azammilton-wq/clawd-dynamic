// Shared GLSL. FX(n) is 1.0 when effect number n in effects.js is switched on.
export const HEAD = /* glsl */`
precision highp float; precision highp int; precision highp sampler3D; precision highp sampler2DArray; precision highp isampler2D; precision highp usampler2D;
uniform vec4 fxv[26]; uniform float uTime, uFrame; uniform vec2 uRes; uniform vec3 uEye;
#define FX(n) fxv[(n)/4][(n)%4]
#define ON(n) (FX(n)>.5)
const float PI=3.14159265;
float sat(float x){return clamp(x,0.,1.);} vec3 sat3(vec3 x){return clamp(x,0.,1.);} float sq(float x){return x*x;}
float lum(vec3 c){return dot(c,vec3(.2126,.7152,.0722));}
float h11(float p){p=fract(p*.1031);p*=p+33.33;p*=p+p;return fract(p);}
float h12(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}
float h13(vec3 p){p=fract(p*.1031);p+=dot(p,p.zyx+31.32);return fract((p.x+p.y)*p.z);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(mix(h13(i),h13(i+vec3(1,0,0)),f.x),mix(h13(i+vec3(0,1,0)),h13(i+vec3(1,1,0)),f.x),f.y),mix(mix(h13(i+vec3(0,0,1)),h13(i+vec3(1,0,1)),f.x),mix(h13(i+vec3(0,1,1)),h13(i+vec3(1,1,1)),f.x),f.y),f.z);}
float fbm(vec3 p){return vn(p)*.5+vn(p*2.03+7.)*.27+vn(p*4.1+3.)*.15+vn(p*8.3)*.08;}
float ign(vec2 p){return fract(52.9829189*fract(dot(p+5.588238*mod(uFrame,32.),vec2(.06711056,.00583715))));}
mat3 basis(vec3 n){float s=n.z>=0.?1.:-1.,a=-1./(s+n.z),b=n.x*n.y*a;return mat3(vec3(1.+s*n.x*n.x*a,s*b,-s*n.x),vec3(b,s+n.y*n.y*a,-n.y),n);}
vec2 equi(vec3 d){return vec2(atan(d.z,d.x)/(2.*PI)+.5,asin(clamp(d.y,-1.,1.))/PI+.5);}
vec3 unequi(vec2 u){float a=(u.x-.5)*2.*PI,b=(u.y-.5)*PI;return vec3(cos(b)*cos(a),sin(b),cos(b)*sin(a));}
`;

// Sun, shadow cascades, lamps and baked probes
export const LIGHT = lampCount => /* glsl */`
uniform vec3 uSun,uSunCol,uGnd,uGMin; uniform ivec3 uGDim; uniform float uGStep,uLampK,uEmiK; uniform int uPreset;
uniform sampler3D uProbes; uniform sampler2D uShadow; uniform mat4 uCasc[3]; uniform vec3 uCascTex; // metres per texel
uniform vec4 uLP[${lampCount}]; uniform vec4 uLC[${lampCount}];
vec4 probe(vec3 p,int slot){vec3 g=clamp((p-uGMin)/uGStep,vec3(0),vec3(uGDim-1));float D=float(uGDim.z+2);return textureLod(uProbes,vec3((g.xy+.5)/vec2(uGDim.xy),(float(slot)*D+g.z+1.5)/(D*21.)),0.);}
vec3 shE(vec3 p,vec3 n,int s){vec4 v=vec4(1,n);if(!ON(94))v.z=max(v.z,-.1);vec3 e=max(vec3(dot(probe(p,s),v),dot(probe(p,s+1),v),dot(probe(p,s+2),v)),0.);return ON(94)?e:e*(1.-.75*sat(-n.y+.25));}
// Irradiance from the path-traced probes: light straight from the sky, and light that bounced off something
vec3 indirectE(vec3 p,vec3 n){
  if(!ON(19))return vec3(0);
  vec3 q=ON(17)?p+n*uGStep*(ON(28)?.55:.0):vec3(5.,3.,4.); int s=uPreset*6;
  vec3 sky=shE(q,n,s),bo=shE(q,n,s+3);
  if(!ON(96))sky=vec3(lum(sky)); if(!ON(14))bo=vec3(lum(bo));
  if(!ON(11)){bo=vec3(0);sky=vec3(lum(uGnd)*.8);}
  return sky+bo;}
float lampSeen(vec3 p,vec3 n,int i){return ON(28)?probe(p+n*uGStep*.5,18+i/4)[i%4]:1.;}
float lampAtt(int i,float d){return ON(93)?1./max(d*d,sq(uLP[i].w)):.45*sat(1.6-d*.1);}
float shTap(vec2 uv,float z){return step(z,textureLod(uShadow,uv,0.).r);}
float shadowRaw(vec3 p){vec4 c=uCasc[2]*vec4(p,1);vec3 q=c.xyz*.5+.5;if(any(greaterThan(abs(c.xyz),vec3(.995))))return 1.;return shTap(vec2((q.x+2.)/3.,q.y),q.z-.0025);}
float shadow(vec3 p,vec3 n,float noise){
  int c=2; if(ON(22)){for(int i=0;i<3;i++){vec3 t=(uCasc[i]*vec4(p,1)).xyz;if(all(lessThan(abs(t),vec3(.94)))){c=i;break;}}}
  float tx=uCascTex[c]; float sl=1.-sat(dot(n,uSun));
  vec3 o=ON(27)?p+n*tx*(1.2+2.2*sl)+uSun*tx*1.5:p-uSun*tx*.2;
  vec4 h=uCasc[c]*vec4(o,1);vec3 q=h.xyz*.5+.5; if(any(greaterThan(abs(h.xyz),vec3(1.))))return 1.;
  vec2 uv=vec2((q.x+float(c))/3.,q.y),px=vec2(1./3.,1.)/(tx*1024.);
  vec2 lo=vec2((float(c)+.002)/3.,.002),hi=vec2((float(c)+.998)/3.,.998);
  float r=.055; const float RANGE=44.;
  if(ON(92)){float b=0.,k=0.;for(int i=0;i<8;i++){float a=(float(i)+noise)*2.399963,d=sqrt((float(i)+.5)/8.)*.34;float z=textureLod(uShadow,clamp(uv+vec2(cos(a),sin(a))*d*px,lo,hi),0.).r;if(z<q.z-.0006){b+=z;k++;}}
    if(k<.5)return 1.; r=clamp((q.z-b/k)*RANGE*.055,.006,.34);}
  if(!ON(23))return shTap(uv,q.z);
  float s=0.;for(int i=0;i<16;i++){float a=(float(i)+noise)*2.399963,d=sqrt((float(i)+.5)/16.)*r;s+=shTap(clamp(uv+vec2(cos(a),sin(a))*d*px,lo,hi),q.z);}
  s/=16.; if(!ON(29))s=step(.5,s); if(!ON(30))s=mix(.4,1.,s); return s;}
`;

// Reflection and path rays against a simplified copy of the whole shop
export const RAYS = (structs, intersect) => /* glsl */`
#define BVH_STACK_DEPTH 60
${structs}
${intersect}
uniform BVH uBvh; uniform sampler2D uTriCol; uniform float uBvhOk;
bool hitScene(vec3 o,vec3 d,out vec3 p,out vec3 n,out vec4 c){uvec4 f=uvec4(0u);vec3 fn=vec3(0),b=vec3(0);float s=1.,t=0.;
  if(!bvhIntersectFirstHit(uBvh,o,d,f,fn,b,s,t))return false; p=o+d*t;n=normalize(fn);if(dot(n,d)>0.)n=-n;c=textureSampleBarycoord(uTriCol,b,f.xyz);return true;}
vec3 lightAt(vec3 p,vec3 n,vec4 c){vec3 e=uSunCol*sat(dot(n,uSun))*shadowRaw(p+n*.03);
  for(int i=0;i<LAMPN;i++){vec3 L=uLP[i].xyz-p;float d=length(L);e+=uLC[i].rgb*uLC[i].w*uLampK*sat(dot(n,L/d))*lampAtt(i,d)*lampSeen(p,n,i);}
  return c.rgb*c.a*uEmiK+c.rgb/PI*e;}
`;

// Photographed or computed sky, stored as a mip-mapped panorama
export const ENV = /* glsl */`
uniform sampler2D uEnv; uniform samplerCube uLocal;
vec3 envMap(vec3 d,float rough){return textureLod(uEnv,equi(d),rough*6.5).rgb;}
`;
