"""Build quiet, band-limited movement textures using only the standard library."""
from array import array
import math
from pathlib import Path
import random
import sys
import wave

ROOT = Path(__file__).resolve().parents[1] / "sounds"
THEMES = {"classic": 520, "polar": 920, "neon": 680, "obsidian": 280,
          "sakura": 740, "forest": 440, "sunset": 480, "moon": 840}


def generate():
    rate = 44100
    for theme_index, (theme, frequency) in enumerate(THEMES.items()):
        folder = ROOT if theme == "classic" else ROOT / theme
        folder.mkdir(exist_ok=True)
        for take in range(4):
            rng = random.Random(2048 + theme_index * 10 + take)
            duration = 0.105 + take * 0.006
            count = int(rate * duration)
            phases = [rng.uniform(0, math.tau) for _ in range(9)]
            frequencies = [frequency * rng.uniform(0.65, 1.65) for _ in phases]
            samples = array("h")
            for index in range(count):
                t = index / rate
                progress = index / (count - 1)
                envelope = math.sin(math.pi * progress) ** 2
                texture = sum(math.sin(math.tau * f * (t - t*t) + p)
                              for f, p in zip(frequencies, phases)) / len(phases)
                samples.append(round(32767 * 0.16 * envelope * texture))
            if sys.byteorder != "little":
                samples.byteswap()
            suffix = "" if take == 0 else f"_v{take + 1}"
            with wave.open(str(folder / f"slide{suffix}.wav"), "wb") as output:
                output.setparams((1, 2, rate, 0, "NONE", "not compressed"))
                output.writeframes(samples.tobytes())


if __name__ == "__main__":
    generate()
