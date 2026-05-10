import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { PNG } = require('../web_viewer/node_modules/pngjs');
const { decodeBLP, getBLPImageData } = require('../web_viewer/node_modules/war3-model');

const [input, output] = process.argv.slice(2);

if (!input || !output) {
  console.error('Usage: node blp_to_png.mjs input.blp output.png');
  process.exit(2);
}

const bytes = fs.readFileSync(input);
const blp = decodeBLP(new Uint8Array(bytes).buffer);
const imageData = getBLPImageData(blp, 0);
const png = new PNG({ width: blp.width, height: blp.height, inputHasAlpha: true });
png.data = Buffer.from(imageData.data.buffer);

fs.mkdirSync(path.dirname(output), { recursive: true });
fs.writeFileSync(output, PNG.sync.write(png));
