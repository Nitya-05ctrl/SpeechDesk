"""Turns a continuous stream of 16 kHz PCM audio into utterances using simple energy-based detection."""
import numpy as np

SAMPLE_RATE = 16000
SPEECH_RMS = 0.012          # chunk louder than this counts as speech
PARTIAL_EVERY = 1.2         # seconds of new audio between live (partial) updates
END_SILENCE = 0.9           # seconds of silence that end an utterance
MAX_UTTERANCE = 25.0        # force a final result after this many seconds
PRE_ROLL = 0.4              # keep this much audio before speech starts


class UtteranceBuffer:
    def __init__(self):
        self.chunks: list[np.ndarray] = []
        self.samples = 0
        self.speech_seen = False
        self.silence = 0.0                  # trailing silence in seconds
        self.since_partial = 0.0

    def feed(self, pcm16: bytes) -> None:
        # Ignore a trailing odd byte so frombuffer never fails on malformed input.
        usable = len(pcm16) - (len(pcm16) % 2)
        if usable == 0:
            return
        chunk = np.frombuffer(pcm16[:usable], dtype="<i2").astype(np.float32) / 32768.0
        seconds = len(chunk) / SAMPLE_RATE
        loud = float(np.sqrt(np.mean(chunk ** 2))) >= SPEECH_RMS

        self.chunks.append(chunk)
        self.samples += len(chunk)
        if loud:
            self.speech_seen = True
            self.silence = 0.0
        else:
            self.silence += seconds
        if self.speech_seen:
            self.since_partial += seconds
        else:
            self._trim_pre_roll()

    def _trim_pre_roll(self):
        keep = int(PRE_ROLL * SAMPLE_RATE)
        audio = np.concatenate(self.chunks)[-keep:]
        self.chunks, self.samples = [audio], len(audio)

    def audio(self) -> np.ndarray:
        return np.concatenate(self.chunks) if self.chunks else np.zeros(0, dtype=np.float32)

    def should_partial(self) -> bool:
        return self.speech_seen and self.silence < END_SILENCE and self.since_partial >= PARTIAL_EVERY

    def should_final(self) -> bool:
        too_long = self.samples / SAMPLE_RATE >= MAX_UTTERANCE
        return self.speech_seen and (self.silence >= END_SILENCE or too_long)

    def mark_partial_sent(self):
        self.since_partial = 0.0

    def reset(self):
        self.__init__()
