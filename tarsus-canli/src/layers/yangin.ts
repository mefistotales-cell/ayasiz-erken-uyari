import { type InstancedMesh } from 'three';
import type { Yangin } from '../../shared/contract';
import type { World } from '../world/types';
import { Layer, clamp, quadVertex } from './common';

const puffs=10;
export class YanginView extends Layer<Yangin> {
  private embers!:InstancedMesh;
  private smoke!:InstancedMesh;
  constructor(w:World) { super(w,'yangin',23); }
  protected build(){
    this.embers=this.quad(this.embers,quadVertex(true,'px*p.x'),`
      float r=dot(v,v);
      float flicker=p.y<.5 ? .94+.06*sin(5.*uTime+p.z) : 1.;
      vec3 c=mix(vec3(2.6,.19,.018),vec3(6.,2.1,.24),exp(-r*36.));
      gl_FragColor=vec4(c,(exp(-r*6.)*.78+exp(-r*90.)*.4)*flicker);
    `,this.sites.length,1);
    const count=this.sites.length*puffs;
    this.smoke=this.quad(this.smoke,quadVertex(true,'px*p.x',`
      float life=fract(p.y+uTime*.113);
      float drift=sin(p.z+life*3.1);
      c.xyz+=(mat3(viewMatrix)*vec3(.31*life*life,life,.09*life))*size*1.65;
      c.x+=drift*life*size*.14;
      size*=.27+life*1.2;
      p.w=life;
    `),`
      float r=dot(v,v);
      float density=exp(-r*4.2)*smoothstep(0.,.09,p.w)*pow(1.-p.w,1.35);
      vec3 ash=mix(vec3(.034,.026,.02),vec3(.56,.51,.44),p.w*.75+.23*v.y);
      gl_FragColor=vec4(ash*(.5+.5*uDay),density*.82);
    `,count);
    this.upload();
  }
  private upload(){
    let n=0;
    for(let i=0;i<this.sites.length;i++){
      const s=this.sites[i];
      const power=clamp(Math.log1p(Math.max(0,s.data.frpMW))/6);
      this.stamp(this.embers,i,s.pos,21+power*22,0,i*18);
      for(let j=0;j<puffs;j++)
        this.stamp(this.smoke,n++,s.pos,16+power*29,j/puffs+i*.357,i+j*6.92);
    }
    this.embers.instanceMatrix.needsUpdate=this.smoke.instanceMatrix.needsUpdate=true;
  }
  protected frame(_dt:number,_t:number,resample:boolean){ if(resample) this.upload(); }
}
