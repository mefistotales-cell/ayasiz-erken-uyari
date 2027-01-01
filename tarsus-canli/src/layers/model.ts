import { BufferGeometry, Color, Float32BufferAttribute, Matrix4, type InstancedMesh, type PerspectiveCamera, type Vector3 } from 'three';
import { output } from './common';

export type Point = [number, number, number];
export const wood='#a95427', dark='#44242a', brass='#ffb53b', canvas='#fff1bc', teal='#008d94';
export const enum Finish { Plain, Livery, Lamp, Star, Edged, Windows, Wheels, Crate, Barrel, Deck, Roof, Shadow }

// Flat faces share indices within each panel, but never across a hard crease.
// UVs double as coordinates for painted trim, so details need no extra draws.
export class Model {
  private positions:number[]=[];
  private colors:number[]=[];
  private uv:number[]=[];
  private indices:number[]=[];
  private color=new Color();

  face(points:Point[], paint:string, tag=Finish.Plain, uv=[0,0,1,0,1,1,0,1]) {
    const start=this.positions.length/3, c=this.color.set(paint);
    for(let i=0;i<points.length;i++){
      this.positions.push(...points[i]);
      this.colors.push(c.r,c.g,c.b,tag);
      this.uv.push(uv[i*2]??.5,uv[i*2+1]??.5);
      if(i>=2) this.indices.push(start,start+i-1,start+i);
    }
  }
  // Join two matching rings. Leave shared ends open.
  belt(a:Point[],b:Point[],paint:string,tag=Finish.Plain) {
    for(let i=0;i<a.length;i++){
      const j=(i+1)%a.length;
      this.face([a[i],a[j],b[j],b[i]],paint,tag);
    }
  }
  box(x:number,y:number,z:number,w:number,h:number,l:number,paint:string,tag=Finish.Plain) {
    const ring=(v:number):Point[]=>[[x-w/2,v,z-l/2],[x-w/2,v,z+l/2],[x+w/2,v,z+l/2],[x+w/2,v,z-l/2]];
    const a=ring(y-h/2), b=ring(y+h/2);
    this.belt(a,b,paint,tag);
    this.face(a,paint,tag); this.face(b,paint,tag);
  }
  post(x:number,y:number,z:number,r:number,top:number,h:number,paint:string,tag=Finish.Plain,n=6) {
    const ring=(v:number,radius:number):Point[]=>Array.from({length:n},(_,i)=>{
      const a=i*Math.PI*2/n;
      return [x+radius*Math.cos(a),v,z+radius*Math.sin(a)];
    });
    const a=ring(y,r), b=ring(y+h,top);
    this.belt(a,b,paint,tag); this.face(b,paint);
  }
  // El modelo lejano ocupa el final del mismo búfer. Solo se dibuja un rango.
  private split=0;
  overview() { this.split=this.indices.length; }
  finish() {
    const g=new BufferGeometry();
    g.setAttribute('position',new Float32BufferAttribute(this.positions,3));
    g.setAttribute('paint',new Float32BufferAttribute(this.colors,4));
    g.setAttribute('uv',new Float32BufferAttribute(this.uv,2));
    g.setIndex(this.indices);
    g.computeVertexNormals();
    g.userData.split=this.split||this.indices.length;
    g.setDrawRange(0,g.userData.split);
    return g;
  }
}

export function detail({geometry:g}:InstancedMesh,far:boolean){
  const split=g.userData.split;
  g.setDrawRange(far?split:0,far?g.index!.count-split:split);
}

// Skip entire instances outside the frame before submitting the detailed mesh.
export class Viewport extends Matrix4 {
  update(camera:PerspectiveCamera) { this.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse); }
  contains({x,y,z}:Vector3, margin=1.15) {
    const m=this.elements, w=margin*(m[3]*x+m[7]*y+m[11]*z+m[15]);
    return Math.abs(m[0]*x+m[4]*y+m[8]*z+m[12])<w && Math.abs(m[1]*x+m[5]*y+m[9]*z+m[13])<w;
  }
}

export const modelVertex = /* glsl */ `
attribute vec4 paint;
varying vec3 col, light;
varying vec2 v;
flat varying int tag;
void main(){
  col=paint.rgb; v=uv; tag=int(paint.w);
  #ifdef USE_INSTANCING_COLOR
    if(tag==${Finish.Livery} || tag==${Finish.Roof}) col=instanceColor;
  #endif
  vec4 eye=modelViewMatrix*instanceMatrix*vec4(position,1.);
  if(tag==${Finish.Shadow}){
    eye.xy+=vec2(.68,-1.18)*(-eye.z*uPixel);
    eye.z-=.19*length(instanceMatrix[0].xyz);
  }
  vec3 n=normalize(mat3(instanceMatrix)*normal);
  float facing=dot(mat3(viewMatrix)*n,normalize(-eye.xyz));
  if(facing<0.) n=-n;
  float sun=dot(n,uSunDir);
  float band=.42+.31*step(-.05,sun)+.39*step(.52,sun);
  vec3 day=mix(vec3(.78,.89,1.08),vec3(1.13,1.,.86),band)*band;
  vec3 moon=vec3(.39,.55,.81)*(.54+.5*band);
  float rim=1.-smoothstep(.0,.45,abs(facing));
  light=mix(moon,day,uDay)*(.96+.15*n.y)+rim*vec3(.08,.14,.16);
  gl_Position=projectionMatrix*eye;
}`;

export const modelFragment = /* glsl */ `
varying vec3 col, light;
varying vec2 v;
flat varying int tag;
void main(){
  vec2 p=v*2.-1., a=abs(p), width=max(fwidth(p),vec2(.0001));
  float edge=min((1.-a.x)/width.x,(1.-a.y)/width.y);
  vec3 ink=vec3(.022,.012,.018), honey=vec3(1.2,.56,.085);
  vec3 c=col*light;
  if(tag==${Finish.Lamp}) c=vec3(2.4,1.05,.17)*(1.+2.3*(1.-uDay));
  if(tag==${Finish.Star}) {
    // Dos cuadrados a 45 grados forman la estrella mudéjar.
    float d=min(max(a.x,a.y),.707107*(a.x+a.y));
    float trim=max(a.x,a.y);
    vec3 dye=mix(col,vec3(1.,.89,.57),1.-smoothstep(.43,.48,d));
    dye=mix(dye,honey,1.-smoothstep(.21,.25,d));
    if(trim>.82) dye=trim>.9?col*.6:honey;
    c=dye*light;
  }
  if(tag==${Finish.Deck}) {
    float seam=abs(fract(v.x*6.)-.5);
    c*=1.-.39*smoothstep(.43,.48,seam)*(1.-smoothstep(.04,.21,width.x));
  }
  if(tag==${Finish.Roof}){
    float stripe=abs(a.x-.74);
    if(stripe<.047) c=honey*light;
    else if(stripe<.095) c*=.47;
  }
  if(tag==${Finish.Windows}){
    float pane=max(abs(fract(v.x*3.)*2.-1.)/.71,a.y/.68);
    c=pane<1.?mix(vec3(2.,.87,.18),vec3(.014,.047,.07),uDay):c;
  }
  if(tag==${Finish.Wheels}){
    float d=length(p);
    if(d>1.) discard;
    c=(d<.27||abs(d-.74)<.10?honey:ink)*light;
  }
  if(tag==${Finish.Crate} && (max(a.x,a.y)>.78 || abs(a.x-a.y)<.13)) c*=.43;
  if(tag==${Finish.Barrel} && abs(a.y-.54)<.15) c=ink;
  if(tag==${Finish.Star} || tag==${Finish.Edged} || tag==${Finish.Livery} || tag==${Finish.Roof} || tag==${Finish.Crate})
    c=mix(c,ink,.88*(1.-smoothstep(.0,.8,edge)));
  gl_FragColor=tag==${Finish.Shadow}?vec4(.008,.015,.022,.66):vec4(c,1.);
  ${output}
}`;
