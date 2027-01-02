import { DataArrayTexture, LinearFilter, RedFormat, Vector3, type Raycaster } from 'three';
import type { Ayaz } from '../../shared/contract';
import type { World } from '../world/types';
import { Grid, Surface } from './surface';
import { latToZ, lonToX } from '../world/geo';
import { bySeverity } from '../data/vigencia';
import type { Site } from './common';

const size=256;
export class AyazView extends Surface<Ayaz> {
  private masks?:DataArrayTexture;
  private firstFaces:number[]=[];
  private last='';
  constructor(w:World) {super(w,'ayaz',11);}
  /** Yalnız don beklenen noktalar boyanır: bu gece (dolu) ya da ileriki gecelerde (yalnız çerçeve). */
  static boyanir(a:Ayaz){ return a.level!=='dusuk'||!!a.sonraki; }
  /** Rehacer los contornos cuesta un tirón: solo si algo ha cambiado. */
  override update(items:Ayaz[]){
    const now=JSON.stringify(items); if(now===this.last) return;
    this.last=now; super.update(items.filter(AyazView.boyanir));
  }
  protected build(){
    this.masks?.dispose();
    const grid=new Grid(), canvas=document.createElement('canvas');
    canvas.width=canvas.height=size;
    const ctx=canvas.getContext('2d',{willReadFrequently:true})!;
    const bytes=new Uint8Array(size*size*Math.max(1,this.sites.length));
    const temp=new Vector3();
    this.firstFaces=[];
    for(const [index,s] of this.sites.entries()){
      const data=s.data;
      let x0=Infinity,z0=Infinity,x1=-Infinity,z1=-Infinity;
      const rings=data.polygons.filter(r=>r.length>=3);
      for(const ring of rings) for(const [lon,lat] of ring){
        this.world.project(lon,lat,0,temp);
        x0=Math.min(x0,temp.x); z0=Math.min(z0,temp.z);
        x1=Math.max(x1,temp.x); z1=Math.max(z1,temp.z);
      }
      if(!rings.length){
        x0=s.pos.x-18; x1=s.pos.x+18; z0=s.pos.z-18; z1=s.pos.z+18;
      }
      const pad=Math.max(1,x1-x0,z1-z0)*.035;
      x0-=pad; z0-=pad;
      const width=x1+pad-x0,height=z1+pad-z0;
      ctx.clearRect(0,0,size,size);
      ctx.fillStyle=ctx.strokeStyle='white'; ctx.lineJoin='round';
      ctx.beginPath();
      if(rings.length){
        for(const ring of rings){
          for(let i=0;i<ring.length;i++){
            const x=(lonToX(ring[i][0])-x0)*size/width;
            const y=(latToZ(ring[i][1])-z0)*size/height;
            if(i===0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
          }
          ctx.closePath();
        }
      } else ctx.arc(size/2,size/2,size*.42,0,Math.PI*2);
      ctx.fill('evenodd');
      for(let i=5;i>0;i--){
        ctx.globalAlpha=.21; ctx.lineWidth=i*2; ctx.stroke();
      }
      ctx.globalAlpha=1;
      const pixels=ctx.getImageData(0,0,size,size).data;
      for(let i=0;i<size*size;i++) bytes[index*size*size+i]=pixels[i*4+3];
      const now=data.level!=='dusuk', level=(now?data.level:data.sonraki?.level)==='yuksek'?2:1;
      this.firstFaces.push(grid.indices.length/3);
      const step=Math.max(.5,Math.max(width,height)/60);
      grid.add(x0,z0,width,height,Math.ceil(width/step),Math.ceil(height/step),
        [index,level,3,now?(rings.length?1:2):0]);
    }
    this.masks=new DataArrayTexture(bytes,size,size,Math.max(1,this.sites.length));
    this.masks.format=RedFormat;
    this.masks.minFilter=this.masks.magFilter=LinearFilter;
    this.masks.needsUpdate=true;
    this.replace(grid,`
      uniform highp sampler2DArray masks;
      uniform float selected;
      void main(){
        float mask=texture(masks,vec3(v,p.x)).r;
        float feather=max(mix(.02,.3,smoothstep(20.,420.,uCamKm)),fwidth(mask)*.58);
        float rim=1.-smoothstep(.02,feather,abs(mask-.49));
        vec3 c=p.y>1.5?vec3(.16,.62,2.1):vec3(.42,1.35,1.75);
        vec2 q=ground/clamp(uCamKm*.012,.35,18.);
        float t=uTime*.28;
        float mark=.0;
        if(p.z==1.) mark=smoothstep(.72,1.,sin((q.x+.53*q.y-t)*6.28));
        if(p.z==2.) mark=smoothstep(.79,1.,cos(q.y*7.))*smoothstep(-.4,.85,sin(2.*q.x-4.*t));
        if(p.z==3.) mark=1.-smoothstep(.047,.19,length(fract(q+vec2(.12,-.62)*t)-.5));
        if(p.z==4.) mark=.5+.5*sin(q.y*2.+sin(q.x+t)+cos(q.y+.3*t));
        if(p.z==5.) mark=smoothstep(.52,1.,cos(q.y*6.+sin(3.*q.x-2.*t)));
        float fill=p.w>.5?(.18+.135*mark)*mask:0.;
        if(p.w>1.5){ fill*=1.-smoothstep(.08,.47,distance(v,vec2(.5))); rim*=.35; }
        float highlight=1.-step(.3,abs(p.x-selected));
        float a=max(fill,rim*(.57+.39*highlight));
        if(a<.003) discard;
        gl_FragColor=vec4(mix(c,vec3(2.),highlight*rim*.53)*mix(.34,1.,uDay),a);
    `,{ masks:{value:this.masks}, selected:{value:-1} });
  }
  protected frame(dt:number,t:number,resample:boolean){
    super.frame(dt,t,resample);
    if(this.mesh) this.mesh.material.uniforms.selected.value=this.selected?this.sites.indexOf(this.byId.get(this.selected)!):-1;
  }
  pick(ray:Raycaster){
    if(!this.mesh || !this.target || !this.masks) return null;
    const under:{s:Site<Ayaz>;distance:number}[]=[];
    const hits=ray.intersectObject(this.mesh,false);
    for(const hit of hits){
      if(hit.faceIndex==null || !hit.uv) continue;
      let i=this.firstFaces.length-1;
      while(i>0 && this.firstFaces[i]>hit.faceIndex) i--;
      const j=(size*i+Math.min(size-1,Math.floor(hit.uv.y*size)))*size+Math.min(size-1,Math.floor(hit.uv.x*size));
      if(this.masks.image.data![j]>48) under.push({s:this.sites[i],distance:hit.distance});
    }
    // Zonas iguales se pisan: gana lo vigente y más grave, no el orden de llegada.
    under.sort((a,b)=>bySeverity(a.s.data,b.s.data));
    return under.length?this.result(under[0].s,under[0].distance):super.pick(ray);
  }
}
