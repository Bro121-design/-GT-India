// for tests/e2e/probe.cjs: triangles per object and pass in the running game
const body = (x, z, yaw) => `await go(${x},${z},${yaw}); const R=G.gfx.renderer, o=R.renderBufferDirect, by={}; step(8);
R.renderBufferDirect=function(c,s,g,m,ob,gr){ const i=R.info.render, t0=i.triangles, c0=i.calls; o.call(R,c,s,g,m,ob,gr); const p=c.isOrthographicCamera?(s===null?'S':'Q'):(c===G.gfx.camera?'M':'R'); const k=p+':'+((ob.name||ob.parent?.name||m.name||m.type||'?').replace(/tree-\\w+-/,'tree').slice(0,18)); (by[k]||=[0,0])[0]++; by[k][1]+=i.triangles-t0; }; step(6); R.renderBufferDirect=o;
const e=Object.entries(by).sort((a,b)=>b[1][1]-a[1][1]), tot={}; for(const [k,v] of e){ const p=k[0]; (tot[p]||=[0,0])[0]+=v[0]; tot[p][1]+=v[1]; } return {stats:G.gfx.stats.triangles, calls:G.gfx.stats.calls, tot, top:e.slice(0,26).map(([k,v])=>k+' '+v[0]+'x'+Math.round(v[1]/1000)+'k').join(', ')};`;
module.exports = [{ name: 't-mm', js: body(700, -1360, 2.5) }, { name: 't-res', js: body(-345, 1325, 0) }];
