import { Vector3, type InstancedMesh } from 'three';
import type { Ucak } from '../../shared/contract';
import type { World } from '../world/types';
import { Layer, clamp, key, radians, type Site } from './common';
import { brass, canvas, dark, detail, Finish, Model, modelFragment, modelVertex, teal, Viewport, wood, type Point } from './model';

function glider() {
  const m=new Model();
  // Casco de sección hexagonal, proa de latón y cabina de cristal turquesa.
  const ring=(z:number,y:number,r:number,h:number):Point[]=>[
    [-r,y,z],[-r*.58,y+h,z],[r*.58,y+h,z],[r,y,z],[r*.57,y-h,z],[-r*.57,y-h,z],
  ];
  const nose=ring(-.44,0,.026,.027), bow=ring(-.37,0,.079,.065);
  const mid=ring(-.08,0,.093,.076), back=ring(.075,.008,.072,.054);
  const tip=ring(.424,.039,.022,.021);
  m.face(nose,dark); m.belt(nose,bow,brass); m.belt(bow,mid,wood);
  m.belt(mid,back,dark); m.belt(back,tip,wood); m.face(tip,brass);
  const glass=ring(-.18,.067,.067,.064);
  m.belt(ring(-.30,.052,.044,.016),glass,'#52dce3');
  m.belt(glass,ring(-.055,.058,.056,.025),'#16627d');
  m.belt(ring(-.061,.058,.061,.031),ring(-.033,.056,.065,.028),brass);
  for(const s of [-1,1]){
    // Vanos de lona entre los largueros. Los extremos de las alas se levantan.
    const rib=(x:number,y:number,z:number,l:number):Point[]=>[
      [s*x,y,z],[s*x,y+.02,z+.026],[s*x,y,z+l],[s*x,y-.031,z+.044],
    ];
    const ribs=[rib(.018,.012,-.24,.36),rib(.245,.035,-.193,.29),
      rib(.443,.061,-.125,.227),rib(.58,.095,-.057,.144),rib(.636,.16,.017,.066)];
    for(let i=1;i<ribs.length;i++){
      const a=ribs[i-1], b=ribs[i], cloth=i===2||i===4?teal:canvas;
      m.face([a[0],b[0],b[1],a[1]],i===4?brass:dark);
      m.face([a[1],b[1],b[2],a[2]],cloth,i===2?Finish.Star:Finish.Edged);
      m.face([a[2],b[2],b[3],a[3]],cloth,Finish.Edged);
      m.face([a[3],b[3],b[0],a[0]],wood);
    }
    m.face(ribs[4],brass);
    m.face([[0,.032,.25],[s*.21,.074,.36],[s*.19,.093,.429],[0,.055,.41]],teal,Finish.Edged);
    m.face([[0,.032,.25],[s*.21,.074,.36],[s*.187,.067,.374],[0,.036,.279]],brass);
  }
  m.face([[0,.03,.254],[0,.192,.382],[0,.195,.44],[0,.032,.421]],'#c44927',Finish.Edged);
  m.post(0,.036,.392,.023,.02,.028,brass,Finish.Lamp,5);
  m.belt(ring(-.353,0,.082,.069),ring(-.332,0,.083,.07),dark);
  m.belt(ring(.137,.011,.067,.053),ring(.159,.013,.064,.05),brass);
  // Silueta de tinta detrás de la lona clara, también por encima de las bulut.
  function shadow(){
    for(const s of [-1,1]){
      m.face([[0,.032,-.24],[s*.44,.061,-.125],[s*.636,.16,.017],[s*.6,.128,.09],[0,.032,.13]],dark,Finish.Shadow);
      m.face([[0,.032,.25],[s*.21,.074,.36],[s*.19,.093,.429],[0,.055,.41]],dark,Finish.Shadow);
    }
    m.face([[-.046,0,-.44],[.046,0,-.44],[.093,0,-.08],[0,.04,.43],[-.093,0,-.08]],dark,Finish.Shadow);
  }
  shadow();
  m.overview();
  // En vista peninsular se conservan las superficies anchas y la cola.
  for(const s of [-1,1]){
    m.face([[0,.035,-.26],[s*.39,.068,-.15],[s*.39,.06,.098],[0,.03,.13]],canvas,Finish.Edged);
    m.face([[s*.39,.068,-.15],[s*.63,.155,.01],[s*.604,.14,.106],[s*.39,.06,.098]],teal,Finish.Edged);
    m.face([[0,.032,.24],[s*.21,.074,.36],[s*.19,.093,.429],[0,.055,.41]],teal);
  }
  m.belt(bow,tip,wood);
  m.face(bow,brass);
  m.face([[0,.03,.254],[0,.192,.382],[0,.195,.44],[0,.032,.421]],'#c44927');
  shadow();
  return m.finish();
}
/** İlçe ölçeğinde 11 km yükseklik kameranın üstünde kalırdı: 1.500 m üstü dörtte birine sıkıştırılır. Gerçek yükseklik kartta yazar. */
const sahneYuksekligi=(m:number)=>m<1500?m:1500+(m-1500)*.25;
interface Flight extends Site<Ucak> {
  angle:number; age:number; east:number; north:number;
  error:Vector3; ground:Vector3;
}
export class UcakView extends Layer<Ucak,Flight> {
  private fleet!: InstancedMesh;
  private viewport=new Viewport();
  private tails!: InstancedMesh;
  private stems!: InstancedMesh;
  private targetPos = new Vector3();
  constructor(w:World) { super(w,'ucak',38); }
  protected make(data:Ucak) {
    return Object.assign(super.make(data),{ error:new Vector3(), ground:new Vector3() });
  }
  protected fix(s:Flight,data:Ucak,fresh:boolean) {
    s.data=data;
    s.shown=!data.onGround;
    s.angle=data.headingDeg*radians;
    s.age=Math.max(0,(Date.now()-Date.parse(data.at))*.001 || 0);
    s.north=Math.cos(s.angle)*data.speedMs/111320;
    s.east=Math.sin(s.angle)*data.speedMs/(111320*Math.cos(data.lat*radians));
    this.predict(s);
    if(fresh || this.world.reducedMotion || s.pos.distanceToSquared(this.targetPos)>80*80) {
      s.error.setScalar(0); s.pos.copy(this.targetPos);
    } else s.error.subVectors(s.pos,this.targetPos);
  }
  private predict(s:Flight) {
    const dt=this.world.reducedMotion ? 0 : Math.min(s.age,180); // más allá, la estimación ya no vale: se queda quieto
    const lon=s.data.lon+s.east*dt, lat=s.data.lat+s.north*dt;
    this.world.project(lon,lat,sahneYuksekligi(s.data.altM),this.targetPos);
    if(key(s.data)===this.selected && this.world.camKm()<140) this.world.onGround(lon,lat,9,s.ground);
  }
  protected resampleSite() {} // Flight positions are recomputed each frame.
  protected build() {
    const material=this.shader(modelVertex,modelFragment);
    material.depthWrite=true;
    this.fleet=this.batch(this.fleet,glider(),material,this.sites.length,2);
    this.tails=this.quad(this.tails,`
      varying vec2 v;
      varying vec4 p;
      void main(){
        p=instanceMatrix[0]; v=uv;
        float z=p.z*(.36+uv.y*p.y);
        float x=position.x*p.z*(.24+.27*uv.y);
        vec4 c=modelViewMatrix*instanceMatrix[3];
        vec3 axis=mat3(modelViewMatrix)*vec3(-sin(p.x),0.,cos(p.x));
        c.xyz+=axis*z;
        c.xy+=vec2(axis.y,-axis.x)*(x*inversesqrt(max(.01,dot(axis.xy,axis.xy))));
        gl_Position=projectionMatrix*c;
      }`,`
        float x=v.x-.5, fade=1.-v.y;
        float core=exp(-116.*x*x), halo=exp(-18.*x*x);
        float a=fade*fade*(.54*halo+.46*core)*(.92+.08*cos(v.y*14.-uTime*4.));
        gl_FragColor=vec4(vec3(.42,1.75,1.95)*(.62+.52*core),a*p.w);
      `);
    this.stems=this.quad(this.stems,`
      varying vec2 v;
      varying vec4 p;
      void main(){
        v=uv; p=instanceMatrix[0]; vec4 c=instanceMatrix[3];
        c.y=mix(p.x,c.y,uv.y);
        c=modelViewMatrix*c; c.x-=c.z*uPixel*position.x*1.35;
        gl_Position=projectionMatrix*c;
      }`,`
        gl_FragColor=vec4(vec3(1.4,1.3,1.),.5*(1.-smoothstep(70.,140.,uCamKm)));
      `);
  }
  protected frame(dt:number) {
    const km=this.world.camKm();
    const decay=Math.exp(-dt*.52);
    const narrow=Math.max(.6,Math.min(1,this.world.renderer.domElement.clientWidth/1000));
    const stem=km<140 && !!this.selected && !!this.byId.get(this.selected)?.shown; // hilo hasta el suelo, solo en el avión elegido
    this.viewport.update(this.world.camera);
    detail(this.fleet,km>420);
    let n=0;
    for(let i=0;i<this.sites.length;i++){
      const s=this.sites[i];
      if(!s.shown) continue;
      s.age=Math.min(s.age+dt,300);
      this.predict(s);
      s.pos.copy(this.targetPos).add(s.error.multiplyScalar(decay));
      if(stem && key(s.data)===this.selected) this.stamp(this.stems,0,s.pos,s.ground.y);
      const near=this.near(s.pos); s.far=!near; if(!near || !this.viewport.contains(s.pos,1.5)) continue;
      const size=near*narrow*Math.max(.052,Math.min(25,(10+39/(1+km/90))*this.unitsPerPixel(s.pos)));
      this.matrix.makeRotationY(-s.angle).multiplyScalar(size).setPosition(s.pos);
      this.matrix.elements[15]=1;
      this.fleet.setMatrixAt(n,this.matrix);
      const speed=clamp(s.data.speedMs/265);
      this.stamp(this.tails,n,s.pos,s.angle,1+speed*2.25,size,speed*clamp((s.data.altM-120)/2500));
      n++;
    }
    this.fleet.count=this.tails.count=n;
    this.fleet.instanceMatrix.needsUpdate=this.tails.instanceMatrix.needsUpdate=true;
    this.stems.count=+stem;
    if(stem) this.stems.instanceMatrix.needsUpdate=true;
  }
}
