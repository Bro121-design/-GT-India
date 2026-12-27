// the city as the game sees it, read from disk
import fs from 'fs'; import { City, gunzip } from '../site/js/data.js';
const D = new URL('../site/data/', import.meta.url);
export const openCity = async () => new City(await gunzip(fs.readFileSync(new URL('city.bin', D))), async (x, z) => new Uint8Array(fs.readFileSync(new URL(`t/${x}_${z}.bin`, D))));
