// Export all 44 single-solid R2 Z-up STEP parts into binary STL meshes (mm) for MuJoCo.
const fs = require('node:fs');
const path = require('node:path');
const r = require('../cad/workspace/gate02_core/node_modules/replicad');
const wasm = require('../cad/workspace/gate02_core/node_modules/replicad-opencascadejs');

const STEP_DIR = path.resolve(__dirname, '../cad/workspace/gate02_r2/step');
const OUT_DIR = path.resolve(__dirname, 'models/meshes_r2');

const SKIP = new Set([
  '00_FULL_R2_YUP.step',
  '00_FULL_R2_ZUP.step',
  '22_tilt_servo_adapters.step',
  '25_servo_envelope_REF.step',
]);

async function main() {
  fs.mkdirSync(OUT_DIR, { recursive: true });
  r.setOC(await (wasm.default || wasm)());
  const files = fs.readdirSync(STEP_DIR).filter(f => f.endsWith('.step') && !SKIP.has(f)).sort();
  let count = 0;
  for (const f of files) {
    const raw = fs.readFileSync(path.join(STEP_DIR, f));
    const shape = await r.importSTEP(new Blob([raw]));
    const blob = shape.blobSTL({ tolerance: 0.25, angularTolerance: 0.30, binary: true });
    const buf = Buffer.from(await blob.arrayBuffer());
    const outName = f.replace(/\.step$/i, '.stl');
    fs.writeFileSync(path.join(OUT_DIR, outName), buf);
    count++;
    if (count % 10 === 0 || count === files.length) {
      console.log(`Exported ${count}/${files.length}: ${outName} (${Math.round(buf.length / 1024)} KB)`);
    }
  }
  console.log('ALL_R2_STL_EXPORTED_OK:', count);
}

main().catch(err => { console.error(err); process.exit(1); });
