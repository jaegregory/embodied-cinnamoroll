// GATE-02, millimetres. +X forward, +Y left, +Z up. Parts share a world origin.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const r = require('../gate02_core/node_modules/replicad'), wasm = require('../gate02_core/node_modules/replicad-opencascadejs');
const hash = bytes => crypto.createHash('sha256').update(bytes).digest('hex');
const src = path.resolve(__dirname,'../cinnamoroll_sw_equations.txt');
const input = fs.readFileSync(src);
const p = {};
for (const raw of input.toString('utf8').replace(/^\uFEFF/,'').split(/\r?\n/)) {
  const line = raw.trim();
  if (!line || line.startsWith('"===')) continue;
  const m = /^"(\w+)"\s*=\s*(.*)$/.exec(line);
  if (!m || Object.hasOwn(p,m[1])) throw Error('Equation: '+line);
  const v = /^(-?[\d.]+)(mm|deg)$/.exec(m[2]);
  const sub = /^"(\w+)"\s*-\s*"(\w+)"$/.exec(m[2]);
  const n = v ? +v[1] : sub ? p[sub[1]]-p[sub[2]] : NaN;
  if (!Number.isFinite(n)) throw Error(line);
  p[m[1]]=n;
}
const {Yaw_Bearing_OD:od,Yaw_Bearing_ID:id,Yaw_Bearing_Height:h,Yaw_Bearing_Center_Z:bz,
  Yaw_Turntable_Top_Z:deck, Center_Hollow_Cable_ID:wire, UJoint_Center_Z:u,
  Neck_Attach_Fwd_a:a,Neck_Attach_Lat_b:b, Neck_Horn_Radius_r:arm,
  Neck_Pushrod_Length_L:L,Neck_Servo_Shaft_X:sx,Neck_Servo_Shaft_Z:sz,
  Head_Width_Y:W,Head_Depth_X:D,Head_Height_Z:H,Head_Shell_Wall:t,
  Eye_Center_Z:cz,Eye_Lateral_Offset:eye,Cam_Aperture_Dia:cam,
  Ear_Root_Lat_Y:ey,Ear_Root_Z:ez}=p;
const lo=bz-h/2, hi=bz+h/2, pi=Math.PI;
const close=(x,y)=>Math.abs(x-y)<1e-6;
if (![od,id,h,bz,deck,wire,u,a,b,arm,L,sx,sz,W,D,H,t,cz,eye,cam,ey,ez].every(Number.isFinite)
  || !close(sz+L,u) || !close(sx+arm,a) || p.Neck_Attach_Height_hu!==0
  || p.Rod_End_Bore_Axis!==90 || lo!==48 || hi!==55 || deck!==59
  || wire>11 || t<1.5 || t>2.5 || !(id>=29 && id<=31 && od>=41 && od<=43)
  || a<17 || a>19 || b<17 || b>19 || !close(u,118) || !close(cz-u,37) || !close(ez-u,36)
  || Math.abs(ey-56)>1 || W<116 || H<80 || D<84) throw Error('Interface outside R1 range. Redesign datums.');
const Z=[0,0,1],Y=[0,1,0],X=[1,0,0], signs=[-1,1];
const box=(x,y,z,i,j,k)=>r.makeBox([Math.min(x,i),Math.min(y,j),z],[Math.max(x,i),Math.max(y,j),k]);
const cyl=(rad,z0,z1,x=0,y=0)=>r.makeCylinder(rad,z1-z0,[x,y,z0],Z);
const yhole=(rad,y0,y1,x,z)=>r.makeCylinder(rad,Math.abs(y1-y0),[x,Math.min(y0,y1),z],Y);
const xhole=(rad,x0,x1,y,z)=>r.makeCylinder(rad,x1-x0,[x0,y,z],X);
const ring=(ro,ri,z0,z1)=>cyl(ro,z0,z1).cut(cyl(ri,z0-1,z1+1));
function drill(part,n,pcd,rad,z0,z1,phase=0) {
  for(let j=0;j<n;j++) {
    const q=phase+2*pi*j/n;
    part=part.cut(cyl(rad,z0,z1,pcd/2*Math.cos(q),pcd/2*Math.sin(q)));
  }
  return part;
}
const parts=new Map();
function add(name,shape,role) { parts.set(name,{shape,role}); }

// Standard addendum, sampled involute flanks. No production root fillets or hub spline.
function gear(n,x,y,phase) {
  const m=0.8, phi=pi/9, rp=m*n/2, rb=rp*Math.cos(phi), rf=rp-1.25*m, ra=rp+m;
  const half=pi/(2*n)-0.05/(2*rp), pts=[];
  for(let i=0;i<n;i++){
    const q=i*2*pi/n+phase;
    function point(rad,ang){pts.push([x+rad*Math.cos(q+ang),y+rad*Math.sin(q+ang)]);}
    const start=Math.max(rb,rf);
    const ang=rad=>{const beta=Math.acos(Math.min(1,rb/rad));return half+Math.tan(phi)-phi-Math.tan(beta)+beta;};
    if(rf<rb) point(rf,-ang(start));
    for(let j=0;j<=5;j++){const d=start+(ra-start)*j/5;point(d,-ang(d));}
    point(ra,0);
    for(let j=5;j>=0;j--){const d=start+(ra-start)*j/5;point(d,ang(d));}
    if(rf<rb) point(rf,ang(start));
    point(rf,pi/n);
  }
  const plot=r.draw(pts[0]);
  for(const xy of pts.slice(1)) plot.lineTo(xy);
  return plot.close().sketchOnPlane('XY',39.8).extrude(5);
}
function yaw(){
  // Inner race rotates. Outer ring rests on a 2 mm ledge under the bearing.
  let seat=ring(30,19.5,lo-2,hi-1.5).cut(cyl(od/2+0.05,lo,hi+1));
  seat=drill(seat,4,53,1.35,lo-3,hi+1,pi/4);
  add('01_yaw_seat',seat,'stationary, bottom shoulder');
  let keeper=ring(30,19.5,hi-1.5,hi+0.7).cut(cyl(od/2+0.1,hi-2,hi));
  keeper=drill(keeper,4,53,1.35,hi-2,hi+1,pi/4);
  add('02_outer_keeper',drill(keeper,4,53,2.6,hi-0.75,hi+1,pi/4),'counterbore for low-head M2.5, measure head');
  add('03_bearing_REF',ring(od/2,id/2,lo,hi),'6806 envelope only');
  let disk=cyl(38,hi+1,deck).fuse(cyl(16.6,hi,hi+1))
    .fuse(cyl(id/2-0.02,lo,hi)).fuse(cyl(8,40,lo)).cut(cyl(wire/2,38,deck+1));
  disk=drill(disk,3,22,0.8,lo-1,lo+5);
  disk=drill(disk,4,26,0.8,hi+0.15,deck+1,pi/4);
  for(const side of signs) for(const x of [-16,8]) disk=disk.cut(cyl(1.15,55,60,x,side*28));
  add('04_hollow_table',disk,'rotor with journal, central cable passage, pilot and bracket pattern');
  add('05_inner_spacer',drill(ring(16.6,8.1,44.8,lo),3,22,1.15,44,lo+1),'inner clamp, shim to actual bearing');
  const driven=gear(36,0,0,0).cut(cyl(8.1,39,46));
  add('06_yaw_36T',drill(driven,3,22,1.15,39,46),'driven, validate runout');
  add('07_yaw_24T',gear(24,0,-24,pi/24).cut(cyl(3,39,46,0,-24)),'driver, provisional blank bore');
}
function neck(){
  let mast=drill(cyl(16,deck,deck+4),4,26,1.15,deck-1,deck+5,pi/4);
  mast=mast.fuse(cyl(10,deck+4,u-17)).cut(cyl(wire/2,deck-1,u-20))
    .cut(box(-12,-5.5,u-34,0,5.5,u-21));
  let bridge=box(-11,-b-6,u+11,a+5,b+6,u+14);
  for(const s of signs){
    const lr=s===1?'L':'R', y=s*b;
    mast=mast.fuse(box(-4,s*6,u-18,4,s*10,u+5));
    const x=8*s;
    bridge=bridge.fuse(box(x-2,-4,u-5,x+2,4,u+11));
    for(const dx of signs) bridge=bridge.cut(cyl(1.15,u+10,u+15,dx*7,s*19));
    for(const dy of signs) {
      const yy=y+dy*4;
      bridge=bridge.fuse(box(a-4,yy-1,u-4,a+4,yy+1,u+11));
    }
    bridge=bridge.cut(yhole(1.1,y-6,y+6,a,u));
    // The neutral eye centres are on y=+/-b. Horn plate is outboard.
    const offset=9;
    const sleeve=cyl(2,sz+offset,u-offset,a,y)
      .cut(cyl(0.8,sz+offset-1,sz+offset+7.5,a,y))
      .cut(cyl(0.8,u-offset-7.5,u-offset+1,a,y));
    add('11_rod_'+lr,sleeve,'M2 pilot each end, set effective length in a jig');
    for(const [z,dir,tag] of [[sz,1,'low'],[u,-1,'high']]){
      const text=lr+'_'+tag+'_REF';
      const sphere=radius=>r.makeSphere(radius).translate([a,y,z]);
      const stem=(rad,d1,d2)=>r.makeCylinder(rad,d2-d1,[a,y,z+dir*d1],[0,0,dir]);
      const socket=yhole(4,y-1.8,y+1.8,a,z).fuse(stem(1.75,2,offset))
        .fuse(stem(0.75,offset,offset+6)).cut(sphere(2.85));
      const ball=sphere(2.8).intersect(box(a-4,y-2.35,z-4,a+4,y+2.35,z+4))
        .cut(yhole(1.05,y-4,y+4,a,z));
      add('16_eye_'+text,socket,'purchased spherical housing, schematic minor diameter');
      add('17_ball_'+text,ball,'bearing inner, through pin Y');
    }
    const ya=y+s*3, yb=y+s*5;
    let horn=box(sx,ya,sz-3,a,yb,sz+3);
    for(const [xx,rr,ri] of [[sx,5,2.5],[a,3.5,1.1]]) {
      horn=horn.fuse(yhole(rr,ya,yb,xx,sz)).cut(yhole(ri,ya-s,yb+s,xx,sz));
    }
    add('12_horn_'+lr,horn,'20 mm rocker, pilot only');
  }
  mast=mast.cut(yhole(1.55,-12,12,0,u));
  bridge=bridge.cut(xhole(1.55,-12,12,0,u));
  let spider=box(-5,-5,u-5,5,5,u+5);
  for(const s of signs) spider=spider.cut(yhole(1.5,s*2,s*6,0,u));
  spider=spider.cut(xhole(1.5,-6,6,0,u));
  add('08_lower_yoke',mast,'fixed to rotor, rear cable outlet');
  add('09_cross',spider,'one X pin and two short Y trunnions');
  add('10_upper_yoke',bridge,'pitch and roll carrier with clevises');
}
function skull(){
  // Two nested ellipsoids, nominal principal-axis wall. Carrier penetrates the lower window.
  const skin=d=>r.makeEllipsoid(D/2-d,W/2-d,H/2-d).translate([0,0,cz]);
  let cavity=skin(t);
  const floor=u+14, lip=floor+3;
  cavity=cavity.cut(box(-20,-50,floor,20,50,lip));
  for(const s of signs) cavity=cavity.cut(xhole(3.4,-50,50,s*27,cz+22));
  let shell=skin(0).cut(cavity).cut(box(-17,-28,cz-H,26,28,floor));
  // Rear draw screws, M2 clearance in rear half and pilot in nose half.
  for(const s of signs) {
    const yy=s*27;
    shell=shell
      .cut(xhole(1.15,-50,0,yy,cz+22)).cut(xhole(0.8,0,9,yy,cz+22));
    shell=shell.cut(box(-32,s*(ey-31),lip,9,s*72,ez+12));
    for(const x of [-7,7]) shell=shell.cut(cyl(0.8,floor-1,lip+1,x,s*19));
    for(const y of [30,35]) shell=shell.cut(cyl(1.1,floor-1,lip+1,-12,s*y));
    // Outside-open saddle. Output datum (0, +/-56,154). Tab rests on the split shelf.
    let holder=box(-30,s*(ey-9.5),lip,-3,s*(ey+9.5),ez+8)
      .cut(box(-31,s*(ey-6.5),lip+3,-2,s*(ey+6.5),ez+9))
      .fuse(box(-18,s*25,lip,-6,s*(ey-8),lip+3));
    for(const y of [30,35]) holder=holder.cut(cyl(1.1,lip-1,lip+4,-12,s*y));
    for(const x of [-24,-9]) holder=holder.cut(box(x-1.7,s*(ey-11),lip+6,x+1.7,s*(ey+11),lip+8));
    add('15_ear_'+(s>0?'L':'R'),holder,'saddle for strap retention, provisional output datum');
  }
  // Camera at right eye. Neutral viewing axis 15 degrees above +X.
  const angle=p.Face_Neutral_Tilt*pi/180;
  const xf=D/2*Math.sqrt(1-(eye/(W/2))**2);
  shell=shell.cut(r.makeCylinder(cam/2,28,[xf-14*Math.cos(angle),-eye,cz-14*Math.sin(angle)],
    [Math.cos(angle),0,Math.sin(angle)]));
  add('13_skull_front',shell.cut(box(-80,-80,80,0.1,80,220)),'+X, single right camera aperture');
  add('14_skull_rear',shell.cut(box(-0.1,-80,80,80,80,220)),'-X, ear saddle shelves');
}

// R2 dimensions not in the master are trial interfaces. +X front, +Y left, +Z up.
const ellipse=(rx,ry,z,h)=>r.drawEllipse(rx,ry).sketchOnPlane('XY',z).extrude(h);
const shape=(name,s,kind='PA12')=>add(name,s,kind);
const anchors=signs.flatMap(s=>signs.map(k=>[36*s,25*k]));
const servoNames=[], keepouts=[];
function motor(key,s,type){shape(key,s,type);servoNames.push(key);}
function base(){
  const v=250/0.00785, thick=v/(pi*38*44);
  let plate=ellipse(p.Base_Depth_X/2,p.Base_Width_Y/2,0,10)
    .cut(ellipse(49,55,-1,2.5)).cut(ellipse(38.25,44.25,3.5,8));
  for(const [x,y] of anchors) plate=plate.fuse(cyl(3.2,9,17,x,y)).cut(cyl(1.025,9,18,x,y));
  shape('18_base_plate',plate);
  shape('18a_ballast',ellipse(38,44,3.5,thick),'steel');
  shape('18b_mat',ellipse(48.8,54.8,0,1.5),'silicone');
  // Removable tray doubles as the ballast keeper. Battery below, PCB on side ledges.
  let tray=ellipse(34,45,10,2).cut(box(-36,-46,9,36,-5,13));
  // Full rectangular support under the cell.
  tray=tray.fuse(box(-28.2,-1,10,28.2,38.5,12));
  for(const s of signs){
    tray=tray.fuse(box(27.9*s,0,11,29.45*s,36,32))
      .fuse(box(24.5*s,5,28.35,28.5*s,34,29))
      .fuse(box(26.35*s,6,28.9,28.4*s,33,37));
    for(const y of [9,28])tray=tray.cut(box(16*s,y,9,20*s,y+3,13));
  }
  for(const y of [2,39.5])tray=tray.fuse(box(-23,y-1,11,23,y,26));

  shape('18c_power_tray',tray);
  shape('26_battery_REF',box(-27.5,4,12,27.5,38,28),'battery');
  shape('27_pcb_REF',box(-26,3,29,26,39,39),'PCB');
}
function torso(){
  const half=26.5/Math.sqrt(2);
  let wall=ellipse(48,52,10,92).cut(ellipse(46,50,9,94));
  // Seat supports start outside both gear tip circles, and are split with the shell.
  for(const [x,y] of anchors){
    const s=Math.sign(x), k=Math.sign(y);
    const tab=box(32*s,y-4,17,45*s,y+4,20.4).intersect(ellipse(47,51,16,6));
    wall=wall.fuse(tab).cut(cyl(1.35,16,22,x,y)).cut(cyl(3.45,9,17,x,y));
    wall=wall.fuse(box(14*s,k*(half-5),41.5,44*s,k*(half+5),46)
      .intersect(ellipse(47,51,41,6))).cut(cyl(1.025,41,47,s*half,k*half));
  }
  // Shoulder tubes split at X=0. Recess accepts a compact microphone cartridge.
  for(const s of signs) {
    const y=p.Mic_Shoulder_Y*s,z=p.Mic_Shoulder_Z;
    wall=wall.fuse(yhole(5.3,y,s*51,0,z)).cut(yhole(4.1,y-s,s*48,0,z))
      .cut(yhole(3,y-s,s*55,0,z));
  }
  wall=wall.fuse(xhole(5.25,41,47,0,p.Mic_Front_Z))
    .cut(xhole(4.1,40,45,0,p.Mic_Front_Z)).cut(xhole(3,40,50,0,p.Mic_Front_Z));
  // Locally flatten both rear surfaces. Outside pad lies at X=-48.
  wall=wall.fuse(box(-48,-10,52,-44,10,72)).cut(box(-46,-10.1,51.9,-42,10.1,72.1));
  wall=wall.cut(box(-51,-7,14,-37,7,20)).cut(box(-51,-12,23,-36,12,39));
  shape('19_torso_front',wall.cut(box(-60,-60,0,0.1,60,110)));
  shape('20_torso_rear',wall.cut(box(-0.1,-60,0,60,60,110)));
}
function drives(){
  // Yaw floor leaves 0.8 mm below the pinion. Slot holes for strap retention.
  let yawBase=box(-25,-33,10,13,-15,11.5);
  for(const y of [-33,-17.5]){
    yawBase=yawBase.fuse(box(-25,y,11,13,y+2.5,31));
    for(const x of [-16,4])yawBase=yawBase.cut(box(x-2,y-1,16,x+2,y+4,18));
  }
  shape('21_yaw_servo_mount',yawBase);
  motor('25a_yaw_REF',box(-22,-30.05,11.5,10,-17.95,39),'ST3032');
  for(const x of [-25,10])keepouts.push(['yaw_lug'+x,box(x,-29,32,x+3,-19,36),'25a_yaw_REF']);
  keepouts.push(['Yaw_exit',box(-29,-28,21,-22,-20,28),'25a_yaw_REF']);
  for(const s of signs){
    const side=s>0?'L':'R';
    let bracket=box(-19,23.8*s,deck,16,39*s,61);
    for(const x of [-16,8])bracket=bracket.cut(cyl(1.15,58,62,x,28*s));
    for(const y of [23.85,37.65]){
      bracket=bracket.fuse(box(-14,s*y,60,14,s*(y+1.3),76));
      for(const x of [-10,7]) bracket=bracket.cut(box(x-2,s*(y-1),67,x+2,s*(y+2),69));
    }
    // Output and horn hub clearance.
    bracket=bracket.cut(yhole(5.4,23*s,26*s,sx,sz));
    shape('22_tilt_adapter_'+side,bracket);
    const key='25'+(s>0?'b':'c')+'_tilt_'+side+'_REF';
    motor(key,box(-17,s*25.35,61,15,s*37.45,88.5),'ST3032');
    keepouts.push(['tilt_exit_'+side,box(-24,s*26,63,-17,s*32,70),key]);
    for(const x of [-20,15]) keepouts.push(['tilt_lug_'+side+x,box(x,s*26,80,x+3,s*34,84),key]);
    motor('25'+(s>0?'d':'e')+'_ear_'+side+'_REF',box(-28.25,s*(ey-6.05),138,-3,s*(ey+6.05),161.2),'SCS0009');
  }
}
function ears(){
  // Local YZ profile, station 0 at the drive axis. Two longitudinal load paths.
  for(const s of signs){
    const outline=r.draw([-7,0]).threePointsArcTo([7,0],[0,7])
      .lineTo([9,-24]).lineTo([14,-51]).lineTo([19,-81])
      .threePointsArcTo([-19,-81],[0,-100]).lineTo([-14,-51]).lineTo([-9,-24]).close();
    let spine=outline.sketchOnPlane('YZ',2).extrude(2.3)
      .fuse(xhole(6.7,0,5,0,0)).cut(xhole(2.05,-1,6,0,0));
    for (const y of [-4.5,4.5]) spine=spine.cut(xhole(0.9,-1,6,y,0));
    for(const [d,rad] of [[16,5],[30,7],[48,9],[66,7],[85,10.5]])
      spine=spine.cut(xhole(rad,1,5,0,-d));
    spine=spine.rotate(s*30,[0,0,0],X).translate([0,s*ey,ez]);
    shape(s>0?'23_ear_spine_L':'24_ear_spine_R',spine,'TPU95A');
  }
}

function stats(s) {
  const solids=s.solids.length;
  const v=Math.abs(r.measureVolume(s));
  const analyzer=new oc.BRepCheck_Analyzer(s.wrapped,true,false);
  try {
    if (!analyzer.IsValid() || !(v>0) || !solids) throw Error('BRep or volume invalid: solids='+solids+' V='+v);
  } finally {analyzer.delete();}
  return {solids,volume_mm3:v,bounds_mm:s.boundingBox.bounds};
}
let oc;
async function main() {
  oc=await (wasm.default||wasm)();
  r.setOC(oc);
  const dest=path.resolve(process.argv[2]||path.join(__dirname,'step'));
  fs.mkdirSync(dest,{recursive:false});
  const records=[];
  async function write(name,shape,role,count) {
    console.error('Checking '+name);
    const base=stats(shape);
    if(base.solids!==count) throw Error(name+' solid count '+base.solids);
    const buffer=Buffer.from(await (await shape.blobSTEP()).arrayBuffer());
    const file=name+'.step';
    fs.writeFileSync(path.join(dest,file),buffer,{flag:'wx'});
    const bytes=fs.readFileSync(path.join(dest,file));
    const reread=await r.importSTEP(new Blob([bytes]));
    const again=stats(reread);
    const delta=Math.abs(again.volume_mm3/base.volume_mm3-1);
    if (again.solids!==count || !(delta<0.001)) throw Error(file+' readback failed '+delta);
    records.push({file,role,sha256:hash(bytes),...base,readback:again,relative_volume_error:delta});
    reread.delete();
  }
  yaw(); neck(); skull(); base(); torso(); drives(); ears();
  for(const [name,{shape,role}] of parts) await write(name,shape,role,1);
  const entries=[...parts], boxes=records.map(e=>e.bounds_mm);
  const common=(s,b)=>{
    const a=s.intersect(b);
    const volume=a.solids.length ? Math.abs(r.measureVolume(a)) : 0;
    if(!Number.isFinite(volume)) throw Error("Invalid Boolean");
    a.delete();
    return volume;
  };
  const possible=(a,b)=>a[0].every((_,k)=>Math.min(a[1][k],b[1][k])-Math.max(a[0][k],b[0][k])>1e-5);
  const cache=new Map();
  function audit(filter){
    let pairs=0,exact=0;
    const clashes=[];
    for(let i=0;i<entries.length;i++)for(let j=0;j<i;j++){
      const [a,m]=entries[i], [b,n]=entries[j];
      if(!filter(a)||!filter(b)) continue;
      pairs++;
      if(!possible(boxes[i],boxes[j]))continue;
      exact++;
      const key=i+':'+j;
      if(!cache.has(key))cache.set(key,common(m.shape,n.shape));
      const v=cache.get(key);
      if(v>0.001)clashes.push({a,b,mm3:v});
    }
    return {pairs,exact,clashes};
  }
  const audits={mechanical:audit(n=>!n.endsWith('_REF')),noBlocks:audit(n=>!servoNames.includes(n)&&!/^2[67]_/.test(n)),
    fiveMotors:audit(n=>!/^2[67]_/.test(n)),full:audit(()=>true)};
  console.error('Neutral',JSON.stringify(audits));
  const leads=[];
  for(const [name,s,parent] of keepouts){
    const hits=[];
    for(const [n,v] of entries){
      if(n===parent||!possible(s.boundingBox.bounds,v.shape.boundingBox.bounds))continue;
      const mm3=common(s,v.shape);
      if(mm3>0.001) hits.push({n,mm3});
    }
    leads.push({name,bounds:s.boundingBox.bounds,hits});
  }
  const gather=names=>r.makeCompound(names.map(n=>parts.get(n).shape.clone()));
  await write('22_tilt_servo_adapters',gather(['22_tilt_adapter_L','22_tilt_adapter_R']),'group',2);
  await write('25_servo_envelope_REF',gather(servoNames),'group',5);
  const all=[...parts.keys()];
  await write('00_FULL_R2_ZUP',gather(all),'layout',all.length);
  await write('00_FULL_R2_YUP',gather(all).rotate(-90,[0,0,0],X),'layout',all.length);
  const singles=records.slice(0,parts.size);
  const sum=singles.reduce((acc,v)=>acc+v.volume_mm3,0);
  const [z,y]=records.slice(-2).map(v=>v.readback);
  for (const record of [z,y]) if(Math.abs(record.volume_mm3/sum-1)>=0.001)throw Error('Assembly volume');
  for (let j=0;j<2;j++){
    const expected=[z.bounds_mm[j][0],z.bounds_mm[j][2],-z.bounds_mm[1-j][1]];
    if(expected.some((v,k)=>Math.abs(v-y.bounds_mm[j][k])>0.05))throw Error('Y-up mismatch');
  }
  const grams={};let model_g=0;
  for(const v of singles){
    const n=v.file.slice(0,-5);
    let g;
    if(servoNames.includes(n))g=v.role==='SCS0009'?13.2:20.6;
    else if(n==='03_bearing_REF')g=25;
    else if(n==='26_battery_REF')g=85;
    else if(n==='27_pcb_REF')g=22;
    else if(/^(16|17)_/.test(n))g=1;
    else {
      const density=({steel:7.85,silicone:1.12,TPU95A:1.21})[v.role]||
        (/^0[67]_/.test(n)?1.41:n==='09_cross'?2.70:1.02);
      g=v.volume_mm3*density/1000;
    }
    grams[n]=g;model_g+=g;
    if(v.role==='TPU95A'&&g>12)throw Error('Ear overweight');
  }
  const report={ears:singles.filter(o=>o.role==='TPU95A').map(o=>({file:o.file,volume_mm3:o.volume_mm3,g:grams[o.file.slice(0,-5)]})),input_sha256:hash(input),generator_sha256:hash(fs.readFileSync(__filename)),
    parameters:p,units:'mm',kernel:'replicad-opencascadejs',records,audits,leads,grams,model_g,
    soft_shell_g:65,auxiliaries_g:45,estimate_g:model_g+110};
  if(hash(fs.readFileSync(src))!==hash(input)) throw Error('Equations changed during generation');
  fs.writeFileSync(path.join(dest,'manifest.json'),JSON.stringify(report,null,2),{flag:'wx'});
  console.error('STEP readback OK: '+records.length+' files; g='+report.estimate_g);
  if(audits.full.clashes.length) process.exitCode=2;
}
main().catch(e=>{console.error(e?.stack||e);process.exitCode=1;});
