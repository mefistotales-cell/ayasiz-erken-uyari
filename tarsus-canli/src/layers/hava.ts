import type { Raycaster } from 'three';
import type { Hava } from '../../shared/contract';
import type { World } from '../world/types';
import { Layer } from './common';
import type { Yerler } from './yerler';

// Delegate layout and drawing to the shared atlas, even with city names off.
export class HavaView extends Layer<Hava> {
  constructor(w:World,private cities:Yerler){
    super(w,'hava',42);
    cities.weather=this;
  }
  get points() {return this.sites;}
  get enabled() {return !!this.target;}
  protected build(){ this.cities.matchWeather(); }
  tick(dt:number,t:number) {
    super.tick(dt,t);
    if(this.object.visible && !this.cities.object.visible) this.cities.layout(dt);
  }
  pick(ray:Raycaster){ return this.enabled?this.cities.hitLabel(ray,true)??super.pick(ray):null; }
}

export function glyph(ctx:CanvasRenderingContext2D,x:number,code:number,night:boolean){
  ctx.save();
  ctx.translate(x,16);
  ctx.shadowColor='rgba(0,0,0,.88)';
  ctx.shadowBlur=night?3:0;
  ctx.lineWidth=1.6;
  ctx.lineCap='round';
  ctx.strokeStyle=ctx.fillStyle='#ff3030';
  if(code<=1){
    if(night) {
      ctx.beginPath(); ctx.arc(0,0,6,.22,4.35); ctx.quadraticCurveTo(-3,2,6,1.3); ctx.fill();
    } else {
      ctx.beginPath();ctx.arc(0,0,3.8,0,Math.PI*2);ctx.fill();
      for(let i=0;i<8;i++){
        ctx.rotate(Math.PI/4); ctx.beginPath(); ctx.moveTo(5.6,0); ctx.lineTo(7.5,0);ctx.stroke();
      }
    }
  } else if(code>=45 && code<50) {
    for(let i=-1;i<=1;i++){ctx.beginPath();ctx.moveTo(-6+i,3*i);ctx.lineTo(6+i,3*i);ctx.stroke();}
  } else {
    ctx.translate(0,code>=50?-2:0);
    ctx.beginPath();ctx.moveTo(-5,3);
    ctx.bezierCurveTo(-10,3,-9,-3,-5,-3);
    ctx.bezierCurveTo(-4,-9,4,-8,4,-3);
    ctx.bezierCurveTo(9,-3,9,3,5,3);ctx.fill();
    if(code>=95) {ctx.beginPath();ctx.moveTo(0,2);ctx.lineTo(-2,6);ctx.lineTo(2,6);ctx.lineTo(0,9);ctx.stroke();}
    else if(code>=50) for(let i=-1;i<=1;i++){
      ctx.beginPath();ctx.moveTo(4*i,5);ctx.lineTo(4*i-(code>=71&&code<=77?0:1.2),7);ctx.stroke();
    }
  }
  ctx.restore();
}
