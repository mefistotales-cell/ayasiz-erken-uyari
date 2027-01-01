// Kurgu: çekilmiş karelere renk, açılış, yere bağlı yazı ve kapanış ekler, ffmpeg'e yollar.
// node kurgu.mjs <kare klasörü> <kareler.json> <yazı tipi klasörü> <çıktı.mp4|.jpg> [ilk] [son] [ses.wav]   (.jpg: yalnız "ilk" kare)
import { createRequire } from 'node:module'; import { readFileSync, writeFileSync, existsSync, readdirSync } from 'node:fs'; import { spawn } from 'node:child_process'; import { once } from 'node:events';
const { chromium } = createRequire(import.meta.url)(process.env.PLAYWRIGHT_KOK ?? 'playwright');
const [kok, json, font, cikti, a0, b0, ses] = process.argv.slice(2), K = JSON.parse(readFileSync(json)), dosya = readdirSync(kok).filter((f) => f.endsWith('.jpg')).sort(), FPS = K.fps, KAPANIS = 4;
const toplam = K.n + KAPANIS * FPS, ilk = Number(a0 ?? 0), son = Math.min(toplam, Number(b0 ?? toplam)), b64 = (f) => readFileSync(f).toString('base64');
const yuz = [['Cinzel', 'cinzel', 500], ['Cormorant', 'cormorant-garamond', 600], ['Mont', 'montserrat', 300], ['Mont', 'montserrat', 500]].flatMap(([ad, d, w]) => ['latin', 'latin-ext'].map((s) => `@font-face{font-family:${ad};font-weight:${w};src:url(data:font/woff2;base64,${b64(`${font}/${readdirSync(font).find((x) => x.startsWith(`fontsource-${d}-`) && !x.endsWith('.tgz'))}/package/files/${d}-${s}-${w}-normal.woff2`)});${s === 'latin-ext' ? 'unicode-range:U+0100-0130,U+0132-02AF,U+1E00-1EFF;' : 'unicode-range:U+0000-00FF,U+0131,U+2000-206F,U+2212;'}}`)).join('\n');
const t = await chromium.launch(), p = await t.newPage({ viewport: { width: 1920, height: 1080 } });
await p.setContent(`<style>${yuz}</style><svg width=0 height=0><filter id=renk color-interpolation-filters=sRGB><feColorMatrix values="1.02 .02 -.02 0 .012  -.01 .97 .06 0 .006  -.01 .07 .91 0 .012  0 0 0 1 0"/></filter></svg><canvas width=1920 height=1080></canvas><p style="font-family:Cinzel;font-weight:500">TARSUSİŞĞ</p><p style="font-family:Cormorant;font-weight:600">Gülek ışğ</p><p style="font-family:Mont;font-weight:300">ışğİ</p><p style="font-family:Mont;font-weight:500">ışğİ</p>`);
await p.evaluate(async (K) => {
  const yuklu = await Promise.all(['500 99px Cinzel', '600 99px Cormorant', '300 99px Mont', '500 99px Mont'].map((f) => document.fonts.load(f, 'AaİıŞşĞğ–·'))); if (yuklu.some((v) => v.length < 2)) throw new Error('yazı tipi eksik: ' + yuklu.map((v) => v.length)); const c = document.querySelector('canvas'), x = c.getContext('2d'), W = 1920, H = 1080, KE = 9 /* kırpma: yanlar ve üst; alttaki kaynak yazısı tam kalır */, F = K.fps, y = (a, b, v) => { const q = Math.min(1, Math.max(0, (v - a) / (b - a))); return q * q * (3 - 2 * q); }, hizli = (q) => 1 - (1 - q) ** 4;
  const yaz = (s, font, X, Y, ara, renk, al = 'left') => { x.font = font; x.letterSpacing = ara + 'px'; x.textAlign = al; x.fillStyle = renk; x.fillText(s, X, Y); };
  window.kare = async (src, i) => {
    const t = i / F; x.globalAlpha = 1; x.globalCompositeOperation = 'source-over'; x.filter = 'none'; x.fillStyle = '#05070a'; x.fillRect(0, 0, W, H);
    if (src) {
      const im = new Image(); im.src = 'data:image/jpeg;base64,' + src; await im.decode(); x.filter = 'url(#renk) brightness(1.13) contrast(1.1) saturate(1.14)'; x.drawImage(im, KE, 2 * KE * H / W, W - 2 * KE, H - 2 * KE * H / W, 0, 0, W, H); x.filter = 'none';
      // sinema rengi: ışıklar sıcak, gölgeler soğuk; kenarlar hafif koyu
      let g = x.createLinearGradient(0, 0, W * 0.25, H); g.addColorStop(0, 'rgba(255,196,120,.30)'); g.addColorStop(0.55, 'rgba(255,214,170,.10)'); g.addColorStop(1, 'rgba(24,70,96,.34)'); x.globalCompositeOperation = 'soft-light'; x.fillStyle = g; x.fillRect(0, 0, W, H);
      x.globalCompositeOperation = 'multiply'; g = x.createRadialGradient(W / 2, H * 0.48, H * 0.45, W / 2, H * 0.5, H * 1.08); g.addColorStop(0, '#fff'); g.addColorStop(1, '#a3a7ad'); x.fillStyle = g; x.fillRect(0, 0, W, H); x.globalCompositeOperation = 'source-over';
    }
    // açılış
    const ac = y(0.9, 2.4, t) * (1 - y(6.2, 7.3, t));
    if (ac > 0) {
      const g = x.createRadialGradient(W / 2, 430, 0, W / 2, 430, 900); g.addColorStop(0, `rgba(6,10,16,${0.5 * ac})`); g.addColorStop(1, 'rgba(6,10,16,0)'); x.fillStyle = g; x.fillRect(0, 0, W, H);
      const ara = 44 + 5 * t; x.globalAlpha = ac; x.shadowColor = 'rgba(0,0,0,.55)'; x.shadowBlur = 34; yaz('TARSUS', '500 176px Cinzel', W / 2 + ara / 2, 476, ara, '#fbf6ea', 'center'); x.shadowBlur = 0;
      const b = 230 * hizli(y(1.6, 3.4, t)); x.fillStyle = '#e3b766'; x.fillRect(W / 2 - b, 534, 2 * b, 2); x.globalAlpha = y(2.5, 3.7, t) * (1 - y(6.2, 7.3, t)); x.shadowColor = 'rgba(0,0,0,.6)'; x.shadowBlur = 14; yaz("AKDENİZ'DEN TOROSLARA", '500 27px Mont', W / 2 + 6, 590, 13, '#fbf6ea', 'center'); x.shadowBlur = 0;
    }
    // yere bağlı yazılar
    for (const q of K.yazilar) {
      const g1 = t - (q.bas - 0.2), k = y(q.son - 0.5, q.son + 0.25, t); if (g1 <= 0 || k >= 1 || i >= K.n) continue; const yr = q.yer[Math.min(K.n - 1, i)]; if (!yr) continue;
      const X = (yr[0] - KE) * W / (W - 2 * KE), Y = (yr[1] - 2 * KE * H / W) * W / (W - 2 * KE), al = 1 - k, l1 = hizli(y(0, 0.7, g1)), l2 = hizli(y(0.45, 1.3, g1)), a = y(0.7, 1.5, g1) * al, ex = X + 120, ey = Y - 210; x.font = '600 84px Cormorant'; x.letterSpacing = '1px'; const gen = Math.max(x.measureText(q.ad).width, 330) + 26;
      x.globalAlpha = a * 0.78; const gr = x.createRadialGradient(0, 0, 0, 0, 0, 1); gr.addColorStop(0, 'rgba(5,9,14,.95)'); gr.addColorStop(1, 'rgba(5,9,14,0)'); x.save(); x.translate(ex + gen / 2, ey - 12); x.scale(gen * 0.85, 190); x.fillStyle = gr; x.fillRect(-1, -1, 2, 2); x.restore();
      x.globalAlpha = al; x.strokeStyle = '#f0c878'; x.lineWidth = 2.5; x.shadowColor = 'rgba(0,0,0,.7)'; x.shadowBlur = 8; x.beginPath(); x.moveTo(X, Y); x.lineTo(X + 120 * l1, Y - 210 * l1); if (l2 > 0) x.lineTo(ex + gen * l2, ey); x.stroke();
      const n = (g1 * 0.55) % 1; x.beginPath(); x.arc(X, Y, 7, 0, 7); x.fillStyle = '#f0c878'; x.globalAlpha = al * y(0, 0.3, g1); x.fill(); x.globalAlpha = al * (1 - n) * 0.8; x.beginPath(); x.arc(X, Y, 9 + 30 * n, 0, 7); x.stroke();
      x.globalAlpha = a; x.shadowBlur = 16; yaz(q.ad, '600 84px Cormorant', ex + 14, ey - 27 + 10 * (1 - y(0.7, 1.6, g1)), 1, '#fffaf0'); x.globalAlpha = y(1.1, 1.9, g1) * al; yaz(q.bilgi, '500 25px Mont', ex + 16, ey + 42, 0.8, '#f3ead8'); x.shadowBlur = 0;
    }
    // girişte karanlıktan açılma, sonda kararma ve künye
    const sonT = K.n / F, kar = Math.max(1 - y(0, 1.4, t), y(sonT - 1.6, sonT - 0.1, t)); if (kar > 0) { x.globalAlpha = kar; x.fillStyle = '#05070a'; x.fillRect(0, 0, W, H); }
    const ku = y(sonT + 0.2, sonT + 1.1, t) * (1 - y(sonT + 3.2, sonT + 3.9, t)); if (ku > 0) { x.globalAlpha = ku; yaz('TARSUS', '500 84px Cinzel', W / 2 + 13, 520, 26, '#fbf6ea', 'center'); x.fillStyle = '#e3b766'; x.fillRect(W / 2 - 110, 556, 220, 2); yaz('Görüntü: Google Earth · Airbus, CNES / Airbus, Landsat / Copernicus', '500 21px Mont', W / 2, 606, 0.6, '#b9b4a8', 'center'); yaz('Deneme filmi', '500 21px Mont', W / 2, 642, 0.6, '#b9b4a8', 'center'); }
    x.globalAlpha = 1; return c.toDataURL('image/jpeg', 0.95).split(',')[1];
  };
}, K);
const al = async (i) => Buffer.from(await p.evaluate(([s, i]) => window.kare(s, i), [i < K.n && dosya[i + 1] ? b64(`${kok}/${dosya[i + 1]}`) : i < K.n ? b64(`${kok}/${dosya.at(-1)}`) : null, i]), 'base64');
if (cikti.endsWith('.jpg')) writeFileSync(cikti, await al(ilk));
else {
  const f = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', ...(ses ? ['-ss', String(ilk / FPS), '-i', ses, '-c:a', 'aac', '-b:a', '192k', '-shortest'] : []), '-c:v', 'libx264', '-preset', 'medium', '-crf', process.env.CRF ?? '20', '-maxrate', process.env.HIZ ?? '16M', '-bufsize', '24M', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', cikti], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let i = ilk; i < son; i++) { if (!f.stdin.write(await al(i))) await once(f.stdin, 'drain'); if (i % 300 === 0) console.log(i, '/', son); } f.stdin.end(); await once(f, 'close');
}
await t.close();
