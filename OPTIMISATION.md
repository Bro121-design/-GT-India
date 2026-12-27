# Making the game smooth on a phone

Aim: at least half the work per picture and half the download, without the city or the car looking worse in motion.

Measured on Jan Marg beside Sector 17, 844 x 390, Low setting. Frame rates are not in this table: the build machine has no graphics chip, so only a real phone can show them (Settings, Frame rate counter).

| | Before | Now |
|---|---|---|
| Triangles per picture | 664,000 | 400,000 |
| of which the player's car | 308,000 | 96,000 |
| Draw calls per picture | 282 | 235 |
| Download before the menu opens | 35.7 MB | 11.1 MB |

## Done
1. **Car.** Phones and the Low setting use `gt3rs_mid.glb`: 73,600 triangles instead of 284,800, made from the same model (`tools/opt/models.mjs car`).
2. **Map.** The 17 MB file of all 3,770 tiles is cut into 72 pieces of 2 x 2 km (`tools/bake/split_tiles.py`). Only pieces near the car or on the race route are fetched, with new attempts when the signal drops.
3. **Models.** Smaller normals for landmarks and street furniture, and every model is gzip-packed when shipped.
4. **Even pace.** 120 and 144 Hz screens draw every second picture, so the phone stays cooler. The pause screen draws about 10 a second and the menu rests at 30.
5. **Quality control that reacts.** Checks every 30 pictures instead of 45, takes bigger steps when far off, has six resolution steps, never raises the quality level in the middle of a drive, and settles on an even 30 when a phone cannot hold more.
6. **Sky.** The clouds for the next hour are painted in 40 to 54 thin strips, one per picture, and cross-faded.

## Next, once there are numbers from a real phone
1. If the graphics chip is the limit: fewer texture reads in the ground shader, then a shorter view distance for far buildings.
2. Fewer draw calls for the car (73): join parts that share a material.
3. Cheaper Sector 17 blocks at a distance.

## Measuring again
`DIST=1 node tests/e2e/probe.cjs 8412 low 844x390 tests/e2e/perf.js`
