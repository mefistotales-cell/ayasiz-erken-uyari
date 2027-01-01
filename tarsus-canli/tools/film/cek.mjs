// Filmi kare kare çeker: node cek.mjs <adres> <çıktı.mp4> <ilk> <son> [en] [boy] [adım]
// ilk=zaman: her durağın karesini .json olarak yazar (karo.py gölgeler için okur). Sunucu: npx vite --port 5199. Tek kare için ilk=son verilir ve .jpg yazılır.
import { createRequire } from 'node:module';
import { spawn } from 'node:child_process';
import { writeFileSync } from 'node:fs';
const { chromium } = createRequire(process.env.PLAYWRIGHT_KOK || import.meta.url)('playwright');
const [, , adres, cikti, ilk, son, en = '1920', boy = '1080', adim = '1'] = process.argv;
const b = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
const p = await b.newPage({ viewport: { width: +en, height: +boy }, deviceScaleFactor: 1 });
p.on('pageerror', (e) => console.log('[hata]', e.message.slice(0, 300)));
await p.goto(`${adres}/?film`); await p.waitForFunction(() => window.film?.hazir(), null, { timeout: 90000 });
const bilgi = await p.evaluate(() => ({ toplam: film.toplam, sure: film.sure, fps: film.fps })); console.log(JSON.stringify(bilgi));
if (ilk === 'zaman') { writeFileSync(cikti, JSON.stringify({ toplam: bilgi.toplam, durak: await p.evaluate(() => film.zaman()) })); console.log('yazıldı', cikti); await b.close(); process.exit(0); }
const kareler = ilk.includes(',') ? ilk.split(',').map(Number) : null, t0 = Date.now(); let n = 0;
if (kareler || ilk === son) for (const f of kareler ?? [+ilk]) { const t = Date.now(); writeFileSync(cikti.replace('#', f), Buffer.from(await p.evaluate((f) => film.kare(f, true), f), 'base64')); console.log('kare', f, Date.now() - t, 'ms'); }
else {
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(bilgi.fps / +adim), '-i', '-', '-c:v', 'libx264', '-preset', 'fast', '-crf', '17', '-pix_fmt', 'yuv420p', '-threads', '1', cikti], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let f = +ilk; f < Math.min(+son, bilgi.toplam); f += +adim) { const j = Buffer.from(await p.evaluate(([f, a]) => film.kare(f, a), [f, n === 0]), 'base64'); if (!ff.stdin.write(j)) await new Promise((c) => ff.stdin.once('drain', c)); if (++n % 100 === 0) console.log(f, ((Date.now() - t0) / n).toFixed(0), 'ms/kare'); }
  ff.stdin.end(); await new Promise((c) => ff.on('close', c)); console.log('bitti', n, 'kare', ((Date.now() - t0) / n).toFixed(0), 'ms/kare');
}
await b.close();
