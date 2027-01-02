import { DataTexture, FloatType, Group, InstancedBufferAttribute, InstancedBufferGeometry, Mesh, PlaneGeometry, RedFormat, ShaderMaterial, Vector3 } from 'three';
import type { Feature, Mahalle } from '../../shared/contract';
import type { LayerView, World } from '../world/types';
import { latToZ, lonToX, xToLon, zToLat } from '../world/geo';
import { clamp, dispose, output } from './common';

/** gercek: OpenStreetMap çizgisi (mahalle ya da ilçe sınırı). Değilse iki köyün hesapla bölüşülen arası: kesikli çizilir. */
type Edge={a:number[]; b:number[]; owner:number; neighbor:number; gercek:boolean; yol:number};

export class Mahalleler implements LayerView<Mahalle> {
  readonly object = new Group();
  private mesh?:Mesh<InstancedBufferGeometry,ShaderMaterial>;
  private codes:string[]=[];
  private selected={value:-1};
  private alpha={value:0};
  /** Brillo de cada mahalle visitada, en el orden de `codes`, y cuál acaba de descubrirse. */
  private glow={value:new DataTexture(new Float32Array(256),256,1,RedFormat,FloatType)}; private fresh={value:-1}; private since={value:99}; private known:string[]=[];
  private pixel={value:0};
  private aspect={value:1};
  private target=0;
  private sampled=0;
  private cursor=0;
  private temp=new Vector3();
  constructor(private world:World) {
    this.glow.value.needsUpdate=true;
    this.object.renderOrder=12;
    this.object.name='mahalleler';
    this.object.visible=false;
  }
  setVisible(on:boolean){ this.target=+on; if(on) this.object.visible=true; }
  select(f:Feature|null) {
    const code=f?.kind==='nokta'?f.data.mahalle?.code:f?.kind==='yer'?f.data.mah:undefined;
    this.selected.value=code?this.codes.indexOf(code):-1;
  }
  found(codes:string[],fresh?:string){
    this.known=codes; const g=this.glow.value.image.data as Float32Array; g.fill(0); this.codes.forEach((c,i)=>{ g[i]=+codes.includes(c); }); this.glow.value.needsUpdate=true;
    if(codes.length) this.object.visible=true;
    if(fresh){ this.fresh.value=this.codes.indexOf(fresh); this.since.value=-.35; }
  }
  update(items:Mahalle[]){
    if(this.mesh){ this.object.remove(this.mesh); dispose(this.mesh); }
    this.codes=items.map(p=>p.code);
    const edges=new Map<string,Edge>();
    items.forEach((mahalle,owner)=>{
      for(const ring of mahalle.rings){
        let yol=0;
        for(let i=0;i<ring.length;i++){
          const a=ring[i], b=ring[(i+1)%ring.length];
          const from=a.join(','),to=b.join(',');
          if(from===to) continue;
          const key=from<to?from+';'+to:to+';'+from;
          const existing=edges.get(key);
          if(existing) {
            existing.neighbor=owner;
            existing.gercek=mahalle.sinir==='osm'||items[existing.owner].sinir==='osm';
          } else edges.set(key,{a,b,owner,neighbor:-2,gercek:true,yol});
          yol+=Math.hypot(lonToX(b[0])-lonToX(a[0]),latToZ(b[1])-latToZ(a[1]));
        }
      }
    });
    const starts:number[]=[],ends:number[]=[],ids:number[]=[],yollar:number[]=[];
    for(const edge of edges.values()){
      const x=lonToX(edge.a[0]),z=latToZ(edge.a[1]);
      const dx=lonToX(edge.b[0])-x,dz=latToZ(edge.b[1])-z;
      const boy=Math.hypot(dx,dz), n=Math.ceil(boy/1.15);
      for(let j=0;j<n;j++){
        starts.push(x+dx*j/n,0,z+dz*j/n);
        ends.push(x+dx*(j+1)/n,0,z+dz*(j+1)/n);
        ids.push(edge.owner,edge.neighbor,+edge.gercek); yollar.push(edge.yol+boy*j/n,boy/n);
      }
    }
    const geo=new InstancedBufferGeometry(), plane=new PlaneGeometry();
    geo.setIndex(plane.index);
    geo.setAttribute('position',plane.attributes.position);
    geo.setAttribute('startPt',new InstancedBufferAttribute(new Float32Array(starts),3));
    geo.setAttribute('endPt',new InstancedBufferAttribute(new Float32Array(ends),3));
    geo.setAttribute('ids',new InstancedBufferAttribute(new Float32Array(ids),3));
    geo.setAttribute('yol',new InstancedBufferAttribute(new Float32Array(yollar),2));
    geo.instanceCount=ids.length/3;
    plane.dispose();
    const material=new ShaderMaterial({
      uniforms:{uCamKm:this.world.uniforms.uCamKm,uDay:this.world.uniforms.uDay,uAlpha:{value:1},show:this.alpha,glow:this.glow,fresh:this.fresh,since:this.since,pixel:this.pixel,aspect:this.aspect,selected:this.selected},
      transparent:true,depthWrite:false,polygonOffset:true,polygonOffsetFactor:-1,polygonOffsetUnits:-2,
      vertexShader:`
        attribute vec3 startPt,endPt,ids; attribute vec2 yol;
        uniform float selected, pixel, aspect, show, fresh, since; uniform sampler2D glow;
        varying float edge, strength, activeLine, lit, boy;
        void main(){
          lit=texelFetch(glow,ivec2(int(ids.x),0),0).r; if(ids.y>-.5) lit=max(lit,texelFetch(glow,ivec2(int(ids.y),0),0).r);
          boy=yol.x+yol.y*(position.x+.5);
          float wave=(ids.x==fresh||ids.y==fresh)&&since>0.?exp(-since*1.1):0.;
          if(show<.004&&lit<.5){ gl_Position=vec4(2.,2.,2.,1.); return; }
          lit*=1.+3.*wave;
          strength=ids.z;
          activeLine=(ids.x==selected||ids.y==selected)?1.:0.;
          vec4 a=projectionMatrix*modelViewMatrix*vec4(startPt,1.);
          vec4 b=projectionMatrix*modelViewMatrix*vec4(endPt,1.);
          vec2 dir=normalize((b.xy/b.w-a.xy/a.w)*vec2(aspect,1.));
          vec4 c=mix(a,b,position.x+.5);
          edge=position.y*2.;
          vec2 offset=vec2(-dir.y,dir.x)*edge*(max(show*(.86+.32*strength+.55*activeLine),step(.5,lit)*(1.5+lit*.75)))+dir*position.x*.7;
          c.xy+=offset*pixel*c.w/vec2(aspect,1.);
          gl_Position=c;
        }`,
      fragmentShader:`
        uniform float uAlpha,uDay,show,uCamKm;
        varying float edge,strength,activeLine,lit,boy;
        void main(){
          vec3 c=mix(vec3(.58,.65,.79),vec3(.99,.88,.61),uDay);
          c=mix(c,vec3(.047,.031,.019),uDay*smoothstep(.22,.88,abs(edge)));
          float alpha=(.44+.19*strength+.33*activeLine)*(1.-smoothstep(.31,1.,abs(edge)));
          // Yaklaşık sınır kesikli: kesik boyu ekranda aşağı yukarı sabit kalır
          float kesik=smoothstep(.2,.3,abs(fract(boy/exp2(floor(log2(max(uCamKm,12.)*.022)+.5)))-.5));
          alpha*=show*mix(mix(.12,1.,kesik),1.,strength);
          if(lit>.5){ float e=abs(edge); float core=1.-smoothstep(.2,.42,e), halo=pow(1.-e,2.)*.5; c=vec3(.42,1.6,1.8)*(.55+.45*lit); alpha=max(alpha,max(core*.72,halo)); }
          gl_FragColor=vec4(c+activeLine*.43,alpha);
          ${output}
        }`,
    });
    this.mesh=new Mesh(geo,material);
    this.mesh.frustumCulled=false;
    this.object.add(this.mesh);
    this.sampled=this.world.camKm(); this.cursor=geo.instanceCount;
    this.sample(this.cursor);
  }
  private sample(budget:number){
    const geometry=this.mesh!.geometry;
    const a=geometry.attributes.startPt as InstancedBufferAttribute;
    const b=geometry.attributes.endPt as InstancedBufferAttribute;
    const end=Math.max(0,this.cursor-budget);
    while(this.cursor>end){
      const i=--this.cursor;
      this.world.onGround(xToLon(a.getX(i)),zToLat(a.getZ(i)),58,this.temp);
      a.setY(i,this.temp.y);
      this.world.onGround(xToLon(b.getX(i)),zToLat(b.getZ(i)),58,this.temp);
      b.setY(i,this.temp.y);
    }
    a.needsUpdate=b.needsUpdate=true;
  }
  tick(dt:number){
    this.since.value+=dt;
    if(!this.mesh||(!this.target&&!this.alpha.value&&!this.known.length)){ this.object.visible=false; return; }
    this.alpha.value=clamp(this.alpha.value+(this.target?1:-1)*(this.world.reducedMotion?1:dt/.3));
    this.object.visible=true;
    this.pixel.value=2/Math.max(1,this.world.renderer.domElement.clientHeight);
    this.aspect.value=this.world.camera.aspect;
    if(Math.abs(this.sampled-this.world.camKm())>.25*this.sampled){
      this.sampled=this.world.camKm();
      this.cursor=this.mesh.geometry.instanceCount;
    }
    if(this.cursor) this.sample(1400);
  }
}
