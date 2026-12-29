// Write the Blender per-ratio config whose subject margins come from the Remotion layout.
// Usage: node ratios-from-layout.mjs [--out blender-ratios.json]
import {writeFileSync} from 'node:fs';
import {parseArgs} from 'node:util';
import {layoutFor, SIZES} from './src/layout.mjs';

const {values} = parseArgs({options: {out: {type: 'string', default: 'blender-ratios.json'}}});
const config = {
  camera: 'Camera',
  subject: ['bottle', 'cap', 'carton'],
  frames: [1],
  ratios: Object.entries(SIZES).map(([name, size]) => ({
    name,
    size,
    mode: 'fit-subject',
    margins: layoutFor(...size).subjectMargins,
    dof: 'keep-look',
  })),
};
writeFileSync(values.out, `${JSON.stringify(config, null, 2)}\n`);
console.log(`wrote ${values.out}`);
