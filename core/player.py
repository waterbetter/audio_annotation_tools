"""音频播放器：sounddevice.play() 简单 API，用墙上时间追踪播放位置"""
import time
import numpy as np
import sounddevice as sd
import librosa
from typing import Optional

def _get_device_sr() -> int:
    """查询系统默认输出设备的采样率，跨平台兼容"""
    try:
        return int(sd.query_devices(kind='output')['default_samplerate'])
    except Exception:
        return 48000

_TARGET_SR = _get_device_sr()


class AudioPlayer:
    def __init__(self):
        self._samples: Optional[np.ndarray] = None
        self._sr: int = 44100
        self._pos: int = 0               # 暂停/停止时的帧位置
        self._playing: bool = False
        self._play_start_wall: float = 0.0   # play() 时的墙上时间
        self._play_start_pos: int = 0        # play() 时的帧位置
        self._play_error: Optional[str] = None
        self._play_end_pos: int = 0
        self._chunk: Optional[np.ndarray] = None  # 保持音频块引用，防止 GC 提前回收

    def load(self, samples: np.ndarray, sr: int):
        self.stop()
        samples = samples.astype(np.float32)
        if sr != _TARGET_SR:
            samples = librosa.resample(samples, orig_sr=sr, target_sr=_TARGET_SR)
        self._samples = samples
        self._sr = _TARGET_SR
        self._pos = 0
        self._play_end_pos = 0

    def play(self, start_time: float = None, end_time: float = None):
        if self._samples is None:
            return
        sd.stop()
        if start_time is not None:
            self._pos = int(start_time * self._sr)
        self._pos = max(0, min(self._pos, len(self._samples) - 1))
        end_pos = int(end_time * self._sr) if end_time is not None else len(self._samples)
        end_pos = min(end_pos, len(self._samples))
        # 保持对 chunk 的引用，防止 PortAudio 后台线程使用时被 GC 提前回收
        self._chunk = np.ascontiguousarray(self._samples[self._pos:end_pos])
        try:
            sd.play(self._chunk, self._sr)
        except Exception as e:
            self._play_error = str(e)
            self._chunk = None
            return
        self._play_error = None
        self._playing = True
        self._play_start_wall = time.time()
        self._play_start_pos = self._pos
        self._play_end_pos = end_pos

    def pause(self):
        if not self._playing:
            return
        # 计算当前位置后再停止
        elapsed = time.time() - self._play_start_wall
        self._pos = min(
            self._play_start_pos + int(elapsed * self._sr),
            len(self._samples)
        )
        try:
            sd.stop()
        except Exception:
            pass
        self._playing = False
        self._chunk = None

    def stop(self):
        try:
            sd.stop()
        except Exception:
            pass
        self._playing = False
        self._pos = 0
        self._chunk = None

    def seek(self, time_sec: float):
        was_playing = self._playing
        if was_playing:
            try:
                sd.stop()
            except Exception:
                pass
            self._playing = False
            self._chunk = None
        self._pos = int(time_sec * self._sr)
        if was_playing:
            self.play()

    @property
    def current_time(self) -> float:
        if self._playing:
            elapsed = time.time() - self._play_start_wall
            pos = self._play_start_pos + int(elapsed * self._sr)
            if pos >= self._play_end_pos:
                self._playing = False
                self._pos = self._play_end_pos
                return self._pos / self._sr
            return pos / self._sr
        return self._pos / self._sr

    @property
    def is_playing(self) -> bool:
        if self._playing and self._samples is not None:
            elapsed = time.time() - self._play_start_wall
            if self._play_start_pos + int(elapsed * self._sr) >= self._play_end_pos:
                self._playing = False
                self._pos = self._play_end_pos
        return self._playing
