// One physically based surface shader for every material in the scene.
export const VERT = /* glsl */`
in vec3 position,normal; in float aDirt;
#ifdef USE_INSTANCING
in mat4 instanceMatrix;
#endif
uniform mat4 modelMatrix,uVP,uPVP,uPrevModel; uniform float uPTime,uDisp; uniform vec2 uJit;
out vec3 vP,vN,vL; out vec4 vCur,vPrv; out float vDirt,vSeed,vShell; out vec3 vLN;
invariant gl_Position;
vec3 sway(vec3 p,float t){
#ifdef NOREN
  float k=max(2.33-p.y,0.);p.z+=k*(.055*sin(p.x*2.1+t*1.3)+.03*sin(p.x*5.3-t*2.1));p.y+=k*k*.02;
#endif
#ifdef BLOSSOM
  float k=sat((p.y-1.8)*.25);p+=k*vec3(.035,.012,.02)*sin(vec3(1.1,1.7,1.3)*t+p.zxy*1.7);
#endif
#ifdef CHIME
  float k=2.62-p.y;p.x+=k*.07*sin(t*1.6);p.z+=k*.05*sin(t*1.23);
#endif
  return p;}
void main(){
  mat4 M=modelMatrix,PM=uPrevModel; vSeed=0.;
#ifdef USE_INSTANCING
  M=M*instanceMatrix;PM=PM*instanceMatrix; vSeed=h13(instanceMatrix[3].xyz*7.13);
#endif
  vec3 q=position; vShell=0.; mat3 N3=mat3(M);
  vLN=normal; vN=normalize(N3*(normal/vec3(dot(N3[0],N3[0]),dot(N3[1],N3[1]),dot(N3[2],N3[2]))));
#ifdef DISPLACE
  { float e=.02; vec3 b=normalize(q); mat3 B=basis(b); float h=uDisp*FX(3);
    #define DH(v) (fbm(v*2.6+3.)*.62+abs(fbm(v*5.+9.)-.5)*.5+fbm(v*14.)*.09-.45)
    vec3 u=normalize(b+B[0]*e),w=normalize(b+B[1]*e); float h0=DH(b);
    vec3 p0=q*(1.+h*h0),p1=u*length(q)*(1.+h*DH(u)),p2=w*length(q)*(1.+h*DH(w)); q=p0; vec3 nn=normalize(cross(p1-p0,p2-p0)); vN=normalize(N3*nn); }
#endif
  vL=q;
  vec4 w=M*vec4(q,1),pw=PM*vec4(q,1);
#ifdef FUR
  vShell=float(gl_InstanceID)/float(SHELLS); float len=.022*(.35+.65*sat((w.y-.5)*6.))*mix(1.,.5,smoothstep(.76,.82,w.y))*FX(98); vec3 f=vN*len*vShell+vec3(0,-1,-.4)*len*.55*vShell*vShell; w.xyz+=f;pw.xyz+=f;
#endif
  vP=w.xyz; w.xyz=sway(w.xyz,uTime); pw.xyz=sway(pw.xyz,uPTime);
  vDirt=aDirt; vCur=uVP*w; vPrv=uPVP*pw; gl_Position=vCur; gl_Position.xy+=uJit*gl_Position.w;
}`;

export const SURF = /* glsl */`
in vec3 vP,vN,vL,vLN; in vec4 vCur,vPrv; in float vDirt,vSeed,vShell;
uniform vec3 uAlb,uSheen; uniform float uGlow,uRough,uMetal,uTex,uBump,uCC,uAniso,uSSS,uWet,uTrans; uniform int uLayer,uGrain;
uniform sampler2DArray uMat; uniform sampler2D uDecal; uniform mat4 uDecM[5];
vec4 texel(vec2 uv,float layer){ vec2 dx=dFdx(uv),dy=dFdy(uv);
  if(!ON(73))return textureLod(uMat,vec3(uv,layer),0.);
  if(!ON(74)){float m=max(length(dx),length(dy));return textureGrad(uMat,vec3(uv,layer),vec2(m,0),vec2(0,m));}
  return textureGrad(uMat,vec3(uv,layer),dx,dy);}
vec4 tri(vec3 p,vec3 n,float layer){
  if(!ON(75))return texel(p.xz,layer);
  vec3 w=pow(abs(n),vec3(6));w/=w.x+w.y+w.z;return texel(p.zy,layer)*w.x+texel(p.xz,layer)*w.y+texel(p.xy,layer)*w.z;}
vec3 grainP(vec3 p){return uGrain==0?p.yxz:uGrain==2?p.xzy:p;} vec3 grainN(vec3 n){return uGrain==0?n.yxz:uGrain==2?n.xzy:n;}
vec3 bumped(vec3 n,float h,float k){vec3 dx=dFdx(vP),dy=dFdy(vP);vec3 r1=cross(dy,n),r2=cross(n,dx);float d=dot(dx,r1);vec3 g=sign(d)*(dFdx(h)*r1+dFdy(h)*r2);return normalize(abs(d)*n-k*g+n*1e-12);}
float puddle(vec3 p){float n=fbm(vec3(p.xz*.62+4.3,1.7)),e=.10*(vn(vec3(p.xz*3.1,2.))-.5);float b=max(max(1.-length((p.xz-vec2(.7,2.75))/vec2(1.25,.62)),1.-length((p.xz-vec2(-2.2,3.1))/vec2(.95,.5))),1.-length((p.xz-vec2(2.5,3.3))/vec2(.8,.45)));return max(smoothstep(.44,.53,n),smoothstep(.02,.14,b+e*2.));}
struct Mat{vec3 alb,N,Ng;float rough,metal,cc,wet,dirt,h,iri;};
Mat surface(){
  Mat m; m.Ng=normalize(gl_FrontFacing?vN:-vN); m.N=m.Ng; m.alb=uAlb; m.rough=uRough; m.metal=ON(2)?uMetal:0.; m.cc=uCC*FX(6); m.wet=0.; m.dirt=0.;m.h=.5;m.iri=0.;
  float ts=uTex; if(!ON(72))ts*=(uLayer%2==0)?.12:4.5;
  vec3 p=grainP(vP+vSeed*vec3(3.1,5.7,1.9)),gn=grainN(m.Ng);
#ifdef BRICK
  { vec3 a=abs(m.Ng); if(a.y<.5){ vec3 T=normalize(cross(vec3(0,1,0),m.Ng)); vec2 uv=vec2(dot(vP,T),vP.y)*1.35; vec3 V=normalize(uEye-vP); vec2 vt=vec2(dot(V,T),V.y)/max(dot(V,m.Ng),.12)*1.35;
      if(ON(5)){float z=0.,st=1./24.,hh=texel(uv,6.).r;for(int i=0;i<24;i++){if(1.-z<=hh)break;z+=st;hh=textureLod(uMat,vec3(uv-vt*z*.055,6.),0.).r;}uv-=vt*z*.055;}
      vec4 t=texel(uv,6.); m.h=t.r; m.alb=mix(vec3(.34,.30,.27),uAlb*(.55+t.g),smoothstep(.25,.5,t.r)); if(!ON(1))m.alb=uAlb; m.rough=.9; if(ON(4))m.N=bumped(m.Ng,t.r,.035); m.dirt=t.a; m.alb*=ON(5)?mix(.45,1.,smoothstep(.1,.6,t.r)):1.; return m; } }
#endif
  vec4 t=tri(p*ts,gn,float(uLayer)); m.h=t.r;
  if(ON(1))m.alb*=mix(1.,.10+1.75*t.g,.9);
  if(ON(4))m.N=bumped(m.N,t.r,uBump);
  if(ON(71)){float d=tri(p*ts*9.,gn,float(uLayer)).r;m.N=bumped(m.N,d,uBump*.13);m.rough*=.88+.24*d;}
  if(ON(80)){float g=tri(p*.7+3.,gn,7.).a;m.dirt=smoothstep(.52,.85,g);m.rough=mix(m.rough,min(m.rough+.35,1.),m.dirt*.8);m.alb*=1.-.28*m.dirt;}
  if(ON(76)){float d=pow(sat(vDirt),3.)*smoothstep(.25,.75,t.b+.25)*(1.-uTrans);m.alb=mix(m.alb,vec3(.075,.068,.045),d*.7);m.rough=mix(m.rough,.95,d*.6);}
#ifdef DECALS
  if(ON(77))for(int i=0;i<5;i++){vec3 q=(uDecM[i]*vec4(vP,1)).xyz;if(all(lessThan(abs(q),vec3(.5)))){vec3 dn=normalize(vec3(uDecM[i][0].z,uDecM[i][1].z,uDecM[i][2].z));if(dot(dn,m.Ng)>.4){vec4 d=textureLod(uDecal,vec2((q.x+.5+float(i))/5.,q.y+.5),0.);m.alb=mix(m.alb,d.rgb,d.a);m.rough=mix(m.rough,.6,d.a);}}}
#endif
  if(uWet>0.&&ON(49)){ float up=smoothstep(.6,.95,m.Ng.y),pd=puddle(vP)*up; float damp=max(pd,up*.35+.15)*uWet; m.wet=pd*uWet; m.alb*=mix(1.,.42,damp); m.rough=mix(m.rough,.30,damp*.8); m.rough=mix(m.rough,.035,m.wet); m.N=normalize(mix(m.N,vec3(0,1,0),m.wet*.985)); m.metal=0.;
    #ifdef PAVING
    m.iri=m.wet*smoothstep(1.15,.35,length(vP.xz-vec2(2.2,2.55))); 
    #endif
  }
#ifdef BED
  { float r=length((vP.xz-vec2(8.5,-.4))/vec2(1.62,1.92)); vec4 s=tri(vP*1.2,m.Ng,1.); m.alb=mix(vec3(.62,.50,.34),vec3(.20,.21,.13),smoothstep(.95,.5,r))*(.6+.7*s.g); float peb=texel(vP.xz*2.3,6.).g; m.alb*=.7+.6*peb; m.rough=.9; if(vP.y<-.05)m.alb*=.75; }
#endif
#ifdef CATFUR
  { float a=fbm(vL*9.+vec3(4.,1.,2.)),b=fbm(vL*7.+vec3(9.,3.,7.)); vec3 c=vec3(.95,.90,.84); c=mix(c,vec3(.86,.44,.17),smoothstep(.48,.54,a)*step(.70,vL.y)); c=mix(c,vec3(.10,.07,.06),smoothstep(.57,.61,b)*step(.62,vL.y)); m.alb=c; m.rough=.55; }
#endif
#ifdef KOI
  { float a=fbm(vL*vec3(14.,9.,14.)+vSeed*9.); m.alb=mix(vec3(.96,.93,.88),mix(vec3(.95,.25,.05),vec3(.95,.62,.12),step(.6,vSeed)),smoothstep(.47,.52,a)); }
#endif
#ifdef KITCHEN
  if(uAniso>0.&&ON(71))m.rough+=.05*h11(floor(vP.y*900.));
#endif
  return m;}
`;

// Depth, normal and motion for screen-space effects
export const PRE_FRAG = /* glsl */`
layout(location=0) out vec4 oN; layout(location=1) out vec4 oV;
FURCLIP
void main(){
#ifdef FUR
  if(furCut())discard;
#endif
  vec3 n=normalize(gl_FrontFacing?vN:-vN); oN=vec4(n,1.); oV=vec4(vCur.w,(vCur.xy/vCur.w-vPrv.xy/vPrv.w)*.5,1);}
`;
export const FURCLIP = /* glsl */`
#ifdef FUR
bool furCut(){ if(vShell<=0.)return false; if(!ON(98))return true; vec3 p=vL*620.,i=floor(p);float d=9.,h=0.;for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)for(int z=-1;z<=1;z++){vec3 g=i+vec3(x,y,z);vec3 o=g+vec3(h13(g),h13(g+17.),h13(g+41.));float l=length(p-o);if(l<d){d=l;h=h13(g+5.);}}
  return d>(.72*(1.-vShell*.85))||vShell>.35+.65*h;}
#endif
`;

export const FRAG = /* glsl */`
layout(location=0) out vec4 oC;
uniform sampler2D uAO,uDepth,uHist,uPT,uCaus; uniform mat4 uV,uVP0,uIVP,uPrevVP; uniform float uPTW,uNear,uFar;
FURCLIP
float D_ggx(float a,float nh){ if(ON(82)){float d=nh*nh*(a*a-1.)+1.;return a*a/(PI*d*d);} float a2=max(a*a,1e-4),c=max(nh*nh,1e-4);return exp((c-1.)/(a2*c))/(PI*a2*c*c)*step(0.,nh);}
float V_sm(float a,float nl,float nv){return .5/(nl*sqrt(nv*nv*(1.-a*a)+a*a)+nv*sqrt(nl*nl*(1.-a*a)+a*a)+1e-5);}
vec3 F_s(vec3 f0,float c){return f0+(1.-f0)*pow(1.-c,5.)*FX(46);}
// Colours from interference in a film nm nanometres thick
vec3 film(float c,float nm){vec3 lam=vec3(650,532,450);float ct=sqrt(1.-(1.-c*c)/(1.33*1.33));return .5-.5*cos(4.*PI*1.33*nm*ct/lam);}
struct Lit{vec3 d,s;};
vec3 gT,gB; vec3 gF0,gDif; float gA,gNV; vec3 gV;
void direct(inout Lit o,Mat m,vec3 L,vec3 E){ // E is light arriving on a surface that faces it
  vec3 N=m.N,H=normalize(L+gV);float nlr=dot(N,L),nl=sat(nlr),nh=sat(dot(N,H)),vh=sat(dot(gV,H));
#ifdef TOON
  float b=nl*lum(E)/max(lum(uSunCol)*.7,1.2); float k=ON(85)?(b>.42?1.:b>.10?.62:.32):nl; o.d+=m.alb/PI*E*k/max(ON(85)?1.:1.,.01); o.s+=ON(85)?E*step(.985,nh)*.25:E*D_ggx(.16,nh)*.02*nl; return;
#endif
  vec3 F=F_s(gF0,vh); float kd=1.;
  if(ON(89))F=min(F,vec3(1)); else F*=1.8;
  vec3 dif=gDif/PI; if(ON(89))dif*=1.-F;else dif*=1.35;
  float w=nl; if(!ON(83))w=step(0.,nlr)*.5;
  if(ON(84)&&uSSS>0.)w=sat((nlr+.45*uSSS)/((1.+.45*uSSS)*(1.+.45*uSSS)));
#ifdef CLOTH
  if(ON(87)){vec3 th=normalize(gT+.0*N),tv=gB;float a=dot(th,H),b=dot(tv,H);float wv=step(.5,fract((floor(vP.x*420.)+floor(vP.y*420.))*.5));float s=mix(exp(-a*a*22.),exp(-b*b*22.),wv);o.s+=E*nl*m.alb*s*.10;}
#endif
#ifdef SKIN
  if(ON(88)){vec3 r=vec3(1.,.36,.25)*.5;vec3 c=sat3((nlr+r)/((1.+r)*(1.+r)));o.d+=E*gDif/PI*c;float bk=pow(sat(dot(gV,-normalize(L+N*.35))),3.);o.d+=E*vec3(.95,.22,.13)*bk*1.3;}else o.d+=E*dif*w;
#elif defined(FUR)
  if(ON(86)){vec3 T=normalize(vN*.55+vec3(0,-.8,-.3)+.12*(h13(floor(vL*620.))-.5));float tl=dot(T,L),th=dot(T,H);float kd2=sqrt(max(1.-tl*tl,0.))*sat(nlr*.6+.45);float s1=pow(sqrt(max(1.-sq(th+.10),0.)),70.),s2=pow(sqrt(max(1.-sq(th-.08),0.)),18.);o.d+=E*gDif/PI*kd2;o.s+=E*sat(nlr+.3)*(s1*.10+s2*.16*m.alb);}else o.d+=E*dif*w;
#else
  o.d+=E*dif*w;
  if(ON(10)&&uTrans>0.)o.d+=E*gDif/PI*sat(-nlr)*uTrans;
#endif
  if(!ON(20))return;
  if(!ON(81)){o.s+=E*nl*pow(sat(dot(reflect(-L,N),gV)),mix(120.,4.,sqrt(gA)))*gF0*1.4;return;}
  float D;if(uAniso>0.&&ON(7)){float at=mix(gA,1.,uAniso*uAniso),ab=max(gA*.6,.01);float a=dot(gT,H)/at,b=dot(gB,H)/ab,c=a*a+b*b+nh*nh;D=1./(PI*at*ab*c*c);}else D=D_ggx(gA,nh);
  if(!ON(9)||m.iri<=0.);else F=mix(F,film(vh,240.+420.*fbm(vec3(vP.xz*3.,2.)))*.55,m.iri);
  o.s+=E*nl*D*V_sm(gA,nl,gNV)*F;
  if(m.cc>0.){float f=.04+.96*pow(1.-vh,5.);float g=sat(dot(m.Ng,L)),a=.0064;o.s+=E*g*D_ggx(a,sat(dot(m.Ng,H)))*V_sm(a,g,gNV)*f*m.cc;}
  if(ON(8)&&dot(uSheen,uSheen)>0.){float si=sqrt(max(1.-nh*nh,0.)),iv=1./.35;o.s+=E*nl*uSheen*(2.+iv)*pow(si,iv)/(2.*PI)/(4.*(nl+gNV-nl*gNV)+.01);}
}
float viewZ(vec2 uv){float z=textureLod(uDepth,uv,0.).r;return z<=0.?1e4:z;} // distance along the view axis
float contact(vec3 p,vec3 L,float len,float j){vec4 a=uVP0*vec4(p,1),b=uVP0*vec4(p+L*len,1);for(int i=1;i<=10;i++){float t=(float(i)-.7*j)/10.;vec4 c=mix(a,b,t);vec2 uv=c.xy/c.w*.5+.5;float z=viewZ(uv),d=c.w-z;if(d>.006+.0015*c.w&&d<.07)return 1.-.85*(1.-t*t);}return 1.;}
#ifdef MIRROR
vec3 mirror(vec3 p,vec3 n,vec3 d,float rough,float j){
  vec3 far=envMap(d,rough);
  if(ON(44)){float t=.04+.03*j;for(int i=0;i<34;i++){vec3 q=p+n*.01+d*t;vec4 c=uVP0*vec4(q,1);vec2 uv=c.xy/c.w*.5+.5;if(c.w<uNear||uv.x<0.||uv.y<0.||uv.x>1.||uv.y>1.)break;float z=viewZ(uv),e=c.w-z;if(e>.0&&e<.10+t*.13){vec2 f=smoothstep(vec2(0),vec2(.08),uv)*smoothstep(vec2(1),vec2(.92),uv);if(f.x*f.y>.35){vec4 h=uPrevVP*vec4(q,1);return textureLod(uHist,h.xy/h.w*.5+.5,0.).rgb;}break;}t*=1.17;t+=.02;}}
  if(ON(13)&&uBvhOk>.5){vec3 hp,hn;vec4 hc;if(hitScene(p+n*.006,d,hp,hn,hc))return lightAt(hp,hn,hc);}
  return far;}
#endif
void main(){
#ifdef FUR
  if(furCut())discard;
#endif
  Mat m=surface(); vec2 suv=gl_FragCoord.xy/uRes; float j=ign(gl_FragCoord.xy);
  gV=normalize(uEye-vP);
#ifndef FUR
  if(dot(m.N,gV)<.02)m.N=normalize(m.N+gV*(.02-dot(m.N,gV)));
#endif
  gNV=max(dot(m.N,gV),1e-3); gF0=mix(vec3(.04),m.alb,m.metal); gDif=m.alb*(1.-m.metal);
  gT=normalize(cross(abs(m.Ng.y)>.9?vec3(1,0,0):vec3(0,1,0),m.Ng));gB=cross(m.Ng,gT);
  if(ON(90)){vec3 a=dFdx(m.N),b=dFdy(m.N);m.rough=sqrt(sqrt(sat(sq(m.rough*m.rough)+min(.5*(dot(a,a)+dot(b,b)),.18))));}
  gA=max(m.rough*m.rough,.0016);
  vec4 ao4=textureLod(uAO,suv,0.); float ao=ao4.a; vec3 bent=normalize(ao4.xyz*2.-1.+m.N*1e-3);
#if defined(FUR)||defined(OVERLAY)
  ao=1.;bent=m.N;
#endif
  if(!ON(26))bent=m.N; else bent=normalize(mix(m.N,bent,.75));
#ifdef FUR
  ao=mix(.28,1.,sat(vShell*1.3));
#endif
  Lit o; o.d=vec3(0);o.s=vec3(0);
  // sun
  float sv=1.;
  { sv=shadow(vP,m.Ng,j); if(ON(21)&&sv>.01)sv*=contact(vP+m.Ng*.004,uSun,.13,j); vec3 E=uSunCol*sv;
#ifdef BED
    if(vP.y<-.08&&ON(18)){vec2 q=(vP.xz-vec2(8.5,-.4))/vec2(3.6,4.2)+.5;E*=.35+textureLod(uCaus,q,0.).r;}
#endif
    direct(o,m,uSun,E); }
  for(int i=0;i<LAMPN;i++){vec3 L=uLP[i].xyz-vP;float d=length(L);if(d>9.&&ON(93))continue;L/=d;float v=lampSeen(vP,m.Ng,i);if(v<.01)continue;
#if !defined(FUR)
    if(ON(21)&&d<3.)v*=mix(1.,contact(vP+m.Ng*.004,L,.10,j),.7);
#endif
    direct(o,m,L,uLC[i].rgb*uLC[i].w*uLampK*lampAtt(i,d)*v);}
  // bounced and sky light
  vec3 E=indirectE(vP,bent);
#if !defined(FUR)&&!defined(OVERLAY)
  if(ON(12)&&uPTW>0.){vec4 g=textureLod(uPT,suv,0.);if(g.a>0.)E=mix(E,g.rgb*(ON(19)?1.:0.),uPTW);}
#endif
  vec3 amb=E*gDif/PI*ao;
#ifdef TOON
  amb=ON(85)?m.alb*indirectE(vP,vec3(0,.3,.95))/PI*1.1:amb;
#endif
#ifdef SKIN
  if(ON(88))amb*=vec3(1.25,.95,.92);
#endif
  if(uTrans>0.&&ON(10))amb+=indirectE(vP,-bent)*gDif/PI*uTrans*.5;
  o.d+=amb;
  // reflections
  vec3 R=reflect(-gV,m.N); vec3 spec=vec3(0);
  if(ON(20)){ float r=m.rough; vec3 env;
    if(!ON(15))env=vec3(lum(uGnd))*.6; else env=envMap(R,r);
#ifdef LOCALCUBE
    if(ON(45))env=textureLod(uLocal,R,r*6.).rgb;
#endif
#ifdef MIRROR
    if(r<.22)env=mirror(vP,m.Ng,R,r,j);
#endif
    // Indoors the sky is hidden, so scale it by how much light the probes see arriving from that side
    float occ=1.;
#if !defined(MIRROR)&&!defined(LOCALCUBE)
    occ=sat(lum(indirectE(vP+R*.5,R))/max(lum(envMap(R,1.))*PI,.02)); 
#endif
    float so=ON(97)?sat(pow(gNV+ao,exp2(-16.*m.rough-1.))-1.+ao)*mix(1.,smoothstep(-.35,.45,dot(R,bent)),.8):1.;
    vec4 c0=vec4(-1,-.0275,-.572,.022),c1=vec4(1,.0425,1.04,-.04);vec4 q=r*c0+c1;float a4=min(q.x*q.x,exp2(-9.28*gNV))*q.x+q.y;vec2 ab=vec2(-1.04,1.04)*a4+q.zw;
    vec3 f0=gF0; if(ON(9)&&m.iri>0.)f0=mix(f0,film(gNV,240.+420.*fbm(vec3(vP.xz*3.,2.)))*.5,m.iri);
    if(m.wet>.5)f0*=.6;
    spec=env*occ*so*(f0*ab.x+(ON(46)?ab.y:.0));
    if(m.cc>0.){float f=.04+(ON(46)?.96*pow(1.-gNV,5.):0.);spec+=envMap(reflect(-gV,m.Ng),.05)*occ*so*f*m.cc;}
    if(ON(8))spec+=uSheen*E/PI*pow(1.-gNV,3.)*.5*ao;
  }
#ifdef TOON
  spec*=ON(85)?0.:1.;
#endif
#ifdef EYE
  { vec3 f=normalize(vec3(.24,.02,.97)); vec3 l=normalize(vLN); float c=dot(l,f); vec2 pq=vec2(dot(l,normalize(cross(vec3(0,1,0),f))),l.y); float iris=length(pq); float pup=length(pq*vec2(2.1,1.0)); vec3 col=mix(vec3(.42,.50,.07),vec3(.10,.22,.03),smoothstep(.15,.75,iris)); col*=.7+.5*vn(vec3(atan(pq.y,pq.x)*9.,iris*3.,1.)); col=mix(vec3(.012),col,smoothstep(.62,.72,pup)); col=mix(col,vec3(.03,.02,.02),smoothstep(.80,.92,iris)); o.d*=col*.8/max(uAlb,.01);
    if(ON(95)){vec3 r=R; vec3 wd=normalize(vec3(.42,.50,.76)); vec3 wx=normalize(cross(vec3(0,1,0),wd)),wy=cross(wd,wx); vec2 k=vec2(dot(r,wx),dot(r,wy))/max(dot(r,wd),.01); float win=step(abs(k.x),.42)*step(abs(k.y),.5)*step(.05,abs(k.x))*step(.05,abs(k.y))*step(0.,dot(r,wd)); spec+=win*(1.2+lum(uSunCol)*.35);} else spec*=0.; }
#endif
  vec3 emi=uAlb*uGlow*uEmiK; 
#ifdef LANTERN
  emi*=.55+.75*sat(gNV); 
#endif
  if(uGlow>0.&&uGlow<5.)emi*=.8+.4*m.h;
  vec3 c=o.d+o.s+spec+emi;
#ifdef OVERLAY
  c+=vec3(0);
#endif
  oC=vec4(min(c,vec3(60)),1.);
}`;

// Water, glass, cut crystal and bubbles, drawn over a copy of the finished scene
export const CLEAR_FRAG = /* glsl */`
layout(location=0) out vec4 oC;
in vec3 vP,vN,vL,vLN; in vec4 vCur,vPrv; in float vDirt,vSeed,vShell;
uniform sampler2D uScene,uDepth,uHist; uniform mat4 uVP0,uPrevVP; uniform float uNear; uniform vec3 uAlb; uniform vec4 uPl[32]; uniform vec3 uGemC;
float viewZ(vec2 uv){float z=textureLod(uDepth,uv,0.).r;return z<=0.?1e4:z;}
vec3 film(float c,float nm){vec3 lam=vec3(650,532,450);float ct=sqrt(1.-(1.-c*c)/(1.33*1.33));return .5-.5*cos(4.*PI*1.33*nm*ct/lam);}
vec3 look(vec3 o,vec3 d,float r){
#ifdef MIRROR
  if(ON(13)&&uBvhOk>.5){vec3 hp,hn;vec4 hc;if(hitScene(o,d,hp,hn,hc))return lightAt(hp,hn,hc);}
#endif
  return ON(15)?envMap(d,r):vec3(lum(uGnd))*.5;}
vec3 sunGlint(vec3 N,vec3 V,float a){vec3 H=normalize(uSun+V);float d=sq(sat(dot(N,H)))*(a*a-1.)+1.;return uSunCol*shadowRaw(vP+N*.02)*a*a/(PI*d*d)*.25*.04*sat(dot(N,uSun)*4.);}
vec3 lampGlint(vec3 N,vec3 V,float a){vec3 s=vec3(0);for(int i=0;i<LAMPN;i++){vec3 L=uLP[i].xyz-vP;float d2=dot(L,L);if(d2>40.)continue;vec3 H=normalize(normalize(L)+V);float d=sq(sat(dot(N,H)))*(a*a-1.)+1.;s+=uLC[i].rgb*uLC[i].w*uLampK/max(d2,.05)*lampSeen(vP,N,i)*a*a/(PI*d*d)*.02;}return min(s,vec3(12));}
float wave(vec2 p){float t=uTime;return .30*sin(dot(p,vec2(5.1,3.2))+t*1.1)+.24*sin(dot(p,vec2(-4.3,6.7))-t*1.4)+.16*sin(dot(p,vec2(11.,-7.))+t*2.1)+.12*sin(dot(p,vec2(9.,15.))+t*2.7)+.5*vn(vec3(p*6.,t*.45));}
void main(){
  vec3 N=normalize(gl_FrontFacing?vN:-vN),V=normalize(uEye-vP); vec2 uv=gl_FragCoord.xy/uRes; float z=vCur.w; vec3 base=textureLod(uScene,uv,0.).rgb,c;
#if defined(WATER)
  float e=.02;vec2 p=vP.xz;float h=wave(p);N=normalize(vec3(-(wave(p+vec2(e,0))-h)/e*.010,1.,-(wave(p+vec2(0,e))-h)/e*.010));
  float nv=sat(dot(N,V)),F=ON(46)?.02+.98*pow(1.-nv,5.):.10;
  float thick0=max(viewZ(uv)-z,0.);
  vec3 rd=refract(-V,N,1./1.33);vec3 q=vP+rd*min(thick0,.35);vec4 qc=uVP0*vec4(q,1);vec2 ru=mix(uv,qc.xy/qc.w*.5+.5,FX(41));if(viewZ(ru)<z)ru=uv;
  float th=max(viewZ(ru)-z,0.);vec3 below=textureLod(uScene,ru,0.).rgb; if(!ON(10))below=uAlb*.4*indirectE(vP,vec3(0,1,0));
  below=below*exp(-th*vec3(1.9,.62,.72))+indirectE(vP,vec3(0,1,0))*vec3(.012,.05,.045)*(1.-exp(-th*1.6));
  vec3 R=reflect(-V,N);R.y=abs(R.y); vec3 rf; bool got=false;
  if(ON(44)){float t=.06;for(int i=0;i<30;i++){vec3 s=vP+R*t;vec4 k=uVP0*vec4(s,1);vec2 su=k.xy/k.w*.5+.5;if(k.w<uNear||any(lessThan(su,vec2(0)))||any(greaterThan(su,vec2(1))))break;float d=k.w-viewZ(su);if(d>0.&&d<.12+t*.14){vec2 f=smoothstep(vec2(0),vec2(.08),su)*smoothstep(vec2(1),vec2(.92),su);if(f.x*f.y>.35){vec4 g=uPrevVP*vec4(s,1);rf=textureLod(uHist,g.xy/g.w*.5+.5,0.).rgb;got=true;}break;}t=t*1.18+.02;}}
  if(!got)rf=look(vP+vec3(0,.01,0),R,.03);
  c=mix(below,rf,F)+sunGlint(N,V,.03)+lampGlint(N,V,.05);
  if(ON(50)){float r=length((p-vec2(8.5,-.4))/vec2(1.62,1.92));float shore=smoothstep(.16,.0,thick0*V.y)+smoothstep(.90,.985,r+.03*sin(uTime*.8+vP.x*2.));float b=vn(vec3(p*26.,uTime*.5))*.6+vn(vec3(p*61.,uTime*.8))*.4;float fm=sat(shore)*smoothstep(.62-.42*sat(shore),.78-.3*sat(shore),b);c=mix(c,(indirectE(vP,vec3(0,1,0))+uSunCol*uSun.y*shadowRaw(vP+vec3(0,.05,0)))*.75/PI,fm*.85);}
#elif defined(GEM)
  // Light enters the crystal and bounces inside until it can escape
  c=vec3(0);vec3 o0=vP-uGemC;float f0=sq((2.4-1.)/(2.4+1.));float F=f0+(1.-f0)*pow(1.-sat(dot(N,V)),5.)*FX(46);vec3 refl=look(vP+N*.003,reflect(-V,N),.02);
  for(int ch=0;ch<3;ch++){float ior=2.38+(ON(47)?(float(ch)-1.)*.055:0.);if(!ON(41))ior=1.02;vec3 d=refract(-V,N,1./ior),o=o0,at=vec3(1);float got=0.;
    for(int b=0;b<7;b++){float t=1e3;vec3 n=vec3(0,1,0);for(int i=0;i<PLN;i++){float dn=dot(d,uPl[i].xyz);if(dn>1e-4){float tt=(uPl[i].w-dot(o,uPl[i].xyz))/dn;if(tt>1e-4&&tt<t){t=tt;n=uPl[i].xyz;}}}
      o+=d*t;vec3 ex=refract(d,-n,ior);if(dot(ex,ex)>.0&&(b>0||!ON(43))||!ON(43)||b==6){vec3 l=dot(ex,ex)>0.?ex:d;got=look(uGemC+o+l*.004,l,.0)[ch];float s=pow(sat(dot(l,normalize(uLP[2].xyz-vP))),220.)*14.*uLampK+pow(sat(dot(l,uSun)),400.)*lum(uSunCol)*3.;got+=s;break;}
      d=reflect(d,-n);}
    c[ch]=got*.94;}
  c=mix(c,refl,F)+lampGlint(N,V,.03)*3.; if(!ON(10))c=uAlb*.3+refl*F;
#elif defined(BUBBLE)
  float nv=sat(dot(N,V)),F=.02+.98*pow(1.-nv,4.);float sw=fbm(vLN*2.2+vec3(uTime*.12,vSeed*9.,uTime*.07));float nm=ON(48)?90.+620.*sw*(.75-.45*vLN.y):330.;
  vec3 ir=ON(9)?film(nv,nm)*vec3(1.5,1.25,1.45):vec3(.55);vec3 rf=look(vP+N*.02,reflect(-V,N),.0)*1.6+lampGlint(N,V,.05)*4.;c=base*(1.-F*.35)+(rf*(F*1.15+.10)+indirectE(vP,N)*.05)*ir+sunGlint(N,V,.03)*3.;
#else
  float nv=sat(dot(N,V)),F=.04+.96*pow(1.-nv,5.)*FX(46);
  float k=LENS;vec3 up=vec3(0,1,0),rt=normalize(cross(up,V)),ub=cross(V,rt);vec2 b=vec2(dot(N,rt),dot(N,ub));
  vec2 asp=vec2(uRes.y/uRes.x,1.);vec2 off=-b*k*asp/z*FX(41);if(!ON(42))off*=.0;
  vec3 s;if(ON(47)){s=vec3(textureLod(uScene,uv+off*.94,0.).r,textureLod(uScene,uv+off,0.).g,textureLod(uScene,uv+off*1.06,0.).b);}else s=textureLod(uScene,uv+off,0.).rgb;
  float edge=pow(1.-nv,2.2);s*=1.-.45*smoothstep(.5,1.,1.-nv);s*=mix(vec3(1),uAlb*.42,edge*.85+.10);
#ifdef LIQUID
  s=s*vec3(.80,.93,.96)+vec3(.012,.03,.035)*lum(indirectE(vP,N));s*=N.y>.7?1.25:1.;
#endif
  if(!ON(10))s=uAlb*(indirectE(vP,N)/PI);
  c=mix(s,look(vP+N*.004,reflect(-V,N),.04),F)+sunGlint(N,V,.05)+lampGlint(N,V,.06)*1.5;
#endif
  oC=vec4(min(max(c,0.),vec3(60)),1.);
}`;
