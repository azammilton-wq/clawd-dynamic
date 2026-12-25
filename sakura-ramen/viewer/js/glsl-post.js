// Full-screen passes: sky, occlusion, fog, camera and film.
export const QUAD = `in vec3 position; out vec2 uv; void main(){uv=position.xy*.5+.5;gl_Position=vec4(position.xy,0,1);}`;
const O = `in vec2 uv; layout(location=0) out vec4 o;\n`;

export const SKY = /* glsl */`
uniform vec3 uSkySun,uTop,uHor; uniform float uSkyK; uniform vec3 uGndC;
vec2 sphere(vec3 o,vec3 d,float r){float b=dot(o,d),c=dot(o,o)-r*r,h=b*b-c;if(h<0.)return vec2(1e9,-1e9);h=sqrt(h);return vec2(-b-h,-b+h);}
// Single scattering through a real-sized atmosphere: Rayleigh gives blue and red, Mie gives the white halo
vec3 air(vec3 d){
  const float R0=6360e3,R1=6420e3;vec3 o=vec3(0,R0+900.,0);d.y=max(d.y,.004);d=normalize(d);float far=sphere(o,d,R1).y;
  vec3 br=vec3(5.8,13.5,33.1)*1e-6*FX(34);float bm=9e-6*FX(35),ds=far/14.;vec3 sr=vec3(0),sm=vec3(0);float dr=0.,dm=0.;
  for(int i=0;i<14;i++){vec3 p=o+d*ds*(float(i)+.5);float h=length(p)-R0,hr=exp(-h/8000.)*ds,hm=exp(-h/1200.)*ds;dr+=hr;dm+=hm;
    float t1=sphere(p,uSkySun,R1).y/5.,lr=0.,lm=0.;for(int k=0;k<5;k++){vec3 q=p+uSkySun*t1*(float(k)+.5);float hh=max(length(q)-R0,0.);lr+=exp(-hh/8000.)*t1;lm+=exp(-hh/1200.)*t1;}
    vec3 a=exp(-(br*(dr+lr)+bm*1.1*(dm+lm)));sr+=a*hr;sm+=a*hm;}
  float mu=dot(d,uSkySun),g=.78;float pr=3./(16.*PI)*(1.+mu*mu),pm=3./(8.*PI)*((1.-g*g)*(1.+mu*mu))/((2.+g*g)*pow(1.+g*g-2.*g*mu,1.5));
  return 17.*(sr*br*pr+sm*bm*pm);}
vec3 skyBase(vec3 d){vec3 g=mix(uHor,uTop,pow(sat(d.y*1.5),.6));if(!ON(34))g=vec3(lum(g));return air(d)*uSkyK+g*(uPreset==2?.9:.38);}
vec3 fogCol(vec3 d){return ON(99)?mix(uHor,skyBase(normalize(vec3(d.x,.035,d.z))),.38)*(uPreset==0?.74:.80):vec3(.50,.52,.50)*(uPreset==2?.25:1.4);}
float ridge(float a,float f,float s){return vn(vec3(a*f,s,0))*.55+vn(vec3(a*f*2.7,s,4))*.27+vn(vec3(a*f*7.1,s,9))*.12+vn(vec3(a*f*19.,s,2))*.05;}
vec3 skyFull(vec3 d,bool land){
  vec3 c=skyBase(d); float mu=dot(d,uSkySun);
  if(uPreset!=2)c+=smoothstep(.99985,.99994,mu)*vec3(60,48,34)*(uPreset==1?vec3(1.,.55,.28):vec3(1));
  if(uPreset==2&&d.y>0.){vec3 q=d*170.;vec3 i=floor(q);float s=h13(i);c+=step(.9965,s)*smoothstep(.42,.0,length(fract(q)-.5))*vec3(.9,.9,1.1)*smoothstep(.05,.5,d.y)*1.2;}
  { float cl=fbm(vec3(d.xz/(abs(d.y)+.12)*1.5+uTime*.004,3.));float k=smoothstep(.50,.78,cl)*smoothstep(.03,.25,d.y)*.55;c=mix(c,(skyBase(normalize(vec3(d.x,.12,d.z)))+uSunCol*(uPreset==2?.10:.16)),k); }
  if(!land)return d.y<0.?mix(fogCol(d),uGndC,sat(-d.y*3.)):c;
  float a=atan(d.x,-d.z),e=asin(clamp(d.y,-1.,1.)); vec3 fc=fogCol(d);
  vec3 lit=uSunCol*.05+uHor*.10;
  // Mount Fuji, then three nearer ridges
  { float x=(a-.80)/.44,h=.27*pow(sat(1.-abs(x)),1.75);h=min(h,.228+.006*vn(vec3(a*60.,1,1)))+.006*(ridge(a,18.,3.)-.5)*sat(1.-abs(x)); if(e<h){float sn=smoothstep(.135,.155,e+.030*(vn(vec3(a*46.,e*9.,1))-.5)+.018*(vn(vec3(a*120.,e*24.,5))-.5));vec3 m=mix(vec3(.17,.20,.24),vec3(.92,.94,1.),sn)*(lit*4.2)*(.75+.35*sat(sign(uSkySun.x)*-x+.5));
      float k=ON(36)?.40:.0; m=mix(m,fc*mix(vec3(1),vec3(.80,.93,1.18),FX(34)),k); if(ON(40))m=mix(m,vec3(lum(fc))*.9+fc*.1,.18); c=m;} }
  for(int i=0;i<3;i++){float f=float(i),h=.085-.030*f+(.060-.012*f)*(ridge(a+f*3.,3.2+f*1.6,f*7.+2.)-.5)*2.;if(e<h){vec3 m=mix(vec3(.10,.17,.10),vec3(.36,.20,.23),smoothstep(.55,.7,vn(vec3(a*55.,e*60.,f))))*lit*3.4*(.7+.6*vn(vec3(a*40.,e*50.,f)));float k=ON(36)?.52-.17*f:0.;m=mix(m,fc*mix(vec3(1),vec3(.80,.93,1.15),FX(34)),k);if(ON(40))m=mix(m,vec3(lum(fc))*.85+fc*.15,.16-.04*f);c=m;}}
  if(ON(37)){float f=smoothstep(.075,-.02,e+.035*(fbm(vec3(a*6.,e*22.,uTime*.02))-.5));c=mix(c,fc,f*.96);}
  if(e<.0)c=mix(c,mix(fc,fc*.62+uHor*.12,sat(-e*1.5)),smoothstep(0.,-.05,e))*(ON(37)?1.:.8);
  return c;}
`;
export const PANO = O + /* glsl */`uniform sampler2D uPhoto;uniform float uUsePhoto,uPhotoK;void main(){vec3 d=unequi(uv);vec3 c=skyFull(d,false);c=min(c,vec3(8));
  if(uUsePhoto>.5){vec3 h=min(texture(uPhoto,vec2(fract(uv.x+.25),uv.y)).rgb*uPhotoK,vec3(10));c=mix(c,h,.65);} o=vec4(c,1);}`;
export const BACK = O + /* glsl */`uniform mat4 uIVP;void main(){vec4 p=uIVP*vec4(uv*2.-1.,1,1);o=vec4(min(skyFull(normalize(p.xyz/p.w-uEye),true),vec3(60)),1);}`;

export const AO = O + /* glsl */`uniform sampler2D uDepth,uNor;uniform mat4 uIVP;uniform float uPr;uniform vec3 uFwd;
vec3 wp(vec2 u,float z){vec4 n=uIVP*vec4(u*2.-1.,.5,1);vec3 d=n.xyz/n.w-uEye;return uEye+d*(z/dot(d,uFwd));}
void main(){float z=texture(uDepth,uv).r;if(z<=0.){o=vec4(.5,.5,.5,1);return;}vec3 N=texture(uNor,uv).xyz,P=wp(uv,z)+N*.002*z,V=normalize(uEye-P);float j=ign(gl_FragCoord.xy),j2=fract(j*7.13+uFrame*.618);
  vec3 bn=vec3(0);float vis=0.;float R=.62,pr=R*uPr/z;
  for(int s=0;s<3;s++){float a=(float(s)+j)*PI/3.;vec2 d=vec2(cos(a),sin(a));vec3 sd=normalize(wp(uv+d*.01,z)-wp(uv,z));vec3 ax=normalize(cross(sd,V)),pn=N-ax*dot(N,ax);float pl=max(length(pn),1e-4);sd=normalize(sd-V*dot(sd,V));float gm=atan(dot(pn,sd),dot(pn,V));
    vec2 hc=vec2(-1);for(int k=0;k<2;k++){float sg=k==0?-1.:1.;for(int i=0;i<5;i++){float t=sq((float(i)+j2)/5.);vec2 u=uv+sg*d*max(t*pr,1.5/uRes.y)*vec2(uRes.y/uRes.x,1.);float zz=texture(uDepth,u).r;if(zz<=0.)continue;vec3 q=wp(u,zz)-P;float l=length(q);float c=mix(dot(q/l,V),-1.,sat(l/R*l/R));hc[k]=max(hc[k],c);}}
    float h0=-acos(clamp(hc.x,-1.,1.)),h1=acos(clamp(hc.y,-1.,1.));h0=gm+max(h0-gm,-PI/2.);h1=gm+min(h1-gm,PI/2.);
    vis+=pl*.25*((-cos(2.*h0-gm)+cos(gm)+2.*h0*sin(gm))+(-cos(2.*h1-gm)+cos(gm)+2.*h1*sin(gm)));float b=(h0+h1)*.5;bn+=V*cos(b)+sd*sin(b);}
  vis=sat(vis/3.);if(!ON(25))vis=1.;
  if(ON(24)){float s=0.;for(int i=0;i<8;i++){float a=(float(i)+j)*2.4,r=sqrt((float(i)+.5)/8.);vec2 u=uv+vec2(cos(a),sin(a))*r*.11*uPr/z*vec2(uRes.y/uRes.x,1.);float zz=texture(uDepth,u).r;if(zz<=0.)continue;vec3 q=wp(u,zz)-P;float l=length(q);s+=max(dot(N,q/l)-.12,0.)*step(l,.2);}vis*=pow(sat(1.-s/8.*1.9),1.4);}
  o=vec4(normalize(bn+N*.01)*.5+.5,vis);}`;
export const BLUR = O + /* glsl */`uniform sampler2D uSrc,uDepth;uniform vec2 uPx;void main(){float z=texture(uDepth,uv).r;vec4 s=vec4(0);float w=0.;for(int x=-2;x<=2;x++)for(int y=-2;y<=2;y++){vec2 u=uv+vec2(x,y)*uPx;float k=exp(-abs(texture(uDepth,u).r-z)*22./(z*.3+.2))+1e-4;s+=texture(uSrc,u)*k;w+=k;}o=s/w;}`;

export const PT = O + /* glsl */`uniform sampler2D uDepth,uNor,uPrevA;uniform mat4 uIVP;uniform vec3 uFwd;uniform float uCount;
vec4 S;float rnd(){S=fract(S*vec4(1.1031,1.0973,1.0859,1.1117)+.137);S+=dot(S,S.wzxy+33.33);return fract((S.x+S.y)*S.z);}
void main(){float z=texture(uDepth,uv).r;if(z<=0.){o=vec4(0);return;}vec3 N=texture(uNor,uv).xyz;vec4 n=uIVP*vec4(uv*2.-1.,.5,1);vec3 d0=n.xyz/n.w-uEye;vec3 P=uEye+d0*(z/dot(d0,uFwd))+N*(.004+.002*z);S=vec4(gl_FragCoord.xy*.0173,mod(uCount,997.)*.0137+.11,.371);rnd();rnd();
  vec3 c=vec3(0),t=vec3(1);vec3 p=P,nn=N;for(int b=0;b<3;b++){float u=rnd(),a=rnd()*2.*PI,r=sqrt(u);vec3 d=normalize(basis(nn)*vec3(r*cos(a),r*sin(a),sqrt(1.-u)));vec3 hp,hn;vec4 hc;if(!hitScene(p,d,hp,hn,hc)){vec3 k=d.y<0.?uGnd:mix(uHorS,uTopS,pow(sat(d.y*1.5),.6));if(!ON(96)&&b==0)k=vec3(lum(k));c+=t*k;break;}
    vec3 l=lightAt(hp,hn,vec4(hc.rgb,min(hc.a,2.)));t*=ON(14)?hc.rgb:vec3(lum(hc.rgb));c+=t/max(hc.rgb,.01)*l*(ON(11)?1.:0.);if(!ON(11))break;p=hp+hn*.004;nn=hn;}
  c=min(c*PI,vec3(20));vec4 h=texture(uPrevA,uv);o=vec4(uCount<.5?c:mix(h.rgb,c,1./(uCount+1.)),1);}`;

export const FOG = O + /* glsl */`uniform sampler2D uDepth;uniform mat4 uIVP;uniform vec3 uFwd;uniform float uFogK;
void main(){float z=texture(uDepth,uv).r;vec4 n=uIVP*vec4(uv*2.-1.,.5,1);vec3 d=normalize(n.xyz/n.w-uEye);float far=z<=0.?60.:z/dot(d,uFwd);float j=ign(gl_FragCoord.xy);
  float mu=dot(d,uSun),g=.62,ph=(1.-g*g)/(4.*PI*pow(1.+g*g-2.*g*mu,1.5))*.75+.03;vec3 c=vec3(0);float T=1.;float L=min(far,42.);const int S=22;vec3 amb=fogCol(d);
  for(int i=0;i<S;i++){float a=(float(i)+j)/float(S),b=(float(i)+1.+j)/float(S);float t=L*a*sqrt(a),dt=L*(b*sqrt(b)-a*sqrt(a));vec3 p=uEye+d*t;
    float hf=ON(37)?.10*exp(-max(p.y+.35,0.)*1.7)*(.35+1.3*vn(p*.8+vec3(uTime*.12,0,0)))*smoothstep(5.6,8.6,length((p.xz-vec2(2.85,0))*vec2(.72,1.))) :0.;float ds=.0075*uFogK+hf;
    float v=ON(39)?shadowRaw(p):1.;float sh=ON(32)?1.+5.*exp(-dot(p-vec3(4.6,2.6,.4),p-vec3(4.6,2.6,.4))*.09)*v:1.;
    vec3 li=(ON(31)?uSunCol*ph*v*sh*3.2:vec3(0))+amb*(ON(38)?.42:.0)+amb*hf*6.;float e=exp(-ds*dt);c+=T*li*(1.-e);T*=e;}
  // glow of each lamp in the air, solved exactly along the ray
  if(ON(31))for(int i=0;i<LAMPN;i++){vec3 q=uLP[i].xyz-uEye;float b=dot(q,d),h=sqrt(max(dot(q,q)-b*b,.012));float a=(atan((far-b)/h)+atan(b/h))/h;c+=uLC[i].rgb*uLC[i].w*uLampK*a*.0032*uFogK;}
  // steam over the bowls and stock pots
  if(ON(38))for(int i=0;i<6;i++){vec3 s=i<3?vec3(-2.85+1.68*float(i),1.24,.70):vec3(i==3?-2.7:i==4?-2.05:-.2,1.50,-1.70);float w=i<3?.05:.13,H=i<3?.55:1.0;vec2 a=s.xz-uEye.xz;float t=dot(a,d.xz)/dot(d.xz,d.xz);if(t<0.||t>far)continue;vec3 p=uEye+d*t;float y=(p.y-s.y)/H;if(y<0.||y>1.)continue;vec2 f=p.xz-s.xz;f.x+=.10*y*sin(y*5.-uTime*1.1+float(i));float r=w*(.7+1.9*y);float k=exp(-dot(f,f)/(r*r))*smoothstep(0.,.12,y)*sq(1.-y)*(.15+1.7*smoothstep(.3,.75,fbm(vec3(f*6./(.6+y),p.y*5.-uTime*.9)+float(i)*7.)));float e=exp(-k*(i<3?.75:.95));vec3 l=indirectE(p,-d)/PI*1.6+uSunCol*.05*shadowRaw(p)+uLC[1].rgb*uLampK*.12;c+=T*l*(1.-e);T*=e;}
  o=vec4(c,T);}`;
export const FOGMIX = O + /* glsl */`uniform sampler2D uSrc,uFogT;void main(){vec4 f=texture(uFogT,uv);o=vec4(texture(uSrc,uv).rgb*f.a+f.rgb,1);}`;

export const TAA = O + /* glsl */`uniform sampler2D uSrc,uHist,uDepth;uniform mat4 uIVP,uPrevVP;uniform float uReset;
void main(){vec3 c=textureLod(uSrc,uv,0.).rgb;if(!ON(91)||uReset>.5){o=vec4(c,1);return;}
  vec2 px=1./uRes;float zb=1e9;vec2 v=vec2(0);vec3 lo=c,hi=c,m1=vec3(0),m2=vec3(0);
  for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){vec2 u=uv+vec2(x,y)*px;vec3 s=textureLod(uSrc,u,0.).rgb;s/=1.+lum(s);m1+=s;m2+=s*s;vec4 d=textureLod(uDepth,u,0.);if(d.r>0.&&d.r<zb){zb=d.r;v=d.gb;}}
  if(zb>1e8){vec4 p=uIVP*vec4(uv*2.-1.,1,1);vec4 q=uPrevVP*vec4(p.xyz/p.w,1);v=uv-(q.xy/q.w*.5+.5);}
  m1/=9.;vec3 sd=sqrt(max(m2/9.-m1*m1,0.));vec2 hu=uv-v;c/=1.+lum(c);if(any(lessThan(hu,vec2(0)))||any(greaterThan(hu,vec2(1)))){o=vec4(c/(1.-lum(c)),1);return;}
  vec3 h=textureLod(uHist,hu,0.).rgb;h/=1.+lum(h);h=clamp(h,m1-sd*1.35,m1+sd*1.35);c=mix(h,c,.09);o=vec4(c/max(1.-lum(c),1e-3),1);}`;

export const MBLUR = O + /* glsl */`uniform sampler2D uSrc,uDepth;uniform float uShut;void main(){vec2 v=vec2(0);float b=0.;for(int x=-2;x<=2;x++)for(int y=-2;y<=2;y++){vec2 q=texture(uDepth,uv+vec2(x,y)*5./uRes).gb;if(dot(q,q)>b){b=dot(q,q);v=q;}}
  v*=uShut;float l=length(v*uRes);if(!ON(60)||l<.6){o=texture(uSrc,uv);return;}v*=min(1.,40./l);float j=ign(gl_FragCoord.xy);vec3 c=vec3(0);for(int i=0;i<14;i++)c+=textureLod(uSrc,uv+v*((float(i)+j)/14.-.5),0.).rgb;o=vec4(c/14.,1);}`;
export const DOF = O + /* glsl */`uniform sampler2D uSrc,uDepth;uniform float uFocus,uAper;float coc(vec2 u){float z=texture(uDepth,u).r;z=z<=0.?80.:z;return clamp(uAper*(z-uFocus)/z,-1.,1.);}
void main(){vec3 c=texture(uSrc,uv).rgb;if(!ON(51)||uAper<=0.){o=vec4(c,1);return;}float me=coc(uv),R=.028;float j=ign(gl_FragCoord.xy)*6.283;vec2 asp=vec2(uRes.y/uRes.x,1.);vec3 s=c;float w=1.;
  for(int i=0;i<52;i++){float r=sqrt((float(i)+.5)/52.),a=float(i)*2.399963+j*.15;vec2 u=uv+vec2(cos(a),sin(a))*r*R*asp;float k=coc(u);float rad=k>me+.02?min(abs(k),abs(me)):abs(k);float in_=smoothstep(r-.08,r+.02,rad);vec3 t=textureLod(uSrc,u,0.).rgb;if(ON(52))in_*=1.+min(lum(t),12.)*1.2;else{in_*=exp(-r*r*5.);t=min(t,vec3(1.5));}s+=t*in_;w+=in_;}
  o=vec4(s/w,1);}`;
export const DOWN = O + /* glsl */`uniform sampler2D uSrc;uniform vec2 uPx;uniform float uFirst;void main(){vec3 s=vec3(0);float w=0.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++){vec3 c=min(textureLod(uSrc,uv+vec2(x,y)*uPx,0.).rgb,vec3(40));float k=(2.-abs(float(x)))*(2.-abs(float(y)));if(uFirst>.5)k/=1.+lum(c);s+=c*k;w+=k;}o=vec4(s/w,1);}`;
export const UP = O + /* glsl */`uniform sampler2D uSrc,uAdd;uniform vec2 uPx;void main(){vec3 s=vec3(0);for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)s+=textureLod(uSrc,uv+vec2(x,y)*uPx,0.).rgb*(2.-abs(float(x)))*(2.-abs(float(y)));o=vec4(mix(textureLod(uAdd,uv,0.).rgb,s/16.,.62),1);}`;
export const EXPO = O + /* glsl */`uniform sampler2D uSrc,uPrevE;uniform float uDt;void main(){float s=0.,w=0.;for(int x=0;x<8;x++)for(int y=0;y<8;y++){vec2 u=(vec2(x,y)+.5)/8.;float k=.12+exp(-dot(u-vec2(.5,.45),u-vec2(.5,.45))*9.);s+=log(max(lum(textureLod(uSrc,u,0.).rgb),1e-3))*k;w+=k;}float a=exp(s/w);float p=texture(uPrevE,vec2(.5)).r;o=vec4(p<=0.||uDt>5.?a:mix(p,a,1.-exp(-uDt*1.6)));}`;

export const FINAL = O + /* glsl */`precision highp sampler3D;uniform sampler2D uSrc,uB0,uB1,uB2,uB3,uExp;uniform sampler3D uLut;uniform float uEV,uSunVis;uniform vec2 uSunUv;uniform vec3 uWB;
vec3 aces(vec3 v){v=mat3(.59719,.07600,.02840,.35458,.90834,.13383,.04823,.01566,.83777)*v;v=(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081);return sat3(mat3(1.60475,-.10208,-.00327,-.53108,1.10813,-.07276,-.07367,-.00605,1.07602)*v);}
vec3 enc(vec3 c){return mix(c*12.92,1.055*pow(max(c,1e-6),vec3(1./2.4))-.055,step(.0031308,c));}
vec3 hdr(vec2 u){return textureLod(uSrc,u,0.).rgb;}
void main(){vec2 q=uv-.5;float r2=dot(q,q);vec2 u=uv;if(ON(57))u=.5+q*(1.+.055*r2-.0100);
  vec3 c;if(ON(53)){vec2 k=(u-.5)*r2*.016;c=vec3(hdr(u+k).r,hdr(u).g,hdr(u-k).b);}else c=hdr(u);
  float e=texture(uExp,vec2(.5)).r;float ex=ON(65)?uEV*.20/pow(max(e,.004),.80):uEV*.55;
  vec3 b1=texture(uB1,u).rgb,b2=texture(uB2,u).rgb,b3=texture(uB3,u).rgb;
  if(ON(66)){float l=lum(b3)*ex/.20;ex*=clamp(pow(max(l,.02),-.30),.62,1.7);}
  vec3 gl=b1*.5+b2*.5;c=mix(c,gl,.055);
  vec3 hi=max(b1*ex-.85,0.);if(ON(58))c+=(max(b1*ex-.6,0.)*vec3(1.,.16,.03)*.16+max(b2*ex-.45,0.)*vec3(1.,.13,.03)*.16)/ex;
  if(ON(59)){float d=smoothstep(.60,.80,fbm(vec3(uv*vec2(uRes.x/uRes.y,1.)*7.,2.)))*.7;vec2 g=uv*vec2(uRes.x/uRes.y,1.)*11.;vec2 id=floor(g);float s=smoothstep(.34,.10,length(fract(g)-.5-.3*(vec2(h12(id),h12(id+9.))-.5)))*step(.72,h12(id+3.));c+=(d*.35+s*.6)*max((b2+b3)*ex-(uPreset==2?.55:1.5),0.)*.30/ex;}
  if(ON(55)){vec3 s=vec3(0);for(int i=-14;i<=14;i++){float f=float(i)/14.;s+=max(textureLod(uB0,u+vec2(f*.30,0),0.).rgb*ex-2.2,0.)*exp(-f*f*5.);}c+=min(s/29.,vec3(1.5))*vec3(.25,.50,1.)*.55/ex;}
  if(ON(54)){vec2 g=vec2(.5)-(u-.5);vec3 f=vec3(0);for(int i=0;i<4;i++){float k=float(i)*.42-.55;vec2 p=.5+(g-.5)*k*2.;f+=max(texture(uB1,p).rgb*ex-1.3,0.)*mix(vec3(1.,.6,.4),vec3(.4,.7,1.),float(i)/3.)*smoothstep(.7,.1,length(p-.5));}
    if(uSunVis>0.){vec2 s=(uv-uSunUv)*vec2(uRes.x/uRes.y,1.);float l=length(s),a=atan(s.y,s.x);f+=uSunVis*(vec3(1.,.72,.45)*(.05/(l*l*18.+.05))*(.7+.3*sin(a*12.)));}c+=f*(uPreset==2?.05:.10)/ex;}
  c*=ex;if(ON(69))c*=uWB;
  if(ON(67))c=ON(100)?aces(c*1.65):c/(1.+c)*1.25;else c=ON(100)?mat3(1.2,-.08,-.04,-.14,1.14,-.10,-.06,-.06,1.14)*c*1.05:c;
  c=sat3(c);
  if(ON(64)){vec3 li=vec3(.004,.001,.010),ga=vec3(1.03,1.,1.02),gn=vec3(1.03,1.01,1.);c=pow(sat3(c*gn+li*(1.-c)),1./ga);}
  c=enc(c);float l=lum(c);
  if(ON(63))c=mix(c,c*mix(vec3(.86,.93,1.16),vec3(1.045,1.,.965),smoothstep(.15,.75,l)),.75);
  if(ON(68)){float k=lum(c);vec3 bl=mix(2.*c*k,1.-2.*(1.-c)*(1.-k),step(.5,k));c=mix(c,mix(vec3(k),bl,.75),.13);}
  if(ON(62))c=texture(uLut,sat3(c)*32./33.+.5/33.).rgb;
  if(ON(56))c*=1.-.34*smoothstep(.18,.78,length(q*vec2(1.05,.95)));
  if(ON(61)){float g=h12(gl_FragCoord.xy+mod(uFrame,61.)*7.7)+h12(gl_FragCoord.xy*1.13+mod(uFrame,53.)*3.1)-1.;c+=g*.021*(1.-.6*abs(2.*l-1.));}
  if(ON(70))c+=(h12(gl_FragCoord.xy+.5+mod(uFrame,37.))-.5)/255.;
  o=vec4(c,1);}`;
