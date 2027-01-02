/** Servidores ajenos que han fallado tres veces seguidas: se deja de preguntarles medio minuto para no atascar la cola. */
const bad = new Map<string, { n: number; until: number }>();

/** Descarga una imagen sin tocar sus colores. Devuelve null si no existe y lanza un error si el servidor no contesta. */
export async function bitmap(src: string): Promise<ImageBitmap | null> {
  const host = src.startsWith('http') ? new URL(src).host : '', b = bad.get(host);
  if (b && b.until > Date.now()) throw new Error(`${host} no contesta`);
  let blob: Blob | null;
  try {
    // Los ficheros propios tienen más margen: con mala conexión tardan, pero llegan.
    const r = await fetch(src, { signal: AbortSignal.timeout(host ? 9000 : 60_000) });
    blob = r.ok && r.headers.get('content-type')?.startsWith('image') ? await r.blob() : null;
    bad.delete(host);
  } catch (e) {
    const n = (bad.get(host)?.n ?? 0) + 1;
    if (host) bad.set(host, { n, until: n < 3 ? 0 : Date.now() + 30_000 });
    throw e;
  }
  return blob && createImageBitmap(blob, { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
}
