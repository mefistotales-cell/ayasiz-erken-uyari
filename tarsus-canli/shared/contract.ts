/** Sunucu, sahne, katmanlar ve arayüz arasındaki tek sözleşme. */

/** Dünya kutusu. Her ızgara (bulut, yağmur, şimşek, örtü, ışıklar) EPSG:3857'de TAM olarak bunu kaplar. tools/bake/bake.py DUNYA ile aynı olmalı. */
export const WORLD_BBOX = { west: 33.7, south: 35.95, east: 36.15, north: 37.85 } as const;

export type LayerId = 'ayaz' | 'yangin' | 'deprem' | 'ucak' | 'hava' | 'olcum' | 'hal';
export type RasterId = 'bulut' | 'yagmur' | 'simsek';

/** GET /api/capa?id=<LayerId> */
export interface Layer<T> {
  id: LayerId;
  /** Kaynağın verdiği veri saati (ISO). Kaynak vermiyorsa null. */
  updatedAt: string | null;
  fetchedAt: string;
  status: 'ok' | 'stale' | 'error';
  source: { name: string; url: string; license: string };
  /** Kullanıcının bilmesi gereken sınırlama. */
  note?: string;
  /** Verinin bir kısmı eksik: boşluk "yok" demek değildir. */
  partial?: { text?: string };
  items: T[];
}

/** Ayaz bülteninin don seviyeleri (yayın: cukurovadefteri.com/ayaz). */
export type Level = 'dusuk' | 'orta' | 'yuksek';
export interface Gece { gece: string; enDusukC: number; saat: string | null; donOlasilik: number | null; ayazOlasilik: number | null; p10: number | null; p90: number | null; level: Level; guven: string | null }
/** Ayaz don tahmini noktası. Değerler TAHMİNDİR, ölçüm değildir. */
export interface Ayaz {
  id: string; name: string; lon: number; lat: number;
  /** Noktanın içinde olduğu mahalle; haritada onun alanı boyanır. */
  mah: string;
  /** İçinde bulunulan (ya da gündüzse gelecek) gece. */
  level: Level; geceler: Gece[];
  /** İleriki gecelerde orta ya da yüksek seviye varsa ilki. */
  sonraki: Gece | null;
  /** Tarayıcı doldurur: [lon,lat] halkaları. */
  polygons: [number, number][][];
}
export interface Yangin { id: string; lon: number; lat: number; frpMW: number; confidence: string; at: string }
export interface Deprem { id: string; lon: number; lat: number; mag: number; depthKm: number | null; place: string; at: string }
export interface Ucak { id: string; callsign: string; lon: number; lat: number; altM: number; headingDeg: number; speedMs: number; onGround: boolean; type?: string; at: string }
/** İstasyon ölçümü: Tarsus Ticaret Borsası tarla istasyonları ve havalimanı METAR. */
export interface Olcum { id: string; name: string; tur: 'tarla' | 'havalimani'; lon: number; lat: number; rakimM: number | null; tempC: number; nemPct: number | null; ruzgarKmh: number | null; yagisBugunMm: number | null; yagis7gMm: number | null; toprakKpa: number | null; at: string }
/** MET Norway tahmininin şu anki saati. Ölçüm değildir. */
export interface Hava { id: string; name: string; lon: number; lat: number; tempC: number; windKmh: number; windDeg: number; precipMm: number; cloudPct: number; code: number; at: string }
/** Mersin Büyükşehir Belediyesi hal fiyatı, Tarsus şubesi, TL/kg. */
export interface Hal { id: string; urun: string; cins: string; tur: string; enAz: number; enCok: number; ort: number; at: string }

export interface LayerItems { ayaz: Ayaz; yangin: Yangin; deprem: Deprem; ucak: Ucak; hava: Hava; olcum: Olcum; hal: Hal }

/** GET /api/yer?id=<Yer.id> : o yerin MET Norway tahmini */
export interface YerTahmin {
  id: string; fetchedAt: string; updatedAt: string | null; simdi: Hava;
  /** Önümüzdeki 24 saat */
  saatler: { at: string; tempC: number; precipMm: number; code: number }[];
  /** Geceler (18:00–09:00 TSİ) için en düşük hava sıcaklığı */
  geceler: { gece: string; enDusukC: number; at: string }[];
}

/** public/data/yerler.json : ilçe merkezi, sonra bina sayısına göre mahalle ve köyler */
export interface Yer {
  id: string; name: string; /** mahalle kodu; merkezde, merkezin düştüğü mahalle */ mah: string; lon: number; lat: number;
  tur: 'merkez' | 'sehir' | 'koy'; /** osm: OpenStreetMap çizgisi; yaklasik: hesapla bölüşülmüş alan, resmî sınır değil */ sinir: 'osm' | 'yaklasik'; osm: string;
  bina: number; binaM2: number; alanKm2: number; rakim: number; merkezKm: number; denizKm: number; ortu: Record<string, number>;
  /** En yakın Ayaz tahmin noktası */ ayaz: string; ayazKm: number; /** 3 merkez, 1 Ayaz noktası */ onem: 0 | 1 | 3;
}
/** public/geo/mahalleler.json */
export interface Mahalle { code: string; name: string; sinir: 'osm' | 'yaklasik'; rings: [number, number][][] }
/** public/data/kaynaklar.json */
export interface FuenteEstatica { what: string; name: string; url: string; license: string; period: string }

/** public/geo/ortu.webp kırmızı kanalı. 0 = deniz. Sınıflar: ESA WorldCover 2021 + yükseklik (tools/bake/bake.py ortu). */
export const BIOMES = [
  null,
  { id: 1, name: 'Orman, etek kuşağı', color: '#4c7343' },
  { id: 2, name: 'Yüksek dağ, kayalık', color: '#8d9a9b' },
  { id: 3, name: 'Maki ve çalılık', color: '#7c8a4e' },
  { id: 4, name: 'Orman, yüksek kuşak', color: '#2f5f4e' },
  { id: 5, name: 'Tarla', color: '#c9ab63' },
  { id: 6, name: 'Bahçe ve ağaçlık, ova', color: '#76a350' },
  { id: 7, name: 'Otlak', color: '#a9a45f' },
  { id: 8, name: 'Sulak alan', color: '#4f8a8b' },
  { id: 9, name: 'Çıplak arazi', color: '#b98f62' },
  null, null, null,
  { id: 13, name: 'Yerleşim', color: '#a59d94' },
] as const;

/** Haritada seçilebilen şeyler. */
export type Feature =
  | { [K in Exclude<LayerId, 'hal'>]: { kind: K; data: LayerItems[K] } }[Exclude<LayerId, 'hal'>]
  | { kind: 'yer'; data: Yer }
  | { kind: 'nokta'; data: { lon: number; lat: number; elevationM: number; biome: number; mahalle: Mahalle | null; nearest: Yer | null } };
