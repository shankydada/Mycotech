# The film

The 65 second film is path-traced in Blender's Cycles engine from Python. Nothing is drawn by a video generator.

- `kit.py` materials, mushrooms, bags. `film.py` the eleven scenes. `net.py` loads the real trained weights and one recorded day, so the network scene shows real activity.
- `voice.py` narration (Kokoro, an open text-to-speech model). `sound.py` music and effects, all synthesised here.
- `comp.py` smooth motion, glow, mist, on-screen graphics and subtitles. `stills.py` the pictures used in the slides.

```sh
pip install bpy pillow scipy soundfile kokoro-onnx
export FILM_WORK=$PWD/work        # put kokoro-v1.0.onnx and voices-v1.0.bin in work/tts
python tex.py && python voice.py && python sound.py
python film.py ABCDEFGHIJK render # about an hour on four CPU cores
python comp.py A B C D E F G H I J K
```

Then join the eleven clips with ffmpeg and add `sound.wav`. The rooms, crops and people are a 3D animation. The numbers shown come from the simulator, not from a farm.
