// Independent checks consuming only the new R2 outputs.
const fs=require('node:fs'), path=require('node:path'), sha=b=>require('node:crypto').createHash('sha256').update(b).digest('hex');
const r=require('../gate02_core/node_modules/replicad'), wasm=require('../gate02_core/node_modules/replicad-opencascadejs');
const folder=path.resolve(process.argv[2]||path.join(__dirname,'step'));
async function run(){
  const m=JSON.parse(fs.readFileSync(path.join(folder,'manifest.json')));
  if(sha(fs.readFileSync(path.join(__dirname,'build_r2.cjs')))!==m.generator_sha256)throw Error('Source mismatch');
  const files=m.records;
  if(files.length!==48||new Set(files.map(o=>o.file)).size!==48) throw Error('File count');
  for(const row of files) {
    const bytes=fs.readFileSync(path.join(folder,row.file));
    if(sha(bytes)!==row.sha256||row.relative_volume_error>=0.001||row.readback.solids!==row.solids)throw Error(row.file);
  }
  const single=files.filter(o=>!['group','layout'].includes(o.role));
  if(single.some(o=>o.solids!==1)||single.length!==44)throw Error('Not single solids');
  r.setOC(await (wasm.default||wasm)());
  const cache=new Map();
  async function load(prefix){
    if(!cache.has(prefix)){
      const item=single.find(o=>o.file.startsWith(prefix));
      if(!item) throw Error(prefix);
      cache.set(prefix,await r.importSTEP(new Blob([fs.readFileSync(path.join(folder,item.file))])));
    }
    return cache.get(prefix);
  }
  const clearances={};
  for (const [a,b] of [['03_','04_'],['01_','03_'],['02_','04_'],['25a','07_'],['27_','06_'],['26_','27_'],['22_tilt_adapter_L','19_'],['25b','19_'],['25b','12_horn_L'],['25d','23_'],['23_','13_'],['26_','19_'],['27_','19_']]){
    const d=r.measureDistanceBetween(await load(a),await load(b));
    if(!Number.isFinite(d)) throw Error('Invalid gap '+a+b);
    clearances[a+' / '+b]=d;
  }
  const shoulder_radii=[Math.hypot(14,38.95),Math.hypot(17,37.45),Math.hypot(24,32),Math.hypot(20,34)];
  const mic_clearance_bound=42-Math.max(...shoulder_radii);
  // Exact split shoulder tube reduced to its full sleeve for conservative checks.
  const sleeve=r.makeCylinder(5.3,9,[0,42,72],[0,1,0]).cut(r.makeCylinder(4.1,7,[0,41,72],[0,1,0]))
    .cut(r.makeCylinder(3,12,[0,41,72],[0,1,0]));
  const checkpoints=[];
  for(const ang of [-40,-32,-28,-24,0,24,28,32,40])for(const id of ['22_tilt_adapter_L','25b']){
    const moving=(await load(id)).clone().rotate(ang,[0,0,0],[0,0,1]);
    const d=r.measureDistanceBetween(moving,sleeve);
    if(!Number.isFinite(d)||d<mic_clearance_bound-0.001)throw Error('Shoulder check failed '+ang);
    checkpoints.push({id,ang,d});
  }
  const totals=Object.values(m.grams).reduce((a,b)=>a+b,0)+m.soft_shell_g+m.auxiliaries_g;
  if(Math.abs(totals-m.estimate_g)>0.001)throw Error('Mass mismatch');
  const report={hashes:files.length,max_relative_error:Math.max(...files.map(o=>o.relative_volume_error)),
    layout:files.slice(-2).map(o=>o.readback),totals,clearances,mic_clearance_bound,checkpoints,
    contact_warnings:m.leads.filter(v=>v.hits.length),ears:m.ears,audits:m.audits};
  console.log(JSON.stringify(report,null,2));
  fs.writeFileSync(path.join(folder,'checks.json'),JSON.stringify(report,null,2),{flag:'wx'});
}
run().catch(e=>{console.error(e?.stack||e);process.exitCode=1;});
