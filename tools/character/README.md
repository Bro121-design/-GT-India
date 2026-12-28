# Cartoon character and omelette film

A 3D cartoon boy, his kitchen and a 20 second vertical film, all built from code. There are no downloaded models, textures or sounds.

You need Python 3.13 with `bpy` (Blender 5.3), `numpy`, `scipy`, `scikit-image`, `pillow` and `opencv-python-headless`, plus `ffmpeg` and a bold TrueType font (the film uses Baloo 2).

```sh
export CH_OUT=/some/work/folder          # everything made goes here
mkdir -p $CH_OUT/film
python build.py                          # the character            -> character.blend
python omelette.py plan   $CH_OUT/film   # which part of each shot moves
python omelette.py plates $CH_OUT/film 0/1 1.0 16     # one clean background per shot
python omelette.py render $CH_OUT/film 0/2 .6 7 &     # the moving parts, in two processes
python omelette.py render $CH_OUT/film 1/2 .6 7
python sound.py $CH_OUT/sound.wav
python post.py $CH_OUT/film $CH_OUT/sound.wav font.ttf omelette.mp4
```

Rendering picks up where it stopped: frames that exist are skipped.

| File | What it makes |
| --- | --- |
| `sdf.py` | the sculpting kit |
| `head.py` `eyes.py` `hair.py` `body.py` `tex.py` | the character |
| `rig.py` `moves.py` | bones, expressions, poses, moves |
| `room.py` | the kitchen (door 6 ft, boy 4.2 ft) |
| `omelette.py` | props, acting and cameras for the film |
| `sound.py` `post.py` | soundtrack, titles, steam, confetti, mp4 |
| `studio.py` `poster.py` | the all-round view |
| `look.py` `strip.py` | quick previews while working |
