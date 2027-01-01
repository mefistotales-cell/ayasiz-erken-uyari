import { resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { defineConfig, type Plugin, type PreviewServer, type ViteDevServer } from 'vite';

type Handler = typeof import('./server/handler');
/** Geliştirmede ve önizlemede /api/* yayındaki işleyicinin aynısından geçer. */
const api = (): Plugin => ({
  name: 'api-local',
  configureServer: (server) => serve(server, () => server.ssrLoadModule('/server/handler.ts') as Promise<Handler>),
  configurePreviewServer: (server) => serve(server, () => import(pathToFileURL(resolve('server/handler.ts')).href) as Promise<Handler>),
});
function serve(server: ViteDevServer | PreviewServer, load: () => Promise<Handler>) {
  server.middlewares.use(async (req, res, next) => {
    if (!req.url?.startsWith('/api/')) return next();
    try {
      const tag = req.headers['if-none-match'];
      const r = await (await load()).handle(new Request(`http://localhost${req.url}`, { method: req.method, headers: tag ? { 'If-None-Match': tag } : {} }));
      res.statusCode = r.status;
      r.headers.forEach((v, k) => res.setHeader(k, v));
      res.end(Buffer.from(await r.arrayBuffer()));
    } catch (e) { console.error(e); res.statusCode = 500; res.end('İç hata'); }
  });
}

export default defineConfig({
  // Göreli adresler: harita alan adının kökünde de başka bir sitenin klasöründe de çalışır.
  base: './',
  plugins: [api()],
  worker: { format: 'es' },
  build: { target: 'es2022', chunkSizeWarningLimit: 900 },
  server: { watch: { ignored: ['**/public/**', '**/tools/**', '**/docs/**'] } },
});
