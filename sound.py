"""Неблокирующие звуковые эффекты без дополнительных библиотек."""
from array import array
from pathlib import Path
import shutil
import subprocess
import sys
import time
from random import choice
from tempfile import TemporaryDirectory
import wave

SOUNDS = Path(__file__).parent / "sounds"
SOUND_DESCRIPTIONS = {
    "classic": "Тёплые клавиши и мягкие деревянные переливы.",
    "polar": "Холодное стекло, кристальные ноты и воздушные отражения.",
    "neon": "Мягкий синтезатор, упругие аккорды и электронные акценты.",
    "obsidian": "Глубокие резонансные тоны, медь и приглушённые колокола.",
}

SOUND_DESCRIPTIONS.update({'sakura': 'Щипковые ноты, нежные струны и короткие переливы.',
 'forest': 'Деревянные тоны и мягкие флейтовые переливы.',
 'sunset': 'Тёплое электропиано и спокойные вечерние аккорды.',
 'moon': 'Серебристая челеста и воздушные лунные колокольчики.'})


# Voices are bounded: two merge tails, one world effect, one UI accent.
MERGE_CUES = {"merge", "merge_large", "chord"}
WORLD_CUES = {"fire", "ice", "thaw", "lightning", "geyser",
              "enchant_fire", "enchant_ice", "enchant_lightning"}
PRIORITY = {"coin": 1, "purchase": 2, "start": 2,
            "contract": 3, "discovery": 4, "game_over": 5}
GROUP_GAIN = {"merge": 0.55, "world": 0.8, "ui": 0.6, "motion": 0.3}


class SoundPlayer:
    def __init__(self, enabled=True, volume=35, scheduler=None):
        self.theme = "classic"
        self.enabled = enabled
        self.volume = max(0, min(100, int(volume)))
        self.scheduler = scheduler
        self.pending_timer = None
        self.pending = {}
        self.last_take = {}
        self.processes = {}
        self.windows_until = 0
        self.cache = TemporaryDirectory(prefix="2048-sound-")
        self.backend = next(
            (name for name in ("afplay", "paplay", "aplay") if shutil.which(name)), None)
        self.windows = sys.platform == "win32"
        self.available = self.backend is not None or self.windows

    def set_theme(self, theme):
        theme = theme if theme in SOUND_DESCRIPTIONS else "classic"
        if theme != self.theme:
            self.stop()
            self.theme = theme

    def select_take(self, name, theme):
        folder = SOUNDS if theme == "classic" else SOUNDS / theme
        options = [name]
        if name in MERGE_CUES or name in {"coin", "slide"}:
            options += [f"{name}_v{index}" for index in (2, 3, 4)
                        if (folder / f"{name}_v{index}.wav").exists()]
        key = (theme, name)
        choices = [item for item in options if item != self.last_take.get(key)]
        selected = choice(choices or options)
        self.last_take[key] = selected
        return selected

    def scaled_file(self, name, theme=None, group=None, duck=False):
        theme = self.theme if theme is None else theme if theme in SOUND_DESCRIPTIONS else "classic"
        source = SOUNDS / theme / f"{name}.wav"
        if theme == "classic" or not source.exists():
            source = SOUNDS / f"{name}.wav"
        group = group or ("motion" if name.split("_v")[0] == "slide"
                          else "merge" if name.split("_v")[0] in MERGE_CUES
                          else "world" if name in WORLD_CUES else "ui")
        target = Path(self.cache.name) / f"{theme}-{name}-{group}-{self.volume}-{int(duck)}.wav"
        if target.exists():
            return target
        with wave.open(str(source), "rb") as audio:
            parameters = audio.getparams()
            samples = array("h", audio.readframes(audio.getnframes()))
        if sys.byteorder != "little":
            samples.byteswap()
        gain = (self.volume / 100) ** 2 * GROUP_GAIN[group]
        if duck:
            gain *= 0.35
        samples = array("h", (int(value * gain) for value in samples))
        if sys.byteorder != "little":
            samples.byteswap()
        with wave.open(str(target), "wb") as audio:
            audio.setparams(parameters)
            audio.writeframes(samples.tobytes())
        return target

    def busy(self, slot):
        if self.windows:
            return time.monotonic() < self.windows_until
        process = self.processes.get(slot)
        return process is not None and process.poll() is None

    def queue(self, name, theme, group):
        previous = self.pending.get(group)
        priority = PRIORITY.get(name, 4)
        if previous and PRIORITY.get(previous[0], 4) > priority:
            return
        expiry = time.monotonic() + (0.35 if group == "world" else 1.2)
        self.pending[group] = (name, theme, expiry)
        if self.scheduler is not None and self.pending_timer is None:
            self.pending_timer = self.scheduler.after(25, self.update)

    def play(self, name, channel=None, theme=None):
        if (not self.available or not self.enabled or self.volume == 0
                or not name.replace("_", "").isalnum()):
            return False
        theme = self.theme if theme is None else theme if theme in SOUND_DESCRIPTIONS else "classic"
        group = ("motion" if name == "slide" else "merge" if name in MERGE_CUES
                 else "world" if name in WORLD_CUES else "ui")
        # End-of-round feedback must not be followed by stale rewards or effects.
        if name == "game_over":
            self.stop()
        if group == "motion" and any(self.busy(s) for s in
                                      ("motion", "world", "ui", "merge", "merge_tail")):
            return False
        slot = group
        if group == "merge":
            if self.busy("merge"):
                slot = "merge_tail"
                if self.busy(slot):
                    return False
        elif self.busy(slot):
            self.queue(name, theme, group)
            return False
        try:
            take = self.select_take(name, theme)
            path = self.scaled_file(take, theme, group, duck=group == "merge" and self.busy("world"))
            if self.windows:
                import winsound
                with wave.open(str(path), "rb") as audio:
                    duration = audio.getnframes() / audio.getframerate()
                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
                self.windows_until = time.monotonic() + duration
            else:
                self.processes[slot] = subprocess.Popen(
                    [self.backend, str(path)], stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return True
        except (OSError, ValueError, wave.Error, RuntimeError):
            return False

    def update(self):
        self.pending_timer = None
        for group, (name, theme, expiry) in list(self.pending.items()):
            if time.monotonic() > expiry:
                del self.pending[group]
            elif not self.busy(group):
                del self.pending[group]
                self.play(name, theme=theme)
        if self.pending and self.scheduler is not None:
            self.pending_timer = self.scheduler.after(25, self.update)

    def stop(self):
        if self.pending_timer is not None and self.scheduler is not None:
            self.scheduler.after_cancel(self.pending_timer)
            self.pending_timer = None
        self.pending.clear()
        self.windows_until = 0
        if self.windows:
            import winsound
            winsound.PlaySound(None, winsound.SND_PURGE)
        for process in self.processes.values():
            if process.poll() is None:
                try:
                    process.terminate()
                except ProcessLookupError:
                    pass
            try:
                process.wait(timeout=0.3)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        self.processes.clear()

    def close(self):
        self.stop()
        self.cache.cleanup()
