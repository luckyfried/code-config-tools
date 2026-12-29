// Render one still per ratio, with and without safe-area guides.
// Usage: node render.mjs [--guides] [--scale 0.5] [--out out]
// Set CHROME_PATH to use an installed Chrome instead of Remotion's headless shell.
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {parseArgs} from 'node:util';
import {SIZES} from './src/layout.mjs';

const {values} = parseArgs({
  options: {
    guides: {type: 'boolean', default: false},
    scale: {type: 'string', default: '0.5'},
    out: {type: 'string', default: 'out'},
    help: {type: 'boolean', default: false},
  },
});
if (values.help) {
  console.log('node render.mjs [--guides] [--scale 0.5] [--out out]');
  process.exit(0);
}
const root = path.dirname(fileURLToPath(import.meta.url));
const serveUrl = await bundle({entryPoint: path.join(root, 'src/index.js')});
const browser = process.env.CHROME_PATH
  ? {browserExecutable: process.env.CHROME_PATH, chromeMode: 'chrome-for-testing'}
  : {};
for (const name of Object.keys(SIZES)) {
  const inputProps = {guides: values.guides};
  const composition = await selectComposition({serveUrl, id: `card-${name}`, inputProps, ...browser});
  const output = path.resolve(root, values.out, `card-${name}.png`);
  await renderStill({composition, serveUrl, output, inputProps, frame: 45, scale: Number(values.scale), ...browser});
  console.log(output);
}
