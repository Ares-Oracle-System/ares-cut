#define F float
#define V float2
#define C float3
#define v(x,y) ((float2)(x,y))
#define col(r,g,b) ((float3)(r,g,b))
#define PI 3.14159265f
#define TAU 6.2831853f
#define sat(a) clamp((a),0.f,1.f)
#define sm(a,b,x) smoothstep((float)(a),(float)(b),(float)(x))
#define fl(x) ((x)-floor(x))
#define sq(x) ((x)*(x))
#define dark col(.009f,.016f,.04f)
#define fire col(1.f,.51f,.125f)
#define ice col(.16f,.74f,1.f)
F hash(V p) {
    C a=fl(p.xyx*col(.1031f,.103f,.0973f));
    a+=dot(a,a.yzx+33.33f);
    return fl((a.x+a.y)*a.z);
}
F noise(V p){
    V a=floor(p),f=fl(p);
    f=f*f*(3.f-2.f*f);
    return mix(mix(hash(a),hash(a+v(1,0)),f.x),mix(hash(a+v(0,1)),hash(a+1),f.x),f.y);
}
V rot(V p,F a){F c=cos(a),s=sin(a);return v(p.x*c-p.y*s,p.x*s+p.y*c);}
F fb(V p,int n){
    F a=.55f,z=0.f;
    for(int i=0;i<n;i++){z+=a*noise(p);p=v(1.66f*p.x+1.23f*p.y,1.66f*p.y-1.23f*p.x)+22.62f;a*=.49f;}
    return z;
}
F cloud(V p){return fb(p,5);}
F gauss(F a,F r){a/=r;return exp(-a*a);}
F line(F a,F r){return 1.f-sm(.0f,r,fabs(a));}
F stars(V q,F scale,F t){
    q*=scale;
    V id=floor(q);
    F j=hash(id);
    if(j<.92f)return 0.f;
    V pt=fl(q)-.17f-.66f*v(hash(id+37),hash(id-129));
    F l=length(pt);
    return (.65f+.35f*sin(6.f*j+t*2.4f+hash(id+62)*17.f))*(gauss(l,.025f+(j-.92f)*.2f)+.15f*gauss(l,.12f))*((j-.92f)*11.f);
}
F sky(V p,F t){return stars(p,57.f,t)+.6f*stars(p+.53f,119.f,t)+.25f*stars(p-.16f,216.f,t);}
C flare(V p){
    F r=length(p);
    return col(1,.69f,.32f)*(1.6f*exp(-24.f*r)+.65f*exp(-8.f*r)+.12f*exp(-2.3f*r))+
    col(1,.87f,.62f)*(.5f*exp(-fabs(p.x)*3.1f-150.f*fabs(p.y))+1.1f*exp(-r*98.f));
}
C reflect(C ray,C norm){return ray-2.f*dot(ray,norm)*norm;}
