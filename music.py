"""Looping music in a separate player, independent of effect voice limits."""
from pathlib import Path
import shutil
import subprocess

class MusicPlayer:
    def __init__(self, root, sound):
        self.root, self.sound = root, sound
        self.enabled = True
        self.backend = shutil.which('ffplay')
        self.process = None
        self.state = None
        self.timer = root.after(500, self.update)

    def update(self):
        self.timer = None
        state = (self.sound.theme, self.sound.volume, self.sound.enabled, self.enabled)
        if state != self.state:
            self.stop()
            self.state = state
            theme, volume, audible, enabled = state
            path = Path(__file__).parent/'sounds'/'music'/f'{theme}.wav'
            if self.backend and audible and enabled and volume and path.exists():
                try:
                    self.process = subprocess.Popen(
                        [self.backend, '-nodisp', '-autoexit', '-loglevel', 'quiet',
                         '-loop', '0', '-af', f'volume={(volume/100)**2*.5},afade=t=in:d=1.5',
                         str(path)], stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except OSError:
                    self.process = None
        self.timer = self.root.after(400, self.update)

    def stop(self):
        if self.process is not None:
            self.process.terminate()
            try:
                self.process.wait(timeout=.3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process = None

    def close(self):
        if self.timer is not None:
            self.root.after_cancel(self.timer)
        self.stop()
