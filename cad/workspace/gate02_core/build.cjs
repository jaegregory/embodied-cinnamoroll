// GATE-02, millimetres. +X forward, +Y left, +Z up. Parts share a world origin.
const fs = require('node:fs'), path = require('node:path'), crypto = require('node:crypto');
const r = require('replicad'), wasm = require('replicad-opencascadejs');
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
const box=(x,y,z,i,j,k)=>r.makeBox([x,Math.min(y,j),z],[i,Math.max(y,j),k]);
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
  yaw(); neck(); skull();
  for(const [name,{shape,role}] of parts) await write(name,shape,role,1);
  // Non-mated layout. Test nominal assembly for positive-volume intersections.
  const clashes=[];
  const entries=[...parts], boxes=records.map(e=>e.bounds_mm);
  for(let i=0;i<entries.length;i++) for(let j=0;j<i;j++){
    if([0,1,2].some(k=>Math.min(boxes[i][1][k],boxes[j][1][k])-Math.max(boxes[i][0][k],boxes[j][0][k])<1e-4)) continue;
    const overlap=entries[i][1].shape.intersect(entries[j][1].shape);
    if(overlap.solids.length){
      const volume=Math.abs(r.measureVolume(overlap));
      if(!Number.isFinite(volume)) throw Error('Invalid common volume');
      if(volume>0.001) clashes.push([entries[i][0],entries[j][0],volume]);
    }
    overlap.delete();
  }
  const layout=r.makeCompound(entries.map(([,e])=>e.shape.clone()));
  await write('00_NEUTRAL',layout,'layout',parts.size);
  const report={input_sha256:hash(input),generator_sha256:hash(fs.readFileSync(__filename)),
    parameters:p,units:'mm',kernel:'replicad-opencascadejs',records,neutral_clashes_mm3:clashes};
  if(hash(fs.readFileSync(src))!==hash(input)) throw Error('Equations changed during generation');
  fs.writeFileSync(path.join(dest,'manifest.json'),JSON.stringify(report,null,2),{flag:'wx'});
  console.error('STEP readback OK: '+records.length+' files. Neutral clashes: '+JSON.stringify(clashes));
  if(clashes.length) process.exitCode=2;
}
main().catch(e=>{console.error(e?.stack||e);process.exitCode=1;});

