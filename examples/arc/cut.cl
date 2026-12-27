C scene(int id,V p,F t,F u,F beat){
 if(id==0) return corona(p-v(0,.109f),t,u);
 if(id==1) return desert(p,t-2.f,u);
 if(id==2) return lunar(p,t-5.f,u);
 if(id==3) return pool(p-v(0,.109f),t,u);
 if(id==4) return dial(p-v(0,.109f),t,u);
 if(id==5) return tunnel(p-v(0,.109f),t,u);
 if(id==6) return orbit(p,t,u);
 if(id==7) return weave(p-v(0,.109f),t,u);
 return (C)0;
}

C take(int id,V p,F t,F u,F beat){
    V c=v(0,.109f);
    F s=1.f;
    if(id==0)s=.79f+.21f*sm(-.11f,.86f,u);
    if(id==1)s=1.f+.06f*sin(PI*u);
    if(id==2)s=1.f+.026f*sin(PI*u);
    if(id==3)s=1.f+.19f*sin(PI*u);
    if(id==4)s=1.f+.18f*sin(PI*u);
    if(id==5)s=1.f+.5f*u*u;
    if(id==7)s=.86f+.29f*sin(PI*u);
    V uv=(p-c)/(s+.008f*beat)+c;
    if(id==5)uv=rot(uv-c,.63f*u)+c;
    if(id==8){
      uv=rot(p,.12f*t);
      F r=length(uv);
      C skybox=col(.004f,.011f,.021f)+col(.02f,.057f,.092f)*exp(-r*2.f)+.52f*sky(uv,t)*exp(-2.f*r);
      F rings=.0f;
      for(int j=0;j<4;j++){
        F k=(F)j;
        rings+=line(r-.46f-.11f*k,.0015f)*.16f;
      }
      return skybox+col(.95f,.49f,.24f)*rings+.07f*fire*gauss(r-.472f,.14f);
    }
    C color=scene(id,uv,t,u,beat);
    if(id<3){
      F dust=0.f;
      V x=uv;
      for(int j=0;j<3;j++){
        F k=(F)j;
        V f=x*(14.f+k*13.f)+v(-.64f*k*t-.53f*t,t*(.2f-.31f*k));
        V h=floor(f);
        F a=hash(h);
        if(a>.84f){
          V g=fl(f)-.27f-.44f*v(hash(h-122),hash(h+13));
          dust+=gauss(length(g),.015f+.021f*hash(h*12))*(.45f+.4f*sin(3.8f*t+44.f*a));
        }
      }
      color+=(id<2?col(.99f,.65f,.21f):ice)*dust*.69f;
    }
    return color;
}
kernel void frame(global uchar4 *dst,int w,int h,F t,int sc,F u,int nxt,F blend,F beat){
 int x=get_global_id(0),y=get_global_id(1);
 V q=v(x-w*.5f,h*.5f-y)/w;
 V p=q-v(0,.109f);
 F r=length(p),a=atan2(p.y,p.x);
 F ramp=sm(0,1,blend);
 F f=sin(PI*ramp);
 C c=take(sc,q,t,u,beat);
 if(blend>0.f){
    F g=0.f,soft=.055f;
    V uv=q;
    C light=col(1,.54f,.17f);
    if(sc==0){g=.317f+(.051f+.78f*ramp)*ramp-r;soft=.026f+.063f*ramp;}
    if(sc==1){
       g=.318f-length(p-v(1.01f*(1.f-ramp),0.f))+.033f*f;
       g=mix(g,1.2f*pow(ramp,2.4f)-r,sm(.52f,.87f,ramp));
       soft=.063f;light=col(1,.89f,.62f);
    }
    if(sc==2){
       g=.318f+(ramp-.33f)*1.21f-r;
       soft=.08f;light=ice;
       uv+=p/(r+.001f)*.044f*f*sin(33.f*g);
    }
    if(sc==3){g=(1.28f*ramp-.09f)-r+.068f*sin(6.f*a+r*7.f-ramp*6.f)*f;soft=.032f;}
    if(sc==4){g=.092f+1.15f*ramp*ramp-r;soft=.026f;light=ice;}
    if(sc==5){g=1.35f*ramp-r-.048f;soft=.17f;light=col(.77f,.96f,1);}
    if(sc==6){g=r+1.54f*ramp-1.2f-.18f*cos(a*2.f+ramp*3.9f);soft=.14f;light=ice;}
    if(sc==7){g=1.4f*ramp-r-.1f;soft=.21f;}
    F reveal=sm(-soft,soft,g);
    reveal=mix(0.f,reveal,sm(.0f,.24f,ramp));
    reveal=mix(reveal,1.f,sm(.74f,1.f,ramp));
    C b=take(nxt,uv,t,0.f,beat);
    c=mix(c,b,reveal);
    c+=light*f*(.84f*gauss(g,.0035f)+.22f*gauss(g,.054f)+.37f*gauss(g+.018f,.0019f));
    if(sc==5)c+=light*1.24f*pow(f,5.f);
    if(sc==0||sc==4)c+=.46f*fire*f;
 }
 c*=1.f-.23f*dot(q,q);
 c*=1.f+.033f*beat;
 c+=.026f*(hash(v(x,y)+fl(t*52.37f)*521.f)-.5f);
 dst[y*w+x]=convert_uchar4_sat_rte((float4)(c*255.f,255.f));
}
