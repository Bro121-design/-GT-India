#!/bin/bash
# packs the game and puts it on the gh-pages branch, which GitHub Pages serves
set -e; cd "$(dirname "$0")/.."; bash tools/pack.sh >/dev/null; for f in $(git ls-files --others --exclude-standard site | sed 's|^site/||'); do rm -f "dist/$f"; done      # only what is committed goes online
touch dist/.nojekyll; T=$(mktemp -d); git worktree add -q --detach "$T" HEAD; trap 'git worktree remove --force "$T"' EXIT
cd "$T"; git checkout -q --orphan pages-build; git rm -rfq .; cp -r "$OLDPWD/dist/." .; git add -A; git commit -qm "Website of $(git -C "$OLDPWD" rev-parse --short HEAD)"; git push -f origin HEAD:gh-pages; cd "$OLDPWD"; git worktree remove --force "$T"; trap - EXIT; git branch -D pages-build -q
