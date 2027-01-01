/** node --experimental-strip-types server/check.ts : bütün gerçek kaynakları çağırır. */
import { writeFileSync } from 'node:fs';
import { handle, LAYERS } from './handler.ts';
import { blankFraction, RASTERS } from './raster.ts';

const out = process.argv[2]; // yanıtların yazılacağı isteğe bağlı klasör
const rows = await Promise.all([
  ...Object.keys(LAYERS).map(async (id) => {
    const t = performance.now();
    const d: any = await (await handle(new Request(`http://x/api/katman?id=${id}`))).json();
    if (out) writeFileSync(`${out}/${id}.json`, JSON.stringify(d));
    return { katman: id, status: d.status, n: d.items.length, updatedAt: d.updatedAt, ms: Math.round(performance.now() - t), ornek: JSON.stringify(d.items[0] ?? d.note ?? '').slice(0, 170) };
  }),
  ...Object.keys(RASTERS).map(async (id) => {
    const t = performance.now();
    const res = await handle(new Request(`http://x/api/raster?id=${id}`));
    const img = new Uint8Array(await res.arrayBuffer()), png = res.headers.get('content-type') === 'image/png';
    if (out && res.ok) writeFileSync(`${out}/${id}.${png ? 'png' : 'jpg'}`, img);
    return { katman: id, status: res.ok ? 'ok' : `HTTP ${res.status}`, n: img.length, updatedAt: res.headers.get('x-data-time'), ms: Math.round(performance.now() - t), ornek: res.ok && png ? `${(blankFraction(img) * 100).toFixed(1)}% tek ton` : '' };
  }),
]);
console.log(`şimdi ${new Date().toISOString()}`);
for (const r of rows) console.log(Object.values(r).join(' | '));
