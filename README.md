# Chandigarh GT

An online racing game that runs in the browser: a GT3 RS-style car on a 1:1 map of Chandigarh.

![Race on Jan Marg](shots/readme/race.jpg)

| | |
|---|---|
| ![Wet road](shots/readme/wet.jpg) | ![High Court](shots/readme/high-court.jpg) |
| ![Front](shots/readme/car-front.jpg) | ![Rear](shots/readme/car-rear.jpg) |

## Play

**[bro121-design.github.io/-GT-India](https://bro121-design.github.io/-GT-India/)**

To run it on your own computer:

It is a static site with no build step. Serve the `site` folder and open it in a browser with WebGL 2:

```bash
cd site && python3 -m http.server 8000   # then open http://localhost:8000
```

- **Modes:** a daily challenge (one route a day, one run, online leaderboard) and free roam with traffic
- **Keyboard:** arrows or WASD, Space for the handbrake, C camera, M map, R back to the road, T traction control, Esc pause
- **Phone:** slide, wheel or motion (tilt) steering, chosen in the Driving tab. Motion needs https.
- **Gamepad:** supported

## What is in it

- **City:** about 49,000 road sections, 162,000 building footprints, 465,000 trees and real terrain heights, streamed in 250 m tiles
- **Landmarks:** Capitol Complex, Sector 17, Sukhna Lake, Rock Garden, Gandhi Bhawan, Elante and others
- **Physics:** six degrees of freedom, combined-slip tyres, dual-clutch gearbox, downforce, ABS, TC, ESC
- **Graphics:** three.js, PBR materials, procedural noise with normal and roughness detail, cascaded soft shadows, ambient occlusion, planar reflections, volumetric fog, motion blur

## Good to know

- Building facades are generated from the footprint, height and use of each building. They are not copies of the real facades.
- Flyovers and underpasses are at ground level.
- The car is modelled from published dimensions. Fan-made; not affiliated with Porsche.

## Layout

| Path | Contents |
|---|---|
| `site/` | the game |
| `tools/bake/` | map data pipeline |
| `tools/car/`, `tools/props/` | Blender scripts for the car, street furniture and landmarks |
| `tools/gfx/` | turns the Poly Haven scans into the game's material layers |
| `tools/leaderboard.sql` | the leaderboard's database (Supabase) |
| `tests/` | physics, gameplay and browser tests |
| `CONTRACT.md` | interfaces between the modules |

The map pipeline and Blender scripts read some working paths from the machine they were made on, so adjust those before running them.

## Credits

- Map data © OpenStreetMap contributors (ODbL), Overture Maps Foundation, Google Open Buildings (CC BY 4.0), Microsoft (ODbL)
- Elevation: Terrain Tiles (SRTM). Some building heights come from a TerraPrinter model
- Road, paving, grass, soil, bark, plaster, concrete and brick scans from [Poly Haven](https://polyhaven.com) (CC0): asphalt_04, patterned_brick_floor, leafy_grass, forest_ground_04, japanese_camphor_bark, painted_plaster_wall, concrete_layers_02, red_brick
- three.js (MIT). Fonts: Anek and Stardos Stencil (OFL)
