import { type InstancedMesh } from 'three';
import type { Olcum } from '../../shared/contract';
import type { World } from '../world/types';
import { Layer, quadVertex } from './common';

/** İstasyonlar: yere oturan halka ve ortasında ölçülen sıcaklığın renginde nokta. Renk yalnız sayıyı okutur, uyarı seviyesi değildir. */
export class OlcumView extends Layer<Olcum> {
  private disk!: InstancedMesh;
  constructor(w: World) { super(w, 'olcum', 24); }
  protected build() {
    this.disk = this.quad(this.disk, quadVertex(true, '30.*px'), `
      float r=length(v), px=1./15.;
      vec3 soguk=vec3(.35,.72,2.2), ilik=vec3(.5,1.7,1.1), sicak=vec3(2.2,.95,.2);
      vec3 c=p.x<.5?mix(soguk,ilik,p.x*2.):mix(ilik,sicak,p.x*2.-1.);
      float ic=1.-smoothstep(.34-px*.5,.34+px*.5,r), halka=1.-smoothstep(px*.9,px*1.7,abs(r-.62)), zemin=1.-smoothstep(.78-px,.78,r);
      float nabiz=p.y>.5?0.:smoothstep(.12,0.,abs(r-fract(uTime*.35)))*(1.-fract(uTime*.35))*.5;
      gl_FragColor=vec4(mix(vec3(.004,.02,.03),c,max(ic,halka)),max(max(ic,halka),max(zemin*.72,nabiz)));
      if(nabiz>zemin) gl_FragColor.rgb=c;
    `);
    (this.disk.material as import('three').ShaderMaterial).depthTest = false;
    this.upload();
  }
  private upload() {
    this.sites.forEach((s, i) => this.stamp(this.disk, i, s.pos, Math.min(1, Math.max(0, s.data.tempC / 30)), +(Date.now() - Date.parse(s.data.at) > 2 * 3600e3)));
    this.disk.instanceMatrix.needsUpdate = true;
  }
  protected frame(_dt: number, _t: number, resample: boolean) { if (resample) this.upload(); }
}
