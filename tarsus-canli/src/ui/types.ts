import type { Feature, FuenteEstatica, Layer, LayerId, LayerItems, Mahalle, RasterId, Yer, YerTahmin } from '../../shared/contract';
import type { GameEvent, Progress } from '../game/index';

export type ToggleId = Exclude<LayerId, 'hal'> | RasterId | 'yerler' | 'ortu' | 'mahalleler';
export type LayerState = { [K in LayerId]?: Layer<LayerItems[K]> };
export interface AppState {
  layers: LayerState;
  rasterTimes: Partial<Record<RasterId, string | null>>;
  visible: Record<ToggleId, boolean>;
  /** 'ahora' = gerçek güneş; sayı = elle seçilen saat 0-24, TSİ (yalnız ışığı değiştirir, veriyi değil) */
  light: 'ahora' | number;
  selected: Feature | null;
  yerler: Yer[]; mahalleler: Mahalle[]; fuentes: FuenteEstatica[];
  ready: boolean; progress: number; // ilk yükleme 0..1
  /** Oyuncunun defteri. */
  game: Progress;
  /** false = bu tarayıcı defteri kaydetmeye izin vermiyor. */
  saved: boolean;
  /** Yerlerin kendi hava tahmini. Yok = istenmedi ya da yükleniyor; null = alınamadı. */
  tahmin: Record<string, YerTahmin | null>;
  /** Yeni arazi çiziliyor. */
  busy: boolean;
}
export type View = 'ilce' | 'merkez' | 'ova' | 'kiyi' | 'berdan' | 'pamukluk' | 'gulek' | 'bolkar';
export interface Actions {
  toggle(id: ToggleId, on?: boolean): void;
  setLight(l: 'ahora' | number): void;
  select(f: Feature | null): void;
  /** Bir mahalleye ya da köye gider ve kartını açar. */
  visit(c: Yer): void;
  /** Haritadaki bir olaya gider, katmanını açar, kartını gösterir. */
  open(f: Feature, km: number): void;
  view(v: View): void;
  zoom(factor: number): void;
  north(): void;
}
export interface UI {
  /** Durum her değiştiğinde, karede en çok bir kez. */
  render(s: AppState): void;
  /** Her karede: kameranın dönüşü. Ucuz olmalı. */
  frame(az: number): void;
  celebrate(events: GameEvent[]): void;
}
export type MountUI = (root: HTMLElement, actions: Actions) => UI;
