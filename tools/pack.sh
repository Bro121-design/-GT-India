#!/bin/bash
# site/ -> dist/ : same files, only the three.js add-ons that are really imported
cd "$(dirname "$0")/.." && rm -rf dist && mkdir dist && cp -r site/. dist/ && rm -rf dist/lib/addons && mkdir -p dist/lib/addons/loaders dist/lib/addons/utils
cp site/lib/addons/loaders/{GLTFLoader,HDRLoader}.js dist/lib/addons/loaders/; cp site/lib/addons/utils/BufferGeometryUtils.js dist/lib/addons/utils/
for f in dist/assets/*.glb; do gzip -9nc "$f" > "$f.tmp" && mv "$f.tmp" "$f"; done      # car.js unpacks them
grep -hoE "from '[^']+'" dist/lib/addons/*/*.js | sort -u; find dist -name '.*' -type f -delete; find dist -type f | wc -l; du -sh dist | cut -f1; find dist -size +5M -exec ls -la {} \; | awk '{print $5,$9}'
