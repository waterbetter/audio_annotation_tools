"""音频加载与频谱计算"""
import numpy as np
import soundfile as sf
import librosa
from typing import Tuple, Optional


class AudioData:
    def __init__(self):
        self.samples: Optional[np.ndarray] = None  # 单声道 float32
        self.sample_rate: int = 0
        self.duration: float = 0.0
        self.spectrogram: Optional[np.ndarray] = None  # (freq_bins, time_frames) log-power
        self.spec_times: Optional[np.ndarray] = None   # 时间轴（秒）
        self.spec_freqs: Optional[np.ndarray] = None   # 频率轴（Hz）

    @property
    def time_axis(self) -> np.ndarray:
        if self.samples is not None:
            return np.linspace(0, self.duration, len(self.samples))
        return np.array([])


def load_audio(path: str, sr: int = None) -> AudioData:
    """加载 WAV 文件，计算 mel 频谱图"""
    data = AudioData()
    samples, sample_rate = sf.read(path, dtype="float32", always_2d=False)
    # 多声道转单声道
    if samples.ndim > 1:
        samples = samples.mean(axis=1)
    data.samples = samples
    data.sample_rate = sample_rate
    data.duration = len(samples) / sample_rate

    # 计算 mel 频谱图
    n_fft = 1024
    hop_length = 64    # 时间分辨率 4ms/帧
    n_mels = 256       # 256 频率箱
    mel = librosa.feature.melspectrogram(
        y=samples,
        sr=sample_rate,
        n_fft=n_fft,
        hop_length=hop_length,
        n_mels=n_mels,
        fmax=sample_rate / 2
    )
    log_mel = librosa.power_to_db(mel, ref=np.max)  # shape: (n_mels, T)
    # 百分位数归一化：避免极端值压缩对比度
    p2 = np.percentile(log_mel, 2)
    p98 = np.percentile(log_mel, 98)
    log_mel_norm = np.clip((log_mel - p2) / (p98 - p2 + 1e-8), 0, 1)
    data.spectrogram = log_mel_norm

    # 时间轴和频率轴
    T = log_mel.shape[1]
    data.spec_times = librosa.frames_to_time(
        np.arange(T), sr=sample_rate, hop_length=hop_length
    )
    data.spec_freqs = librosa.mel_frequencies(n_mels=n_mels, fmax=sample_rate / 2)

    return data
