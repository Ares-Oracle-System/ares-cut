// Radial capillary waves: normals, reflected strip lights and falling bead.
C pool(V p,F t,F u){
    F radius=length(p);
    F a=atan2(p.y,p.x);
    F d=radius-.318f;
    F b=t-8.f;
    F z=radius+.002f*sin(13.f*a+2.f*b)+.003f*cos(a*8.f-3.f*b);
    F front=z-.318f-.29f*b;
    F x=front*44.f+5.2f*sin(z*11.f-b*2.f);
    F slope=sin(x)+.4f*sin(x*1.9f+.4f)+.24f*sin(x*3.7f);
    slope*=exp(-2.3f*fabs(front));
    F nx=slope*cos(a),ny=slope*sin(a);
    C n=normalize(col(nx,ny,1));
    C ref=reflect(col(0,0,-1),n);
    F rim=1.f-n.z;
    F strip=gauss(ref.y+.56f+.15f*ref.x,.097f);
    F bl=gauss(ref.y-.55f,.26f);
    C c=col(.008f,.038f,.076f)+.42f*ice*bl+.34f*fire*strip;
    c+=col(.94f,.82f,.62f)*pow(fmax(0.f,dot(ref,normalize(col(.62f,.26f,.73f)))),36.f);
    c+=ice*(.76f*rim+.13f*fabs(slope));
    c+=.58f*fire*gauss(ref.x-.92f,.054f);
    c+=ice*gauss(front,.009f)*.5f;
    c+=col(.12f,.45f,.7f)*gauss(d,.003f)*(1.f-sat(b));
    F rr=.318f*(1.f-.81f*sm(0,.72,u));
    V q=p/rr;
    F r=length(q);
    if(r<1.01f){
        C norm=col(q.x,q.y,sqrt(max(0.f,1.f-dot(q,q))));
        C h=reflect(col(0,0,-1),norm);
        F g=dot(h,normalize(col(.2f,.73f,.49f)));
        F f=dot(h,normalize(col(-.53f,-.72f,.34f)));
        C orb=col(.014f,.15f,.238f)+ice*pow(1.f-norm.z,2.f)*.78f+fire*pow(sat(g),17.f)*1.38f;
        orb+=ice*.46f*sm(.14f,.89f,-h.y)+col(1,1,1)*pow(sat(f),44.f);
        orb+=col(1,.91f,.71f)*gauss(h.x-.74f,.061f)*sm(-.4,.3,h.y);
        orb+=.36f*ice*line(h.y-.72f,.027f);
        orb+=.75f*ice*line(r-.993f,.012f);
        c=mix(c,orb,1.f-sm(.986f,1.f,r));
    }
    return c;
}
// Machined astronomical dial. Independent counter-rotating scales, petals and blades.
C dial(V p,F t,F u){
    F r=length(p),a=atan2(p.y,p.x);
    F b=t-10.f;
    C c=dark+col(.12f,.041f,.019f)*exp(-r);
    V dir=p/(r+.0001f);
    F gleam=pow(.5f+.5f*cos(3.f*a+b*2.6f),5.f);
    F plate=0.f;
    F inner=.31f-.112f*sm(.01,.32,u)+.23f*sm(.65,1,u);
    for(int k=0;k<7;k++){
      F i=(F)k;
      F w=.032f+.008f*i;
      F d=r-(inner+.032f+i*.072f+.0037f*i*i);
      if(fabs(d)>.14f) continue;
      F angle=a+sin(i*7.f)*1.3f+(k%2==1?-1.f:1.f)*(.26f+.157f*i)*b;
      F divis=12.f+6.f*i;
      F ar=fl(angle/TAU*divis)-.5f;
      F shade=.1f+.8f*sq(cos(angle*1.5f+b+3.f*d));
      F metal=.06f+.1f*cos(d*151.f)+.038f*noise(v(500.f*d,2.f*sin(angle)));
      F teeth=1.f-sm(.26f,.28f,fabs(ar));
      F edge=gauss(fabs(d)-w*.71f,.0023f);
      F dots=line(length(v(d,ar*.098f))-.007f,.002f);
      F ticks=(1.f-sm(.036f,.07f,fabs(fl(3.f*ar)-.5f)))*line(d+.009f,.011f);
      F filigree=line(fabs(d)-(.012f+.009f*cos(TAU*ar)),.0019f);
      C brass=col(.57f,.32f,.17f)*(metal+shade*.5f)*(.5f+.5f*teeth);
      brass+=col(.99f,.77f,.4f)*(edge+dots+.57f*ticks+filigree*.92f)*(.26f+shade);
      brass+=fire*.58f*gauss(d+.025f,.006f);
      c=mix(c,brass,1.f-sm(w*.76f,w*.76f+.0014f,fabs(d)));
      c+=fire*gauss(d-w*.85f,.005f)*.27f;
    }
    F d=r-inner;
    if(d<.001f){
        V q=rot(p,.46f*t);
        F z=r/inner;
        F z0=.12f+.8f*sm(.3,.91,u);
        F angle=fl((a+.89f*b+z*.71f)/TAU*12.f);
        C blades=col(.085f,.174f,.25f)*(.13f+angle*.85f)*(.57f+.49f*gleam);
        blades+=fire*(.25f*gauss(angle-.96f,.04f)+.87f*gauss(z-z0,.014f));
        C night=dark+ice*sky(q,t)+col(.138f,.42f,.72f)*pow(cloud(q*6.f+b*.3f),3.f);
        c=mix(night,blades,sm(z0-.01f,z0+.01f,z));
    }
    c+=fire*(.54f*exp(-47.f*fabs(d))+1.6f*line(d,.004f));
    c+=.73f*flare(p-rot(v(inner+.029f,0),2.3f*b+.5f));
    return c;
}
C tunnel(V p,F t,F u){
    F b=t-12.f;
    V dir=p/(length(p)+.0001f);
    F rad=length(p),a=atan2(p.y,p.x);
    F z=1.f/(rad+.001f);
    F depth=z+2.5f*b+3.6f*b*b;
    V uv=v(a/TAU+.5f+.019f*b,fmin(depth,67.f));
    F j=floor(uv.x*312.f);
    F rnd=hash(v(j,3.4f));
    F tube=fl(uv.x*312.f);
    F d=fl(depth*.36f+9.2f*rnd);
    F strength=sm(.79f,1.f,rnd)*sm(.12f,.97f,d)*gauss(tube-.5f,.22f);
    F arcs=gauss(fl(depth*.64f)-.5f,.02f);
    F strut=sm(.18f,.79f,.5f+.5f*sin(17.f*a+depth*.4f));
    F rail=gauss(fl(uv.x*24.f)-.5f,.022f);
    C glow=mix(col(.035f,.413f,1.f),col(1.f,.37f,.047f),sm(.13f,.68f,sin(5.f*a-.92f*b)));
    C c=dark+.2f*glow*(.65f+.35f*cos(48.f*a+depth*.12f));
    c+=glow*(arcs*(.28f+.64f*strut)+.6f*rail+strength*2.2f);
    c+=glow*(gauss(fl(depth*.32f)-.25f,.09f)*.31f+.19f*strut);
    c+=col(1,.98f,.87f)*(.8f*strength+.41f*arcs*rail);
    c=mix(ice*.84f,c,sm(.025f,.18f,rad));
    c+=col(.68f,.85f,1.f)*exp(-rad*(19.f-10.f*u))*2.f;
    return c;
}
C orbit(V p,F t,F u){
    F b=t-14.f;
    V q=rot(p,.33f-.34f*u);
    F R=.348f+.84f*sm(.03,1,u);
    V x=q+v(.04f*u,R-.31f);
    F r=length(x);
    F d=r-R;
    V sun=rot(v(R,0),2.6f-1.38f*u)-v(.04f*u,R-.31f);
    F light=length(q-sun);
    C space=col(.003f,.006f,.024f)+ice*.06f*cloud(q*4.f+4.f)+sky(q+.009f*b,t)*.75f;
    C c=space;
    if(d<.002f){
        V n=x/R;
        C nor=col(n.x,n.y,sqrt(fmax(0.f,1.f-dot(n,n))));
        V st=v(atan2(nor.x,nor.z+.01f)-b*.14f,asin(clamp(nor.y,-1.f,1.f)));
        F field=cloud(st*2.21f+.59f*cloud(st*4.f));
        F dry=sm(.54f,.6f,field);
        F cities=fb(st*45.f,4);
        F pattern=noise(st*390.f);
        F roads=sm(.49f,.76f,pattern)*sm(.55f,.74f,cities);
        F lights=(roads+sm(.79f,.93f,cities)*.54f)*dry;
        F cover=cloud(st*7.f+.43f*cloud(st*6.f));
        F shadow=sm(.2f,1.f,dot(nor,normalize(col(sun.x,sun.y+R-.31f,-.14f))));
        c=mix(col(.002f,.014f,.054f),col(.053f,.071f,.1f),dry);
        c+=shadow*col(.05f,.24f,.47f);
        c+=col(1,.58f,.18f)*lights*1.45f*(1.f-shadow);
        c=mix(c,col(.076f,.115f,.17f)+shadow*col(.89f,.94f,.95f),sm(.49f,.82f,cover)*.81f);
        c+=col(.025f,.32f,.91f)*pow(1.f-nor.z,3.f);
    }
    c+=col(.045f,.41f,1.f)*(.39f*exp(-22.f*fabs(d))+.72f*exp(-136.f*fabs(d)));
    c+=col(.69f,.86f,1.f)*gauss(d,.003f);
    c+=flare(q-sun)*1.19f;
    c+=.21f*fire*gauss(length(q+.41f*sun)-.086f,.006f);
    return c;
}
C weave(V p,F t,F u){
    F b=t-17.f;
    C c=dark+col(.03f,.05f,.12f)*cloud(p*4.f)+ice*.35f*sky(p*.74f,t);
    for(int j=0;j<3;j++){
       F i=(F)j;
       V q=rot(p,b*.59f+2.1f*i);
       F r=length(q),a=atan2(q.y,q.x);
       F stripe=sin(a*3.f+3.4f*b+2.1f*i);
       F wave=sin(a*2.f-3.f*b+i*1.2f);
       F d=r-.318f-(.111f*wave+.09f*stripe)*sin(PI*u);
       F w=.006f+.12f*sq(sin(1.5f*a+2.1f*b+.5f*i))*sin(PI*u);
       F m=d/w;
       F lz=1.f-sm(.31f,1.02f,fabs(m));
       F threads=gauss(fl(m*7.5f)-.5f,.126f)*lz*sm(.003f,.048f,w);
       C tint=j==1?col(.035f,.64f,1.f):j==2?col(1,.21f,.085f):col(.99f,.63f,.22f);
       F amp=.41f+.37f*sin(4.f*a+2.6f*b+i)+.5f;
       c+=tint*(.24f*gauss(d,w)+threads+.054f*gauss(d,.127f)+.51f*gauss(d,.003f))*amp;
       c+=col(.94f,.9f,.79f)*.21f*threads;
    }
    return c;
}
