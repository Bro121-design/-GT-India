# spectrogram of a rendered 16-bit WAV: spectro.py in.wav out.png (0 to 6 kHz upwards, a line per second)
import sys, wave, numpy as np
from PIL import Image
w = wave.open(sys.argv[1]); fs = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, w.getnchannels()).mean(1) / 32768
N, H = 4096, 512; k = np.lib.stride_tricks.sliding_window_view(x, N)[::H] * np.hanning(N); S = 20 * np.log10(np.abs(np.fft.rfft(k, axis=1)) / N * 4 + 1e-6)[:, :int(6000 / fs * N)]
v = np.clip((S + 85) / 65, 0, 1).T[::-1]; im = np.stack([np.clip(v * 1.8, 0, 1), np.clip(v * 1.8 - .7, 0, 1), np.clip(.35 * (v > .05) + v * .4 - (v > .5) * .3, 0, 1)], -1)
for s in range(int(len(x) / fs)): im[:, min(int(s * fs / H), im.shape[1] - 1)] = .4
Image.fromarray((im * 255).astype('uint8')).resize((1200, 560)).save(sys.argv[2])
