import { BufferGeometry, Float32BufferAttribute, Mesh, Vector3, type BufferAttribute, type ShaderMaterial } from 'three';
import type { World } from '../world/types';
import { xToLon, zToLat } from '../world/geo';
import { dispose, Layer, output, type PointData } from './common';

// Indexed regular patches keep the samples shared at every edge. Elevations
// stream in with the terrain, so re-sample in bounded chunks after a zoom.
export class Grid {
  positions:number[]=[];
  uv:number[]=[];
  params:number[]=[];
  indices:number[]=[];
  add(x:number,z:number,w:number,h:number,nx:number,ny:number,params:number[]) {
    const start=this.positions.length/3;
    for(let j=0;j<=ny;j++) for(let i=0;i<=nx;i++){
      const u=i/nx, v=j/ny;
      this.positions.push(x+w*u,0,z+h*v);
      this.uv.push(u,v);
      this.params.push(...params);
      if(i<nx && j<ny) {
        const a=start+j*(nx+1)+i, b=a+nx+1;
        this.indices.push(a,b,a+1,b,b+1,a+1);
      }
    }
  }
  finish(){
    const geo=new BufferGeometry();
    geo.setIndex(this.indices);
    geo.setAttribute('position',new Float32BufferAttribute(this.positions,3));
    geo.setAttribute('uv',new Float32BufferAttribute(this.uv,2));
    geo.setAttribute('param',new Float32BufferAttribute(this.params,4));
    return geo;
  }
}
const pt=new Vector3();
export function elevate(w:World, attr:BufferAttribute, start:number, count:number, lift:number){
  for(let i=start;i<start+count;i++){
    w.onGround(xToLon(attr.getX(i)),zToLat(attr.getZ(i)),lift,pt);
    attr.setY(i,pt.y);
  }
  attr.needsUpdate=true;
}
export abstract class Surface<T extends PointData> extends Layer<T> {
  protected mesh?:Mesh<BufferGeometry,ShaderMaterial>;
  private remaining=0;
  protected replace(grid:Grid, fragment:string, uniforms?:Parameters<Layer<T>['shader']>[2]){
    if(this.mesh){ this.object.remove(this.mesh); dispose(this.mesh); }
    const geo=grid.finish();
    const material=this.shader(`
      attribute vec4 param;
      varying vec4 p;
      varying vec2 v, ground;
      void main(){
        p=param; v=uv; ground=position.xz;
        // La malla es más basta que el relieve: de cerca se adelanta hacia la cámara para que las lomas no la agujereen.
        vec4 mv=modelViewMatrix*vec4(position,1.);
        mv.xyz*=1.-mix(.06,.0,smoothstep(40.,500.,uCamKm));
        gl_Position=projectionMatrix*mv;
      }
    `,`
      varying vec4 p;
      varying vec2 v, ground;
      ${fragment}
      ${output}
      }
    `,uniforms);
    material.polygonOffset=true;
    material.polygonOffsetFactor=-1;
    material.polygonOffsetUnits=-2;
    this.mesh=new Mesh(geo,material);
    this.mesh.frustumCulled=false;
    this.object.add(this.mesh);
    const attr=geo.attributes.position as BufferAttribute;
    elevate(this.world,attr,0,attr.count,92);
    this.remaining=0;
  }
  protected frame(_dt:number,_t:number,resample:boolean){
    if(!this.mesh) return;
    const attr=this.mesh.geometry.attributes.position as BufferAttribute;
    if(resample) this.remaining=attr.count;
    if(!this.remaining) return;
    const count=Math.min(this.remaining,1200);
    this.remaining-=count;
    elevate(this.world,attr,this.remaining,count,92);
  }
}
