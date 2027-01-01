import { WORLD_BBOX } from '../../shared/contract';

const D = Math.PI / 180;
export const LON0 = 34.9, LAT0 = 37;
/** Sahne birimi: 10 birim = 1 km. Böylece España viva'nın ülke ölçeğine göre ayarlı eşikleri ilçe ölçeğinde aynı görünür. */
export const U = 10;
/** Exageración vertical del relieve. */
export const EXAG = 1.4;
/** Dünya yarıçapı, 37°K'de U birim = 1 km olacak şekilde. */
const RK = 6378.137 * U * Math.cos(LAT0 * D);
const mercY = (lat: number) => Math.log(Math.tan(Math.PI / 4 + (lat * D) / 2));
const Y0 = mercY(LAT0);

export const lonToX = (lon: number) => RK * (lon - LON0) * D;
export const latToZ = (lat: number) => -RK * (mercY(lat) - Y0);
export const xToLon = (x: number) => LON0 + x / RK / D;
export const zToLat = (z: number) => (2 * Math.atan(Math.exp(Y0 - z / RK)) - Math.PI / 2) / D;
export const altToY = (m: number) => (m / 1000) * EXAG * U;

/** Lado de una tesela XYZ de nivel z, en unidades de escena, y esquina noroeste. */
const WORLD = 2 * Math.PI * RK;
export const tileSize = (z: number) => WORLD / 2 ** z;
export const tileX = (z: number, x: number) => x * tileSize(z) - WORLD / 2 - RK * LON0 * D;
export const tileZ = (z: number, y: number) => y * tileSize(z) - WORLD / 2 + RK * Y0;

/** Recuadro del mundo en escena: x0,z0 = noroeste. */
export const BOX = {
  x0: lonToX(WORLD_BBOX.west), x1: lonToX(WORLD_BBOX.east),
  z0: latToZ(WORLD_BBOX.north), z1: latToZ(WORLD_BBOX.south),
};

/** Punto subsolar (grados) y dirección del sol en escena vista desde lon/lat. */
export function sun(date: Date, lon: number, lat: number) {
  const n = date.getTime() / 86400000 - 10957.5; // días desde J2000
  const g = (357.529 + 0.98560028 * n) * D, q = 280.459 + 0.98564736 * n;
  const L = (q + 1.915 * Math.sin(g) + 0.02 * Math.sin(2 * g)) * D, e = 23.439 * D;
  const dec = Math.asin(Math.sin(e) * Math.sin(L));
  const ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
  const gmst = (18.697374558 + 24.06570982441908 * n) * 15 * D;
  const subLon = ra - gmst, H = lon * D - subLon, la = lat * D;
  const up = Math.sin(la) * Math.sin(dec) + Math.cos(la) * Math.cos(dec) * Math.cos(H);
  const east = -Math.cos(dec) * Math.sin(H);
  const north = Math.cos(la) * Math.sin(dec) - Math.sin(la) * Math.cos(dec) * Math.cos(H);
  return { dir: [east, up, -north] as const, dec, subLon, elevDeg: Math.asin(up) / D };
}
