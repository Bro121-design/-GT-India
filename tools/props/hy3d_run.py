"""CPU driver for the Hunyuan3D-2mini turbo shape model (safetensors only, no hub code path, no pickles).
OUTCOME: NOT USED IN THE GAME. No mesh was ever produced. Run 1 completed: 5 diffusion steps (157 s) and the full 193^3 volume (377 s), but
marching cubes then stopped with "Surface level must be within volume data range", i.e. no surface was found at level 0. The cause was not
established (the volume was not saved). Run 2 ended in a machine restart; run 3, from run 2's latents, was stopped by hand after about 7
minutes at 5/14 of its last pass because the 4-core machine was shared. The Rock Garden figures are hand built (hy3d_input.py).
LICENCE (read 27 Dec 2026): Tencent Hunyuan 3D 2.0 Community License. Not licensed in the EU, UK or South Korea, and outputs may not be
used or displayed there (5c); over 1 million monthly users needs Tencent's permission (4); outputs may not train other AI models (5b);
redistribution of the model needs the licence text and notice (3). Tencent claims no rights in outputs (6d).
usage: hy3d_run.py <src dir with hy3dgen/> <weights.safetensors> <config.yaml> <input rgba png> <out.npz> [steps] [octree]"""
import sys,types,time,gc,numpy as np,torch,yaml,safetensors
from PIL import Image
src,wts,cfgp,img,out=sys.argv[1:6]; steps=int(sys.argv[6]) if len(sys.argv)>6 else 5; octree=int(sys.argv[7]) if len(sys.argv)>7 else 192
# stub the package __init__ files so only the reviewed model files are imported
for n,p in [('hy3dgen',''),('hy3dgen.shapegen','/shapegen'),('hy3dgen.shapegen.models','/shapegen/models')]:
    m=types.ModuleType(n); m.__path__=[src+'/hy3dgen'+p]; sys.modules[n]=m
from hy3dgen.shapegen.models.denoisers.hunyuan3ddit import Hunyuan3DDiT
from hy3dgen.shapegen.models.autoencoders.model import ShapeVAE
from hy3dgen.shapegen.models.autoencoders.volume_decoders import HierarchicalVolumeDecoding
from transformers import Dinov2Model,Dinov2Config
from skimage import measure
torch.set_num_threads(4); torch.manual_seed(7); T0=time.time(); BF=torch.bfloat16
cfg=yaml.safe_load(open(cfgp)); f=safetensors.safe_open(wts,'pt')
REN=[('attention.attention.query','attention.q_proj'),('attention.attention.key','attention.k_proj'),('attention.attention.value','attention.v_proj'),('attention.output.dense','attention.o_proj')]  # newer transformers names
def ren(k,mod):
    if 'Dinov2' in type(mod).__name__ :
        for a,b in REN: k=k.replace(a,b)
    return k
def load(mod,prefix,dtype):
    sd={ren(k[len(prefix):],mod):f.get_tensor(k).to(dtype) for k in f.keys() if k.startswith(prefix)}
    for k in [k for k in sd if '.mlp.weights_' in k]:      # old fused SwiGLU: silu(first half) * second half
        t=sd.pop(k); b=k.split('.mlp.weights_')[0]+'.mlp.'; w=k.rsplit('.',1)[1]
        if 'weights_in' in k: sd[b+'gate_proj.'+w],sd[b+'up_proj.'+w]=[c.contiguous() for c in t.chunk(2,0)]
        else: sd[b+'down_proj.'+w]=t
    r=mod.load_state_dict(sd,strict=False,assign=True); assert not r.missing_keys or 'mask_token' in str(r.missing_keys),r.missing_keys[:6]; print(prefix,'missing',len(r.missing_keys),r.missing_keys[:4],'unexpected',len(r.unexpected_keys),r.unexpected_keys[:4],flush=True); return mod.eval()
log=lambda *a:print(f'[{time.time()-T0:6.1f}s]',*a,flush=True)
with torch.inference_mode():
    if '--decode' in sys.argv: lat=torch.from_numpy(np.load(out+'.latents.npy'))      # resume from saved latents
    else:
        im=Image.open(img).convert('RGBA'); a=np.asarray(im); ys,xs=np.nonzero(a[...,3]); im=im.crop((xs.min(),ys.min(),xs.max()+1,ys.max()+1))
        size=1022; k=size*.85/max(im.size); im=im.resize((round(im.width*k),round(im.height*k)),Image.LANCZOS)
        bg=Image.new('RGB',(size,size),'white'); bg.paste(im,((size-im.width)//2,(size-im.height)//2),im)
        x=torch.from_numpy(np.asarray(bg).copy()).float().permute(2,0,1)[None]/255
        x=(x-torch.tensor([.485,.456,.406]).view(1,3,1,1))/torch.tensor([.229,.224,.225]).view(1,3,1,1)
        c=cfg['conditioner']['params']['main_image_encoder']['kwargs']['config']; c={k:v for k,v in c.items() if k!='torch_dtype'}
        dino=load(Dinov2Model(Dinov2Config(**c)),'conditioner.main_image_encoder.model.',BF)
        cond=dino(x.to(BF)).last_hidden_state; log('dino',tuple(cond.shape),bool(torch.isfinite(cond).all())); del dino; gc.collect()
        dit=load(Hunyuan3DDiT(**cfg['model']['params']),'model.',BF)
        lat=torch.randn(1,cfg['vae']['params']['num_latents'],cfg['vae']['params']['embed_dim'])
        n=cfg['scheduler']['params']['num_train_timesteps']; pcm=cfg['scheduler']['params']['pcm_timesteps']
        # same schedule as ConsistencyFlowMatchEulerDiscreteScheduler: sigma from 0 (noise) to 1
        et=np.concatenate([[0],(np.arange(1,pcm)*(n//pcm)).astype(int)-1]); sg=np.linspace(0,1,n)[et]
        sg=np.append(sg[np.floor(np.linspace(0,pcm,steps,endpoint=False)).astype(int)],1.0)
        for i in range(steps):
            v=dit(lat.to(BF),torch.tensor([sg[i]],dtype=BF),{'main':cond},guidance=torch.tensor([5.0],dtype=BF)).float()
            lat=lat+(sg[i+1]-sg[i])*v; log('step',i,sg[i],'std',float(lat.std()))
        np.save(out+'.latents.npy',lat.numpy()); del dit; gc.collect()
    vae=load(ShapeVAE(**cfg['vae']['params']),'vae.',torch.float32)
    z=vae(lat/vae.scale_factor); log('vae transformer')
    g=HierarchicalVolumeDecoding()(z,vae.geo_decoder,octree_resolution=octree,num_chunks=20000,mc_level=0.0); log('volume',tuple(g.shape))
    g=g[0].float().numpy(); np.save(out+'.grid.npy',g.astype(np.float16)); g[~np.isfinite(g)]=-1e4
    v,fc,_,_=measure.marching_cubes(g,0.0,method='lewiner'); v=v/(np.array(g.shape)-1)*2.02-1.01
    np.savez_compressed(out,v=v.astype(np.float32),f=fc.astype(np.int32)); log('mesh',v.shape,fc.shape,v.min(0),v.max(0))
