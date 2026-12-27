// A common disc drifts continuously between the environments.
C corona(V q,F t,F u){
  F r=length(q),a=atan2(q.y,q.x),d=r-.318f;
  V unitq=q/(r+.00001f);
  F phi=t*1.5f+.33f;
  V spark=rot(v(.318f,0),phi);
  F g=fb(unitq*3.4f+9.f*d+.13f*t,5);
  F rays=fb(unitq*57.f+v(t*.2f,r*6.25f),4);
  F helix=noise(140.f*unitq-19.f*r+.7f*t);
  F strength=(.36f+1.5f*sq(g))*(.35f+rays+.35f*helix);
  C bg=col(.007f,.011f,.036f)+col(.07f,.11f,.16f)*sq(fb(q*3.f+2.f,4));
  bg+=sky(rot(q,-.09f*t),t)*col(.78f,.86f,1.f);
  F cd=fabs(d);
  C glow=col(1.f,.295f,.055f)*strength*(.44f*exp(-8.f*cd)+.58f*exp(-38.f*cd));
  glow+=col(1.f,.65f,.34f)*(1.1f*exp(-144.f*cd)+1.45f*exp(-680.f*cd));
  C body=col(.006f,.009f,.023f)+.033f*g+.2f*fire*exp(-max(-d,0.f)*56.f);
  C c=mix(body,bg+glow,sm(-.003f,.0006f,d));
  c+=flare(q-spark)*(.48f+u*.88f);
  c+=.09f*fire*gauss(length(q+spark*1.15f)-.109f,.005f);
  return c;
}
F birds(V q,F t){
  F m=0.f;
  for(int k=0;k<7;k++){
    F i=(F)k;
    V p=q-v(-.44f+.22f*t-.053f*i,.106f+.043f*i+.045f*sin(i*9.8f+t*.63f));
    p*=43.f+9.f*i;
    F x=fabs(p.x);
    F a=sin(t*6.f+i*2.2f)*.53f;
    F y=x*(a+.58f)-.56f*x*x;
    m+=line(p.y-y,.085f+.06f*x)*(1.f-sm(.72f,1.1f,x));
  }
  return sat(m);
}
C desert(V p,F t,F u){
  V q=p-v(0,.109f);
  F r=length(q);
  C c=mix(col(1,.55f,.25f),col(.25f,.035f,.09f),sm(-.095f,.97f,p.y));
  F w=cloud(v(1.9f*p.x-.056f*t,13.f*p.y)+13.f);
  c+=.14f*col(1,.53f,.32f)*(w-.5f);
  c+=col(1,.78f,.29f)*.72f*exp(-4.7f*r);
  C sun=mix(col(1,.66f,.18f),col(1,.988f,.73f),sm(-.14f,.35f,p.y));
  c=mix(c,sun,1.f-sm(.317f,.319f,r));
  c-=.12f*col(.19f,.46f,.66f)*sm(.54f,.88f,w);
  c+=fire*.2f*line(r-.318f,.035f);
  for(int j=0;j<5;j++){
    F i=(F)j;
    V pt=v(p.x*(3.f-.32f*i)+.06f*i*t,12.f+i*13.f);
    F h=.019f-i*.037f+.12f*(fb(pt,6)-.56f);
    c=mix(c,mix(col(.99f,.58f,.22f),col(.55f,.118f,.045f),i*.21f),1.f-sm(h-.001f,h+.001f,p.y));
  }
  for(int j=0;j<7;j++){
    F i=(F)j,z=.11f*i;
    F x=(p.x+t*(.021f+.01f*i)*(j%2?1.f:-1.f))*(5.6f-.51f*i)+i*5.f;
    F y=-.074f-.092f*i-.011f*i*i+(.048f+z*.096f)*sin(x)+.022f*sin(x*1.65f+i)+.026f*u*i;
    F h=y-p.y;
    F dx=cos(x)+.3f*cos(1.65f*x+i);
    F ridge=.44f*sin(x-.87f)+.22f+.55f*dx+3.7f*h;
    F sand=.5f+.5f*cos(610.f*(h*.27f+p.x*.54f+.014f*sin(x*3.12f)+h*h*.2f));
    F lit=sm(-.13f,.195f,ridge);
    F b=.66f+.28f*cos(x-1.3f)+.14f*exp(-max(h,0.f)*14.f);
    C col1=mix(col(.84f,.264f,.053f),col(1.f,.69f,.225f),sat(b-.5f*h));
    C col2=mix(col(.59f,.121f,.019f),col(.07f,.015f,.034f),sat(.11f*i+max(h,0.f)*1.52f+.24f*(1-b)));
    C dune=mix(col2,col1,lit);
    dune+=col(.093f,.05f,.021f)*sand*z*(.3f+lit);
    dune+=col(1,.64f,.25f)*.44f*line(h,.0018f+.00028f*i);
    dune=mix(dune,col(1,.5f,.17f),.29f*exp(-.43f*i));
    c=mix(c,dune,sm(-.001f,.001f,h));
  }
  c*=1.f-.89f*birds(p,t);
  return c;
}
F temple(V p){
  F x=fabs(p.x),y=p.y;
  F base=1.f-sm(-.0005f,.0005f,x-(.032f-.084f*y));
  base*=sm(-.045f,-.04f,y)*(1.f-sm(.165f,.166f,y));
  for(int k=0;k<5;k++){
    F i=(F)k;
    F d=y-.016f-i*.032f;
    F w=.065f-.008f*i;
    F roof=.023f*(1.f-sm(.0f,w,x))+.014f*pow(sat(x/w),5.f);
    base=max(base,sm(-.001f,.001f,d-roof+.015f)*(1.f-sm(-.001f,.001f,d-roof))*(1.f-sm(w-.002f,w,x)));
  }
  return max(base,(1.f-sm(.0f,.0035f,x))*(1.f-sm(.19f,.192f,y))*sm(.12f,.13f,y));
}
C lunar(V p,F t,F u){
  F lake=-.22f;
  F below=lake-p.y;
  F z=max(below,0.f);
  V orig=p;
  F ripple=0.f;
  if(below>0.f){
    V g=v(p.x*9.f/(.49f+z),181.f*log(.12f+z)+t*3.1f);
    ripple=fb(g,3)-.5f;
    p.y=lake+z+.12f*ripple*(z+.32f);
    p.x+=.051f*ripple*(z+.42f);
  }
  V q=p-v(0,.109f);
  F r=length(q);
  C c=mix(col(.36f,.65f,.74f),col(.008f,.03f,.103f),sm(-.19f,.68f,p.y));
  c+=.36f*ice*exp(-4.f*r);
  F mist=cloud(p*v(2.8f,10.f)+v(.1f*t,12.f));
  c+=col(.19f,.275f,.36f)*sm(.39f,.84f,mist);
  c+=sky(p+v(t*.009f,0),t)*sm(.16f,.66f,p.y);
  if(r<.33f){
    V n=q/.318f;
    C normal=col(n.x,n.y,sqrt(max(0.f,1.f-dot(n,n))));
    F surface=fb(n*4.12f+normal.z*.43f,7);
    F craters=fb(n*49.f,4);
    F lum=.63f+.33f*sm(.25f,.7f,surface)+.17f*craters;
    C body=col(.88f,.976f,1.02f)*lum;
    c=mix(c,body,1.f-sm(.317f,.319f,r));
  }
  c+=ice*.088f*line(r-.318f,.035f);
  c-=col(.11f,.08f,.058f)*sm(.51f,.82f,mist);
  for(int i=0;i<6;i++){
    F k=(F)i;
    F x=p.x+.008f*k*t;
    F a=(x*(3.85f-.25f*k)+34.29f*k+12.f);
    F rough=fb(v(a,8.812f+15.f*k),7);
    F y=.017f-.042f*k+.136f*fabs(x)+.23f*(rough-.55f)+.07f*cos(a*2.6f);
    F depth=y-p.y;
    F l=fb(v(a+depth*4.f,depth*5.f+31.5f*k),5);
    F n=fb(v(a*3.8f+depth*16.f,depth*8.f+19.f*k),3);
    F haze=.57f*exp(-.44f*k)+.08f;
    C mountain=mix(col(.005f,.022f,.062f),col(.36f,.636f,.75f),haze+.27f*l);
    F snow=sm(.56f,.635f,l*.7f+n*.4f+depth*(-1.8f)+p.y*.6f);
    mountain+=col(.63f,.81f,.9f)*snow*exp(-.61f*k);
    mountain+=col(.19f,.29f,.3f)*gauss(p.y+.169f,.044f)*(.22f+l);
    c=mix(c,mountain,sm(-.0009f,.0006f,depth));
  }
  F x=p.x-.092f+.024f*u;
  F h=lake+.028f*exp(-x*x*22.f)+.013f*fb(v(p.x*36.f,7.1f),3);
  V pt=v(x,p.y-lake-.035f);
  F tower=temple(pt);
  F win=(1.f-sm(.012f,.015f,fabs(x)))*line(fl((pt.y+.004f)/.032f)-.12f,.21f)*(1.f-sm(.143f,.144f,pt.y))*sm(-.01f,.001f,pt.y);
  c=mix(c,col(.013f,.026f,.048f),max(tower,1.f-sm(h-.0009f,h,p.y)));
  c+=fire*(1.2f*win*(.57f+.43f*cos(830.f*x))+.22f*gauss(x,.036f)*gauss(pt.y-.048f,.085f));
  if(below>0.f){
    c*=col(.36f,.66f,.81f)*(.87f+ripple*.53f);
    c+=ice*(sm(.22f,.41f,ripple)*.4f+.035f)*sm(0.f,.18f,z);
    c+=col(.66f,.38f,.09f)*gauss(x,.02f+.082f*z)*sm(.14f,.31f,ripple);
  }else c*=1.f-.82f*birds(p+v(.036f,-.051f),t);
  return c;
}

