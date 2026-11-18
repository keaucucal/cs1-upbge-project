"""UPBGE opening playback; owns the movie texture and its synchronized audio."""
from pathlib import Path

HOLD_TO_SKIP = 0.8


class Movie:
    def __init__(self, scene, path):
        import aud
        import bge

        self.camera = scene.objects["Delta Intro Camera"]
        self.texture = None
        self.audio = None
        self.source = None
        self.closed = False
        self.held_since = None
        self.started = bge.logic.getRealTime()
        movie_path = bge.logic.expandPath(path)
        if not Path(movie_path).is_file():
            raise RuntimeError('Opening movie missing: ' + movie_path)
        try:
            self.source = bge.texture.VideoFFmpeg(movie_path)
            self.source.repeat = 0
            self.texture = bge.texture.Texture(
                scene.objects['Delta Intro Surface'], 0, 0)
            self.texture.source = self.source
            if not self.source.play():
                raise RuntimeError('Opening video decoder could not start')
            self.texture.refresh(True, 0.0)
            if self.source.status in (bge.texture.SOURCE_ERROR, bge.texture.SOURCE_EMPTY):
                raise RuntimeError('Opening video decoder failed to load')
            self.device = aud.Device()
            self.sound = aud.Sound(movie_path)
            self.audio = self.device.play(self.sound)
            if self.audio is None:
                raise RuntimeError('Opening audio could not start')
        except Exception:
            self.close()
            raise

    def update(self, now, space_held):
        """Return True on EOF or a continuous hold. Release resets the hold."""
        import bge
        if self.closed:
            return True
        self.camera.ortho_scale = max(16.0, 9.0 * bge.render.getWindowWidth() / max(1, bge.render.getWindowHeight()))
        self.held_since = (self.held_since if self.held_since is not None else now) if space_held else None
        if self.held_since is not None and now - self.held_since >= HOLD_TO_SKIP:
            self.close()
            return True
        # Audio is the master clock while active; keep decoding until video EOF.
        elapsed = max(0.0, now - self.started)
        timestamp = self.audio.position if self.audio.status else elapsed
        self.texture.refresh(True, timestamp)
        if self.source.status in (bge.texture.SOURCE_ERROR, bge.texture.SOURCE_EMPTY):
            raise RuntimeError('Opening video decoding failed')
        end = self.source.range[1]
        if self.source.status == bge.texture.SOURCE_STOPPED or (end > 0 and timestamp >= end):
            self.close()
            return True
        return False

    def close(self):
        if self.closed:
            return
        self.closed = True
        if self.audio is not None:
            self.audio.stop()
        if self.source is not None:
            self.source.stop()
        if self.texture is not None:
            self.texture.close()

