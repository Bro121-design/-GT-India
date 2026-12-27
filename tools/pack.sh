#!/bin/bash
# site/ -> dist/ : same files, only the three.js add-ons that are really imported
cd "$(dirname "$0")/.." && rm -rf dist && mkdir dist && cp -r site/. dist/ && rm -rf dist/lib/addons && mkdir -p dist/lib/addons/loaders dist/lib/addons/utils
cp site/lib/addons/loaders/{GLTFLoader,HDRLoader}.js dist/lib/addons/loaders/; cp site/lib/addons/utils/BufferGeometryUtils.js dist/lib/addons/utils/
grep -hoE "from '[^']+'" dist/lib/addons/*/*.js | sort -u; find dist -name '.*' -type f -delete; find dist -type f | wc -l; du -sh dist | cut -f1; find dist -size +5M -exec ls -la {} \; | awk '{print $5,$9}'
