import {
  AdditiveBlending, CanvasTexture, Matrix4, PlaneGeometry, Vector3, type InstancedMesh, type Raycaster,
} from 'three';
import type { Yer, Feature, Hava } from '../../shared/contract';
import type { World } from '../world/types';
import { Layer, clamp, output, quadVertex, type Site } from './common';
import { glyph, type HavaView } from './hava';
import { altToY, xToLon, zToLat } from '../world/geo';

type Town=Site<Yer>;
interface Entry {
  city?:Town; meteo?:Site<Hava>; name:string; size:number; priority:number;
  width:number; sx:number; sy:number; x:number; y:number; weatherX:number;
  alpha:number; wanted:number; slot:number; last:number; variant:number; measured:number;
}
const columns=3, rows=32, capacity=columns*rows, slotWidth=256, slotHeight=32, scale=2;
const NAME='px Marcellus, Palatino, Georgia, serif', TEMP='700 16px "Alegreya Sans", "Gill Sans", sans-serif';
/** İlçe merkezinde ve Ayaz noktalarında sekiz köşeli yıldız: gidilmediyse kehribar, gidildiyse camgöbeği. Öteki yerlerde baklava. */
const star=`
  varying float seen;
  void main(){
    float r=length(v), px=1./36., t=uTime-p.w;
    float sq=min(max(abs(v.x),abs(v.y)),(abs(v.x)+abs(v.y))*.7071);
    vec3 miel=vec3(2.1,.98,.2), luz=vec3(.42,1.75,1.95), c; float a;
    if(p.x>1.5){ // municipio corriente
      float d=(abs(v.x)+abs(v.y))*.7071, s=p.x>2.5?2.8:2.4;
      a=1.-smoothstep((s+1.4)*px,(s+2.4)*px,d); c=mix(vec3(.004,.02,.03),p.x>2.5?luz:vec3(1.5,1.4,1.14),1.-smoothstep((s-.4)*px,(s+.6)*px,d)); a*=.9;
    } else {
      float s=(6.6+2.6*p.z)*px*mix(1.-.28*smoothstep(500.,1100.,uCamKm)-.22*smoothstep(1700.,3200.,uCamKm),1.,p.z), beat=.5+.5*sin(uTime*2.1+p.y*6.283);
      c=mix(miel,luz,p.x);
      float body=1.-smoothstep(s-px*.5,s+px*.5,sq), hole=(1.-smoothstep(s*.62-px*.5,s*.62+px*.5,sq))*(1.-p.x), pip=1.-smoothstep(1.8*px,2.8*px,r);
      float edge=1.-smoothstep(s+1.6*px,s+2.6*px,sq);
      vec3 ink=mix(vec3(.004,.02,.03),c,max(body*(1.-hole),pip*(1.-p.x)));
      float glow=exp(-r*r*(17.-5.*p.z))*(.34+.2*beat+.25*p.z);
      a=max(edge*.94,glow); c=mix(c,ink,edge);
      float ring=t>0.&&t<1.5?smoothstep(.09,0.,abs(r-t*.62))*(1.-t/1.5):0.; c=mix(c,luz*1.5,ring); a=max(a,ring);
    }
    gl_FragColor=vec4(c,a*seen);
`;
const palette=`
  uniform sampler2D atlas;
  varying vec2 v;
  varying float opacity, weatherOffset;
  uniform float weatherAlpha;
  void main(){
    vec4 ink=texture2D(atlas,v);
    vec3 c=mix(vec3(.004,.02,.03),vec3(1.5,1.4,1.14),ink.g);
    if(ink.r>ink.g+.18) c=vec3(2.,1.2,.36);
    gl_FragColor=vec4(c,ink.a*opacity*(weatherOffset>0.?weatherAlpha:1.));
    ${output}
  }
`;
function entry(name:string,priority:number,size:number,city?:Town,meteo?:Site<Hava>):Entry {
  return {city,meteo,name,priority,size,width:0,sx:0,sy:0,x:0,y:0,weatherX:0,
    alpha:0,wanted:0,slot:-1,last:-1,variant:-1,measured:-1};
}
// Keep the full official bilingual name on the feature card.
function caption(s:string) { return s.length>22 && s.includes('/') ? s.split('/')[0].trim() : s; }
function normalized(s:string){return s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().split('/')[0].trim();}

export class Yerler extends Layer<Yer> {
  weather?:HavaView;
  private entries:Entry[]=[];
  private visible:Entry[]=[];
  private slots:(Entry|undefined)[]=new Array(capacity);
  private vp=new Matrix4();
  private point=new Vector3();
  private atlas:CanvasTexture;
  private ctx:CanvasRenderingContext2D;
  private labels:InstancedMesh;
  private stampID=0;
  private wait=0;
  private screen={value:new Float32Array(2)};
  private stars:InstancedMesh;
  private beams:InstancedMesh;
  private merkezler:Town[]=[];
  private known=new Set<string>();
  private born=new Map<string,number>();
  constructor(w:World){
    super(w,'yer',42);
    const canvas=document.createElement('canvas');
    canvas.width=columns*slotWidth*scale; canvas.height=rows*slotHeight*scale;
    this.ctx=canvas.getContext('2d')!;
    this.ctx.scale(scale,scale);
    this.atlas=new CanvasTexture(canvas);
    this.labels=this.batch(undefined,new PlaneGeometry(),this.shader(`
      uniform vec2 screen;
      varying vec2 v;
      varying float opacity,weatherOffset;
      void main(){
        vec4 a=instanceMatrix[0];
        vec4 view=modelViewMatrix*instanceMatrix[3];
        vec4 c=projectionMatrix*view;
        c.xy+=(position.xy*vec2(a.y,32.)+instanceMatrix[1].xy)*screen*c.w;
        vec2 tile=vec2(mod(a.x,3.),floor(a.x/3.));
        v=(tile+vec2(uv.x*a.y/256.,1.-uv.y))/vec2(3.,32.);
        v.y=1.-v.y;
        opacity=a.z; weatherOffset=uv.x*a.y-a.w;
        gl_Position=c;
      }`,palette,{atlas:{value:this.atlas},screen:this.screen,weatherAlpha:{value:0},uAlpha:{value:1}}),capacity);
    // Un rótulo se ve entero o no se ve: lo decide hidden(), no la profundidad.
    (this.labels.material as import('three').ShaderMaterial).depthTest=false;
    this.labels.count=0;
    const vertex=quadVertex(true,'72.*px','seen=p.w<-1e5?0.:1.;').replace('varying vec4 p;','varying vec4 p; varying float seen;');
    this.stars=this.batch(undefined,new PlaneGeometry(),this.shader(vertex,`varying vec2 v; varying vec4 p;${star}${output}}`),capacity+64,-1);
    (this.stars.material as import('three').ShaderMaterial).depthTest=false;
    this.beams=this.batch(undefined,new PlaneGeometry(),this.shader(`
      varying vec2 v; varying vec4 p;
      void main(){
        v=vec2(position.x*2.,position.y+.5); p=instanceMatrix[0];
        vec4 c=viewMatrix*(instanceMatrix[3]+vec4(0.,v.y*uCamKm*(.1+.16*p.z),0.,0.));
        c.x+=position.x*(-c.z)*uPixel*(9.+9.*p.z); gl_Position=projectionMatrix*c;
      }`,`varying vec2 v; varying vec4 p;
      void main(){
        float side=1.-abs(v.x), a=side*side*pow(max(0.,1.-v.y),1.6)*(.42+.4*p.z)*(.86+.14*sin(uTime*1.7+p.y*6.283));
        a*=mix(1.-smoothstep(260.,520.,uCamKm),1.,p.z);
        gl_FragColor=vec4(mix(vec3(2.1,.98,.2),vec3(.5,1.8,2.),p.x),a);
        ${output}
      }`),64,-2);
    (this.beams.material as import('three').ShaderMaterial).blending=AdditiveBlending;
    // Las letras llegan después que el mapa: al cargarse se vuelven a dibujar los rótulos.
    void Promise.all([document.fonts.load('20px Marcellus'),document.fonts.load(TEMP)]).then(()=>{ for(const e of this.entries) e.variant=e.measured=-1; }).catch(()=>{});
  }
  /** Mahalleler ya visitadas: sus capitales pasan de ámbar a cian. */
  found(codes:string[]){
    const now=this.world.uniforms.uTime.value, first=!this.known.size&&codes.length>1;
    for(const c of codes) if(!this.known.has(c)){ this.known.add(c); this.born.set(c,first?-99:now+.35); }
  }
  private beacons(){
    let n=0,b=0; const chosen=this.selected, canvas=this.world.renderer.domElement, w=canvas.clientWidth*.5, h=canvas.clientHeight*.5, far=this.world.camKm()>500;
    for(const s of this.merkezler){
      const d=s.data,on=+this.known.has(d.mah),sel=+(chosen===d.id),seed=((d.id.length*13+d.id.charCodeAt(0)*7+d.id.charCodeAt(d.id.length-1))%97)/97;
      this.point.copy(s.pos).applyMatrix4(this.vp);
      s.shown=this.target>0&&this.near(s.pos)>0&&Math.abs(this.point.x)<1.05&&Math.abs(this.point.y)<1.05&&this.point.z<1&&!this.hidden(s.pos)
        // De lejos, la estrella que cae encima del nombre de otra yer espera a que haya sitio
        &&!(far&&!sel&&this.visible.some(e=>e.city!==s&&Math.abs((this.point.x+1)*w-e.x)<e.width*.5+4&&Math.abs((1-this.point.y)*h-e.y)<17));
      if(!s.shown) continue;
      this.stamp(this.stars,n++,s.pos,on,seed,sel,this.born.get(d.mah)??-99);
      if(sel||!on) this.stamp(this.beams,b++,s.pos,on,seed,sel);
    }
    for(const e of this.visible){
      const c=e.city; if(!c||c.data.onem||!c.shown) continue;
      const sel=chosen===c.data.id; if(sel) this.stamp(this.beams,b++,c.pos,1,0,1);
      this.stamp(this.stars,n++,c.pos,sel?3:2,0,0,-99);
    }
    this.stars.count=n; this.beams.count=b; this.stars.instanceMatrix.needsUpdate=this.beams.instanceMatrix.needsUpdate=true;
  }
  protected build(){ this.merkezler=this.sites.filter(s=>s.data.onem); this.matchWeather(); }
  matchWeather(){
    const available=new Set(this.weather?.points);
    const old=new Map(this.entries.map(e=>[e.city??e.meteo,e]));
    this.entries=[];
    for(const city of this.sites){
      const d=city.data; city.shown=false;
      const priority=Math.log(Math.max(1,d.bina))+(d.onem===3?9:d.onem?2.2:d.tur==='koy'?1.3:0);
      const size=d.onem===3?23:d.onem||d.bina>1100?17:15.5;
      const label=caption(d.name);
      const e=old.get(city)??entry(label,priority,size,city);
      if(e.name!==label || e.size!==size) e.variant=e.measured=-1;
      e.name=label; e.size=size; e.priority=priority;
      e.meteo=undefined;
      if(d.onem) {
        const name=normalized(d.name);
        for(const weather of available){
          if(normalized(weather.data.name)===name || weather.pos.distanceToSquared(city.pos)<36){
            e.meteo=weather; weather.shown=false; available.delete(weather); break;
          }
        }
      }
      if(e.meteo || e.variant>0) e.variant=e.measured=-1;
      this.entries.push(e);
    }
    for(const weather of available) {
      weather.shown=false;
      const e=old.get(weather)??entry(weather.data.name,12,14,undefined,weather);
      if(e.meteo || e.variant>0) e.variant=e.measured=-1;
      this.entries.push(e);
    }
    this.entries.sort((a,b)=>b.priority-a.priority);
  }
  private measure(e:Entry,withWeather:boolean){
    const c=this.ctx;
    c.font=e.size+NAME;
    const nameWidth=Math.min(c.measureText(e.name).width,withWeather?182:244);
    e.weatherX=nameWidth+9;
    if(withWeather){
      c.font=TEMP;
      e.width=nameWidth+34+c.measureText(Math.round(e.meteo!.data.tempC)+'°').width;
    } else e.width=nameWidth+10;
    e.measured=+withWeather;
  }
  private draw(e:Entry,withWeather:boolean,night:boolean){
    const c=this.ctx;
    if(e.slot<0){
      let slot=0;
      for(let j=0;j<capacity;j++){
        if(!this.slots[j]) {slot=j; break;}
        if(this.slots[j]!.last<this.slots[slot]!.last) slot=j;
      }
      const previous=this.slots[slot];
      if(previous) previous.slot=-1;
      e.slot=slot; this.slots[slot]=e;
    }
    const x=e.slot%columns*slotWidth,y=Math.floor(e.slot/columns)*slotHeight;
    c.save(); c.translate(x,y);
    c.clearRect(0,0,slotWidth,slotHeight);
    c.textBaseline='middle'; c.lineJoin='round';
    c.font=e.size+NAME;
    const nameWidth=e.weatherX-9;
    c.strokeStyle='black'; c.fillStyle='white'; c.lineWidth=3.2;
    c.strokeText(e.name,5,16.7,nameWidth);
    c.fillText(e.name,5,16.7,nameWidth);

    if(withWeather){
      const t=e.meteo!.data;
      glyph(c,nameWidth+18,t.code,night);
      c.font=TEMP;
      const text=Math.round(t.tempC)+'°';
      c.strokeText(text,nameWidth+29,16.8);
      c.fillText(text,nameWidth+29,16.8);
    }
    c.restore();
    this.atlas.needsUpdate=true;
    e.variant=withWeather?(night?2:1):0;
  }
  tick(dt:number,t:number){
    const wasVisible=this.object.visible;
    super.tick(dt,t);
    // Elegir rótulos es lo más caro del fotograma: basta con 30 veces por segundo, porque cada uno va anclado al terreno.
    this.wait+=dt;
    if(this.wait>.03 && (this.object.visible || (wasVisible && this.weather?.object.visible))){ this.layout(this.wait); this.wait=0; }
  }
  /** ¿Hay una montaña entre la cámara y el punto? */
  private hidden(at:Vector3){
    const eye=this.world.camera.position, top=altToY(3800);
    if(this.world.camKm()>420) return false;
    for(let i=1;i<=14;i++){
      const t=(i/14)**2*.9+.012, y=at.y+(eye.y-at.y)*t;
      if(y>top) return false;
      if(altToY(this.world.groundAt(xToLon(at.x+(eye.x-at.x)*t),zToLat(at.z+(eye.z-at.z)*t)))>y+this.world.camKm()*.004) return true;
    }
    return false;
  }
  layout(dt:number){
    const host=this.object.visible?this.object:this.weather!.object;
    if(this.labels.parent!==host) host.add(this.labels);
    const world=this.world, camera=world.camera, canvas=world.renderer.domElement;
    const w=canvas.clientWidth,h=canvas.clientHeight,km=world.camKm()*Math.min(1,w/h/1.45);
    const night=world.uniforms.uDay.value<.42;
    this.screen.value[0]=2/w; this.screen.value[1]=2/h;
    this.vp.multiplyMatrices(camera.projectionMatrix,camera.matrixWorldInverse);
    const limit=Math.min(48,Math.floor(13+4700/(km+45)));
    const cityAlpha=this.alpha.value, weatherAlpha=this.weather?.alpha.value??0;
    (this.labels.material as import('three').ShaderMaterial).uniforms.weatherAlpha.value=weatherAlpha;
    this.stampID++;
    let count=0;
    for(let i=0;i<this.visible.length;i++){
      const e=this.visible[i];
      e.wanted=0;
      if(e.city) e.city.shown=false;
      if(e.meteo) e.meteo.shown=false;
    }
    for(let i=0;i<this.entries.length && count<limit;i++){
      const e=this.entries[i];
      const withWeather=!!e.meteo && weatherAlpha>.025;
      const a=Math.max(e.city?cityAlpha:0,withWeather?weatherAlpha:0);
      if(!a) continue;
      const reach=e.city?(e.city.data.onem===3?2400:e.city.data.onem?1150:e.city.data.tur==='koy'?400+Math.sqrt(e.city.data.bina)*9:75+Math.sqrt(e.city.data.bina)*2):1100;
      if(!withWeather && km>reach) continue;
      const anchor=(e.city??e.meteo)!.pos;
      const near=this.near(anchor); if(!near) continue;
      this.point.copy(anchor).applyMatrix4(this.vp);
      if(!Number.isFinite(this.point.z) || Math.abs(this.point.x)>1 || Math.abs(this.point.y)>1 || Math.abs(this.point.z)>1) continue;
      const x=(this.point.x+1)*w*.5,lift=e.city?.data.onem?22:e.city?16:11, y=(1-this.point.y)*h*.5-lift;
      if(y<16||y>h-16) continue;
      const variant=withWeather?(night?2:1):0;
      if(e.measured!==+withWeather) this.measure(e,withWeather);
      const width=e.width;
      const cx=x+(withWeather?(width-e.weatherX)*.5:0);
      if(cx<width*.5+3||cx>w-width*.5-3) continue;
      if(world.covered?.some(r=>cx+width*.5>r.left&&cx-width*.5<r.right&&y+12>r.top&&y-12<r.bottom)) continue;
      let collision=false;
      for(let j=0;j<count;j++){
        const other=this.visible[j];
        if(Math.abs(other.y-y)<(km>500?45:30)&&Math.abs(other.x-cx)<(width+other.width)*.5+(km>500?28:12)){
          collision=true; break;
        }
      }
      if(collision || this.hidden(anchor)) continue;
      if(e.slot<0 || e.variant!==variant) this.draw(e,withWeather,night);
      e.x=cx; e.y=y; e.sx=cx-x; e.sy=lift;
      e.last=this.stampID;
      e.wanted=a*near*(withWeather?1:clamp((reach-km)/(.2*reach)));
      e.alpha=world.reducedMotion?e.wanted:Math.min(e.wanted,e.alpha+dt*4);
      this.visible[count++]=e;
      if(e.city) e.city.shown=cityAlpha>.05;
      if(e.meteo) e.meteo.shown=withWeather;
      this.matrix.set(e.slot,e.sx,0,anchor.x, width,e.sy,0,anchor.y, e.alpha,0,1,anchor.z, withWeather?e.weatherX:300,0,0,1);
      this.labels.setMatrixAt(count-1,this.matrix);
    }
    this.visible.length=count;
    this.labels.count=count;
    this.labels.instanceMatrix.needsUpdate=true;
    this.beacons();
  }
  hitLabel(ray:Raycaster,weather:boolean) {
    const {camera,renderer}=this.world;
    this.point.copy(ray.ray.origin).addScaledVector(ray.ray.direction,10).project(camera);
    const x=(1+this.point.x)*renderer.domElement.clientWidth*.5;
    const y=(1-this.point.y)*renderer.domElement.clientHeight*.5;
    for(const e of this.visible){
      const dx=x-e.x+e.width*.5;
      if(dx<0||dx>e.width||Math.abs(y-e.y)>11) continue;
      const useWeather=e.variant>0 && (!e.city||this.alpha.value<.05||dx>e.weatherX);
      if(weather!==useWeather) continue;
      const feature:Feature=weather?{kind:'hava',data:e.meteo!.data}:{kind:'yer',data:e.city!.data};
      return {feature,distance:ray.ray.origin.distanceTo((e.city??e.meteo)!.pos)};
    }
    return null;
  }
  pick(ray:Raycaster){
    if(!this.target) return null;
    const label=this.hitLabel(ray,false);
    if(label) return label;
    let best=Infinity, hit:Town|undefined;
    for(const site of [...this.merkezler,...this.visible.flatMap(e=>e.city??[])]){
      if(!site.shown) continue;
      const d=ray.ray.distanceSqToPoint(site.pos);
      if(d<best && d<(this.unitsPerPixel(site.pos)*(site.data.onem?14:10))**2) {hit=site;best=d;}
    }
    return hit?this.result(hit,ray.ray.origin.distanceTo(hit.pos)):null;
  }
}
