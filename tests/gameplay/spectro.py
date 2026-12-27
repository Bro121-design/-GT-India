# spectrogram of a rendered WAV: spectro.py in.wav out.png
import sys,numpy as np,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from scipy.io import wavfile; from scipy.signal import spectrogram
fs,x=wavfile.read(sys.argv[1]); x=x.astype(float)/32768; x=x if x.ndim==1 else x.mean(1)
f,t,S=spectrogram(x,fs,nperseg=4096,noverlap=3072); fig,a=plt.subplots(2,1,figsize=(12,8),gridspec_kw=dict(height_ratios=[3,1]))
a[0].pcolormesh(t,f,10*np.log10(S+1e-12),vmin=-95,vmax=-35,shading='auto'); a[0].set_ylim(0,6000); a[1].plot(np.arange(len(x))[::16]/fs,x[::16],lw=.4); a[1].set_xlim(t[0],t[-1]); plt.tight_layout(); plt.savefig(sys.argv[2],dpi=70)
