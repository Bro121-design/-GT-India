"""tiles.bin (17 MB, all 3770 tiles) -> site/data/t/<rx>_<rz>.bin: one file per 2 x 2 km, so that a player downloads only the part of the city around the car.
Tiles inside a file stand in the order of city.bin's index, so sizes from tileOff are all the game needs to find them.
usage: python3 split_tiles.py <tiles.bin> <city.bin> <outdir>"""
import gzip, json, os, struct, sys
R = 8
tiles, city, out = open(sys.argv[1], 'rb').read(), gzip.decompress(open(sys.argv[2], 'rb').read()), sys.argv[3]
n = struct.unpack('<I', city[4:8])[0]; m = json.loads(city[8:8 + n]); o, c, _ = m['idx']['tileOff']; off = struct.unpack(f'<{c}I', city[8 + n + o:8 + n + o + 4 * c])
nx, nz = m['tx'][1] - m['tx'][0], m['tz'][1] - m['tz'][0]; os.makedirs(out, exist_ok=True); tot = 0; k = 0
for rz in range((nz + R - 1) // R):
    for rx in range((nx + R - 1) // R):
        b = b''.join(tiles[off[z * nx + x]:off[z * nx + x + 1]] for z in range(rz * R, min(nz, rz * R + R)) for x in range(rx * R, min(nx, rx * R + R)))
        open(f'{out}/{rx}_{rz}.bin', 'wb').write(b); tot += len(b); k += 1
assert tot == len(tiles) == off[-1]; print(k, 'files', tot, 'bytes')
