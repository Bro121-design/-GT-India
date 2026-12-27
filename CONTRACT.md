# Chandigarh GT: shared contract
Browser racing game, 1:1 replica of Chandigarh from real map data, driving a Porsche 911 GT3 RS (992).
three.js r180, WebGLRenderer (WebGL2), plain ES modules, NO bundler, no minifying our own code.
Ships as a static site (`site/`), hosted under a strict CSP: only relative files load, no CDN, no remote fetch,
no alert/confirm, pointer lock / fullscreen / audio only from a click. Player is probably on an ANDROID PHONE in
landscape as well as desktop, so touch and a mobile quality tier are first-class.

    site/index.html              integrator (lead) only. importmap: three -> ./lib/three.module.min.js, three/addons/ -> ./lib/addons/
    site/js/main.js, data.js     lead
    site/js/physics.js           physics
    site/js/gfx/*.js             gfx
    site/js/world/*.js           world
    site/js/{input,hud,audio,race,traffic}.js, site/css/style.css   gameplay
    site/assets/gt3rs*.glb       car
    site/assets/props.glb, landmarks.glb   props
    tools/<role>/                each role's build scripts. tests/<role>/ tests + harness pages. shots/<role>/ screenshots
Only edit files you own. If you need a contract change, say so in your final report (or SendMessage to main).

## Units and axes
metres, seconds, radians, kg, N. Three.js world: +x = EAST, +y = UP, +z = SOUTH (north is -z).
Origin (0,0) = lat 30.7333, lon 76.7794 (Sector 17). Playable area about 15 x 13 km. Ground elevation is real
(relative to origin), very smooth, slope about 1%. India: traffic keeps LEFT, roundabouts go CLOCKWISE seen from above.
Car local axes: forward = -z, right = +x, up = +y. Car origin = point on the ground midway between the axles.
heading/yaw: rotation about +y, 0 = facing north (-z), positive = turning left (three.js convention).

## World query object (`world`, implemented by lead in data.js; physics/race/traffic take it as a parameter; mock it in tests)
    world.ground(x, z, out)      fills out.y, out.nx, out.ny, out.nz, out.surface (0 asphalt,1 paved/sidewalk,2 grass,3 dirt,4 water)
    world.colliders(x, z, r, arr) pushes {x1,z1,x2,z2} wall segments and {x,z,r} posts near the point; returns arr
    world.nearestRoad(x, z, maxDist) -> {name, cls, dist, half, x, z, dx, dz, oneway, id} | null  (dx,dz = unit direction of road)
    world.sectorAt(x, z) -> "Sector 17" | ""
    world.routes: [{id, name, blurb, laps, closed, length, points: Float32Array [x,z,x,z..] ~4 m spacing, half: Float32Array road half width}]
    world.roads: [{id,name,cls,half,oneway,pts:Float32Array[x,z..],a,b}]   a,b = graph node ids; world.nodes: [{x,z,out:[roadIdx]}]

## physics.js
    export const GT3RS = {...spec}
    export class CarPhysics { constructor(world, spec=GT3RS); reset(x,z,yaw,speed=0); step(dt, input); state; }
    input: {throttle 0..1, brake 0..1, steer -1..1 (+ = RIGHT), handbrake 0..1, shiftUp:bool, shiftDown:bool, reverse?:bool,
            auto:bool, tc:0..1, abs:bool, esc:0..1, drs:bool, steerAssist:0..1}
    state: {x,y,z, qx,qy,qz,qw, vx,vy,vz, yawRate, speed (m/s), kmh, rpm, gear(-1 R,0 N,1..7), throttle, brake, steerAngle, drsOpen 0..1,
            wheels:[FL,FR,RL,RR]{x,y,z (hub local pos incl. suspension), spin(rad), steer(rad), camber, load(N), slipRatio, slipAngle, contact, surface, compression, temp},
            gLat,gLong, downforce, limiter:bool, tcActive, absActive, impact (N·s of last collision, decays), prevTransform for interpolation}
    step() does its own fixed sub-stepping; call it with the frame dt. Must also run in Node for tests (no three.js import).

## gfx/ (index.js)
    export class Gfx { constructor(canvas,{quality}); scene; camera; renderer; sun (DirectionalLight dir + color); mats; 
       setQuality('low'|'medium'|'high'|'ultra'); setTime(hour 0..24); setWeather({wet 0..1, fog 0..1}); update(dt, focusVec3, carVelocity); render(dt); resize(w,h,dpr);
       autoQuality() ; envMap }
    mats (all MeshStandard/Physical with onBeforeCompile where needed; world-space tiling so meshes need no UVs unless stated):
       asphalt, marking, sidewalk, kerb, ground (reads splat attr/texture, see world), grassBlade, water, 
       buildingPlaster, buildingConcrete, buildingBrick, glass, roof, treeLeaf, bark, metal, carPaint(color), carGlass, carbon, rubber, brakeDisc, headlight, taillight
    Texture sets are generated procedurally at load on the GPU (albedo, normal, ORM) through one function
       getPBR(name) -> {map, normalMap, ormMap, scale}; if `assets/tex/index.json` lists name -> files (Poly Haven, may come later), those replace it.
## world/ (index.js)
    export class WorldView { constructor(gfx, city); async init(onProgress); update(cameraPos, dt); }  streams tiles around the camera
## race/hud/audio/input
    export class Input  { constructor(el); update(dt) -> input object above + {camera:bool,pause:bool,reset:bool,lookX}; setTouchVisible(b) }   keyboard, gamepad, touch, tilt
    export class HUD    { constructor(root, city); showMenu(opts)->Promise<choice>; update(carState, raceState, dt); toast(msg) ... }
    export class EngineAudio { constructor(); start() (from a click); update(carState, input, dt); }
    export class Race   { constructor(world, route, {laps, opponents}); update(dt, playerState) -> raceState; opponents:[{state}] } 
    export class Traffic{ constructor(world, count); update(dt, playerPos); vehicles:[{x,y,z,yaw,speed,kind}] }

## Car GLB node names (gt3rs.glb, real metres, car axes above)
    body..., wheel_FL, wheel_FR, wheel_RL, wheel_RR (origins at hub centre, spin axis = local x), caliper_XX (steers, does not spin),
    steering_wheel, drs_flap (origin on its hinge, axis x), empties: cam_cockpit, cam_hood, light_head_L/R, light_tail_L/R, exhaust_L/R
    material names: paint, carbon, glass, glass_dark, rubber, rim, disc, caliper, chrome, black_plastic, headlight, taillight, interior, alcantara, underbody, decal
    gt3rs_lod.glb: same node names for body + wheels, <= 25k triangles, for rivals.

## Budgets
Whole site <= 55 MB. gt3rs.glb <= 9 MB, lod <= 1 MB, props + landmarks <= 8 MB, city data <= 20 MB. No Draco/WASM; KHR_mesh_quantization is fine.
Desktop high target 60 fps on a mid GPU, <= 2.5 M triangles and <= 400 draw calls on screen. Mobile/medium: <= 700 k triangles, <= 200 calls.

## Working rules
- This box has 4 cores, no GPU. Chromium + Playwright are preinstalled (`require('playwright')`, launch with
  args ['--use-angle=swiftshader','--enable-webgl','--ignore-gpu-blocklist','--enable-unsafe-swiftshader']): fine for screenshots, NOT for fps. Say so; never claim an fps you did not measure.
  Use small viewports (960x540, deviceScaleFactor 1), few frames. Serve with `python3 -m http.server` on your own port, and stop only servers you started (by PID).
- Keep every check under about a minute; run independent ones in parallel; others share this machine.
- LOOK at your screenshots (Read the png) and fix what looks wrong before you report. Zero console errors.
- Network: only npm, PyPI, huggingface.co and S3 are open. Polyhaven, CDNs, sketchfab are blocked: don't probe other hosts.
- Blender 5.3.1 is available as a Python module: $SCRATCH/bl/venv/bin/python script.py (import bpy). Cycles CPU works for beauty checks (low samples).
- No Porsche crest or word-mark artwork; plain "GT3 RS" side text is fine.
- Don't commit, publish, or touch anything outside /home/user/chandigarh-gt and the scratchpad.
- Final report: under 250 words: files, exact exports, triangle/file sizes, what you verified and how, what is NOT done.

## City data (final; lead's site/js/data.js, read it: it is short and commented)
`loadCity(base, onProgress) -> City` implements the `world` object above, plus: `city.tile(tx,tz)` async decoded tile (250 m tiles; `decodeTile(raw)` + `gunzip` are pure
exports usable in a Worker, `city.tileBytes(tx,tz)` gives the compressed bytes), `city.preload(x,z,r)` keep tiles near the car decoded (lead calls it each frame),
`city.height(x,z,out)` smooth terrain, `city.far` coarse hills to the horizon, `city.water`, `city.rail`, `city.addEdit({x,z,r|yaw,hx,hz,walls})` hides mapped buildings/trees under a landmark and adds colliders,
`city.toLatLon/fromLatLon`, `city.sectorAt`, `city.attribution` (must be shown in the menu/about).
Vertical layers (relative to city.height): asphalt 0, kerb top +0.13 (needs side faces: extrude boundary edges down 0.2), walk +0.13, natural ground -0.04, marks +0.006.
