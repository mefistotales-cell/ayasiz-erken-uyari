import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { parseAvisos } from './sources/ayaz.ts';
import { parseYangin } from './sources/yangin.ts';
import { parseDeprem } from './sources/deprem.ts';
import { parseDgt, parseSct, parseEuskadi } from './sources/trafico.ts';
import { parseAdsb } from './sources/ucak.ts';
import { parseCercanias, parseLargaDistancia, parseStations } from './sources/trenes.ts';
import { parseEnergia } from './sources/energia.ts';
import { parseOlcum } from './sources/olcum.ts';
import { parseEmbalses } from './sources/embalses.ts';
import { parseHava } from './sources/hava.ts';
import { blankFraction, greyPng, latestTimes, sumSnow } from './raster.ts';
import { inWorld, madridToIso } from './util.ts';

// Fixtures: respuestas reales recortadas (2026-12-30), salvo trenes.sintetico.json. Cada una conserva la licencia de su fuente (FUENTES.md).
const text = (n: string) => readFileSync(new URL(`./fixtures/${n}`, import.meta.url), 'utf8');
const json = (n: string) => JSON.parse(text(n));
const NOW = new Date('2026-12-30T00:45:00Z');
const located = (items: { lon: number; lat: number }[]) => assert.ok(items.length && items.every((i) => inWorld(i.lon, i.lat)));

test('hora peninsular a UTC, invierno y verano', () => {
  assert.equal(madridToIso('2026-12-30T01:00'), '2026-12-30T00:00:00.000Z');
  assert.equal(madridToIso('2026-07-01 12:00:00'), '2026-07-01T10:00:00.000Z');
});

test('ayaz: sin verdes, solo español, caducados y sustituidos fuera', () => {
  const feed = json('ayaz.json');
  const { items } = parseAvisos(feed, NOW);
  located(items);
  assert.ok(items.every((a) => a.polygons.length && a.level === 'amarillo'));
  assert.equal(items.length, feed.warnings[0].alert.info[0].area.length);
  assert.equal(parseAvisos(feed, new Date('2027-02-01Z')).items.length, 0);
  const replacement = { alert: { ...feed.warnings[1].alert, identifier: 'x', references: `aemet,${feed.warnings[0].alert.identifier},fecha` } };
  assert.equal(parseAvisos({ warnings: [feed.warnings[0], replacement] }, NOW).items.length, 0);
});

test('yangin: solo España, sin duplicados, agrupados', () => {
  const csv = text('firms.csv'), CSV_DAY = new Date('2026-12-28T23:00:00Z'), DAY = new Date('2026-12-29T23:00:00Z');
  const { items, updatedAt } = parseYangin([csv, csv], CSV_DAY);
  located(items);
  assert.ok(items.length <= 6 && updatedAt);
  assert.deepEqual(parseYangin([csv], CSV_DAY).items, items);
  const head = csv.split('\n')[0]!;
  const px = (lon: number, time: string, frp: number) => `43.5302,${lon},300,0.4,0.4,2026-12-29,${time},N20,high,2.0NRT,270,${frp},N`;
  const [one] = parseYangin([[head, px(-5.7236, '0100', 9), px(-5.7236, '1300', 2), px(-5.73, '1300', 3)].join('\n')], DAY).items;
  assert.equal(parseYangin([[head, px(-5.7236, '0100', 9)].join('\n')], new Date('2026-12-30T01:01:00Z')).items.length, 0); // más de 24 h
  assert.equal(one!.frpMW, 5); // solo la última pasada
  assert.equal(one!.likelyIndustrial, true);
  assert.throws(() => parseYangin(['<html>error</html>'], DAY));
});

test('deprem: hora UTC y magnitud', () => {
  const items = parseDeprem(text('deprem.xml'));
  located(items);
  assert.equal(items[0]!.at, '2026-12-29T03:00:28Z');
  assert.equal(items[0]!.mag, 3.5);
});

test('tráfico DGT, SCT y Euskadi', () => {
  const dgt = parseDgt(text('dgt.xml'), NOW);
  located(dgt.items);
  assert.equal(dgt.items.length, 2);
  assert.ok(dgt.items[0]!.path && dgt.items[0]!.kind === 'corte' && dgt.items[0]!.text.includes('Carretera cortada'));
  assert.ok(dgt.updatedAt);
  const sct = parseSct(text('sct.xml'));
  located(sct);
  assert.ok(sct.some((i) => i.kind === 'corte'));
  const eus = parseEuskadi(json('euskadi.json'));
  located(eus);
  assert.ok(eus.every((i) => i.road && !i.text.includes('undefined')));
});

test('ucak: sin torres ni duplicados', () => {
  const adsb = parseAdsb([json('adsb.json'), json('adsb.json')]);
  located(adsb);
  assert.equal(adsb.length, 2); // sin la torre y sin duplicar
  assert.ok(adsb.every((a) => a.altM < 15_000 && a.speedMs < 400));
});

test('trenes: posiciones antiguas fuera y retrasos', () => {
  const f = json('trenes.sintetico.json');
  const now = new Date(1798628400_000);
  const names = parseStations(json('estaciones.json'));
  const c = parseCercanias(f.vp, f.tu, names, now);
  assert.equal(c.length, 1);
  assert.deepEqual([c[0]!.label, c[0]!.delayMin], ['C1 · 23537', 4]);
  assert.ok(c[0]!.next);
  const [ld] = parseLargaDistancia(f.ld, names, new Date('2026-12-30T11:01:00Z'));
  assert.equal(ld!.delayMin, 7);
  assert.ok(ld!.from && ld!.to);
  assert.deepEqual(parseCercanias({ header: f.vp.header }, null, names, now), []);
});

test('energía', () => {
  const { item } = parseEnergia(json('ree-demanda.json'), json('ree-generacion.json'), json('ree-mercado.json'), json('pvpc.json'), NOW);
  assert.ok(item.demandMW > 15_000 && item.demandMW < 50_000);
  assert.equal(item.mixDate, '2026-12-29');
  assert.ok(item.renewablePct! > 0 && item.renewablePct! < 100);
  assert.equal(item.pvpcEurKWh, 0.20242);
  assert.ok(item.priceEurMWh !== null);
});

test('olcum: una fila por estación, con índice', () => {
  const items = parseOlcum(text('olcum.csv'), NOW);
  located(items);
  assert.equal(new Set(items.map((i) => i.id)).size, items.length);
  assert.ok(items.every((i) => i.index >= 1 && i.index <= 6));
});

test('embalses y hava', () => {
  const e = parseEmbalses(json('embalses.json'));
  located(e);
  assert.ok(e[0]!.pct >= 0 && e[0]!.pct <= 100);
  const t = parseHava(json('hava.json'));
  assert.deepEqual(t.map((x) => x.name), ['Vitoria-Gasteiz', 'Albacete']);
});

test('ráster: tiempos y fracción vacía de un PNG de paleta', () => {
  assert.deepEqual(latestTimes(text('capabilities.xml'), 2).map((t) => Date.parse(t) % 600_000), [0, 0]);
  const f = blankFraction(readFileSync(new URL('./fixtures/yagmur.png', import.meta.url)));
  assert.ok(f > 0.5 && f <= 1);
});

test('kar: el PNG que se escribe se vuelve a leer, y se suman los días', () => {
  assert.equal(blankFraction(greyPng(Uint8Array.from([0, 0, 0, 7, 9, 0, 0, 0]), 4, 2)), 0.75);
  const png = readFileSync(new URL('./fixtures/kar.png', import.meta.url)), w = png.readUInt32BE(16), h = png.readUInt32BE(20);
  const one = sumSnow([png], w, h), three = sumSnow([png, png, png], w, h), lit = one.findIndex((v) => v > 0);
  assert.ok(lit >= 0 && three[lit]! >= Math.min(255, one[lit]! * 3 - 3));
  assert.ok(Math.abs(one.filter((v) => !v).length / one.length - blankFraction(png)) < 0.02);
});
