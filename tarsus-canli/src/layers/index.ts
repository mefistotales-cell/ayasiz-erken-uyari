import type { LayerItems, Mahalle, Yer } from '../../shared/contract';
import type { LayerView, World } from '../world/types';
import { AyazView } from './ayaz';
import { YanginView } from './yangin';
import { DepremView } from './deprem';
import { UcakView } from './ucak';
import { OlcumView } from './olcum';
import { HavaView } from './hava';
import { Yerler } from './yerler';
import { Mahalleler } from './mahalleler';

type Data = Omit<LayerItems, 'hal'>;
export type Layers = { [K in keyof Data]: LayerView<Data[K]> } & { yerler: Yerler; mahalleler: Mahalleler };
export type { Mahalle, Yer };

export function createLayers(world: World): Layers {
  const yerler = new Yerler(world);
  return {
    ayaz: new AyazView(world), yangin: new YanginView(world), deprem: new DepremView(world), ucak: new UcakView(world),
    olcum: new OlcumView(world), hava: new HavaView(world, yerler), yerler, mahalleler: new Mahalleler(world),
  };
}
