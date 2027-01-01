import type { Deprem } from '../../shared/contract';
import type { World } from '../world/types';
import { Grid, Surface } from './surface';
import { clamp } from './common';

export class DepremView extends Surface<Deprem> {
  constructor(w:World) { super(w,'deprem',16); }
  protected build(){
    const grid=new Grid();
    const now=Date.now();
    for(const s of this.sites){
      const mag=clamp(s.data.mag/5);
      const radius=10+46*mag**1.5;
      const n=Math.ceil(radius);
      const age=Math.max(0,(now-Date.parse(s.data.at))/86400000);
      grid.add(s.pos.x-radius,s.pos.z-radius,radius*2,radius*2,n,n,[mag,age,radius,0]);
    }
    this.replace(grid,`
      void main(){
        float r=2.*distance(v,vec2(.5));
        float w=clamp(fwidth(r),.001,.18);
        float strength=.65+.35*p.x;
        float age=p.y;
        float alpha=0.;
        if(age<1.){
          float t=fract(r*2.-uTime*.34);
          float lines=min(t,1.-t);
          alpha=(1.-smoothstep(w*1.15,w*2.7,lines))*(1.-r*r)*(.95-.63*age);
          alpha+=.52*exp(-r*r*86.);
        }else{
          alpha=.31*(1.-smoothstep(.0,w*1.7,abs(r-.64)))*max(.31,1.-age*.08);
        }
        vec3 c=mix(vec3(1.7,.76,.17),vec3(1.9,.11,.026),p.x);
        gl_FragColor=vec4(c,max(0.,alpha)*strength);
    `);
  }
}
