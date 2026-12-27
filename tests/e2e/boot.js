module.exports = [{ name: 'b-boot', js: `step(6); return {err:G.errors, workers:G.world.workers?.length, wk:G.world.workers?.map(w=>w.ok), audio:G.audio.ready, calls:G.gfx.stats.calls}` }];
