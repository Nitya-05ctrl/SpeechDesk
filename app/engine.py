"""Speech-to-text engines. The rest of the app only calls Engine.transcribe()."""
import os
import threading
import numpy as np

# Whisper has no true "mixed language" switch. For Hindi + English speech ("Hinglish")
# we force Hindi and give a prompt that mixes Devanagari and Latin words, which nudges
# the model to keep English words in English instead of transliterating them.
HINGLISH_PROMPT = "आज की meeting में हम project का update discuss करेंगे, then next steps decide करेंगे।"
LANGUAGE_MODES = {"auto": None, "hi": "hi", "en": "en", "hinglish": "hi"}


class Engine:
    name = "base"

    def transcribe(self, audio: np.ndarray, mode: str) -> tuple[str, str]:
        """audio: mono float32, 16 kHz, range -1..1. Returns (text, detected_language)."""
        raise NotImplementedError


class WhisperEngine(Engine):
    """faster-whisper: open-source Whisper running locally (CPU or GPU). No API key needed."""
    name = "faster-whisper"

    def __init__(self):
        self.model_name = os.getenv("WHISPER_MODEL", "small")   # tiny, base, small, medium, large-v3
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:                                  # loaded on first use (downloads once)
            from faster_whisper import WhisperModel
            self._model = WhisperModel(
                self.model_name,
                device=os.getenv("WHISPER_DEVICE", "cpu"),
                compute_type=os.getenv("WHISPER_COMPUTE", "int8"),
            )
        return self._model

    def transcribe(self, audio, mode):
        with self._lock:                                         # one decode at a time
            model = self._load()
            segments, info = model.transcribe(
                audio,
                language=LANGUAGE_MODES.get(mode),
                initial_prompt=HINGLISH_PROMPT if mode == "hinglish" else None,
                beam_size=1,
                vad_filter=True,
                condition_on_previous_text=False,
            )
            text = " ".join(s.text.strip() for s in segments).strip()
            return text, info.language


class MockEngine(Engine):
    """Fake engine for tests and UI demos when no model is installed (ENGINE=mock)."""
    name = "mock"

    def transcribe(self, audio, mode):
        return f"Mock transcript ({len(audio) / 16000:.1f}s of audio, mode {mode})", "en"


_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = MockEngine() if os.getenv("ENGINE", "whisper") == "mock" else WhisperEngine()
    return _engine
