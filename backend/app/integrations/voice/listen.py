"""Streaming listen: the phone streams mic PCM, Saarthi answers with live captions and a final text.

Partials re-transcribe everything heard so far (Sarvam / ElevenLabs batch STT) each time
`partial_every_s` of new audio arrives, one request at a time. When the phone says the user
stopped, a partial that already covered all audio is the final, so the answer is instant.
Audio stays in memory for the turn only; it is never stored.
"""

from __future__ import annotations

import asyncio
import struct
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.logging import get_logger
from app.integrations.voice.stt import SttUnavailableError, Transcript

log = get_logger(__name__)

SAMPLE_RATE = 16_000
BYTES_PER_SECOND = SAMPLE_RATE * 2  # mono PCM16
MIN_SPEECH_S = 0.25
DEFAULT_PARTIAL_EVERY_S = 1.2
DEFAULT_MAX_SECONDS = 30.0

TranscribeFn = Callable[[bytes, str | None], Awaitable[Transcript]]
SendFn = Callable[[dict[str, Any]], Awaitable[None]]


def wav_from_pcm(pcm: bytes, sample_rate: int = SAMPLE_RATE) -> bytes:
    """Wrap mono PCM16 in a 44-byte WAV header."""
    header = b"RIFF" + struct.pack("<I", 36 + len(pcm)) + b"WAVE"
    header += b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, sample_rate, sample_rate * 2, 2, 16)
    header += b"data" + struct.pack("<I", len(pcm))
    return header + pcm


class ListenSession:
    def __init__(
        self,
        transcribe: TranscribeFn,
        language: str | None,
        *,
        send: SendFn,
        partial_every_s: float = DEFAULT_PARTIAL_EVERY_S,
        max_seconds: float = DEFAULT_MAX_SECONDS,
    ) -> None:
        self._transcribe = transcribe
        self._language = language
        self._send = send
        self._partial_every = int(partial_every_s * BYTES_PER_SECOND)
        self._max_bytes = int(max_seconds * BYTES_PER_SECOND)
        self._pcm = bytearray()
        self._partial_task: asyncio.Task[None] | None = None
        self._partial_upto = 0  # audio the in-flight partial will cover
        self._partial_covered = 0
        self._last_partial: Transcript | None = None
        self._billed_seconds = 0.0
        self._billed_by_provider: dict[str, float] = {}

    @property
    def duration_s(self) -> float:
        return len(self._pcm) / BYTES_PER_SECOND

    @property
    def billed_stt_seconds(self) -> float:
        """Total audio seconds actually sent to STT providers across partials and final."""
        return self._billed_seconds

    @property
    def billed_stt_by_provider(self) -> dict[str, float]:
        """Audio seconds sent to each STT provider during this session."""
        return dict(self._billed_by_provider)

    def _record_stt_sent(self, pcm_bytes: int, provider: str | None) -> None:
        if pcm_bytes <= 0:
            return
        sent_s = pcm_bytes / BYTES_PER_SECOND
        self._billed_seconds += sent_s
        key = provider or "unknown"
        self._billed_by_provider[key] = self._billed_by_provider.get(key, 0.0) + sent_s

    @property
    def full(self) -> bool:
        return len(self._pcm) >= self._max_bytes

    async def feed(self, chunk: bytes) -> None:
        if not chunk or self.full:
            return
        room = self._max_bytes - len(self._pcm)
        self._pcm.extend(chunk[:room])
        if len(self._pcm) % 2:  # keep whole samples only
            del self._pcm[-1]
        self._maybe_start_partial()

    def _maybe_start_partial(self) -> None:
        if self._partial_task is not None and not self._partial_task.done():
            return
        # From the last try, not the last success: a failed one waits for new audio as well.
        if len(self._pcm) - self._partial_upto < self._partial_every:
            return
        self._partial_upto = len(self._pcm)
        self._partial_task = asyncio.create_task(self._partial(self._partial_upto))

    async def _partial(self, upto: int) -> None:
        try:
            result = await self._transcribe(wav_from_pcm(bytes(self._pcm[:upto])), self._language)
        except SttUnavailableError as exc:
            self._record_stt_sent(upto, None)
            log.info("listen_partial_failed", error=str(exc)[:120])
            return
        self._record_stt_sent(upto, result.provider)
        self._partial_covered = upto
        self._last_partial = result
        if result.text:
            await self._send({"type": "partial", "text": result.text})

    async def settle(self) -> None:
        """Wait for the partial in flight, if any."""
        if self._partial_task is not None:
            await asyncio.gather(self._partial_task, return_exceptions=True)

    async def finish(self) -> Transcript | None:
        """Final text for the turn; None when too little audio to be speech.

        A partial still in flight is awaited only if it will cover all the audio;
        otherwise it is cancelled so a slow partial never delays the answer.
        """
        if self._partial_task is not None and not self._partial_task.done():
            if self._partial_upto >= len(self._pcm):
                await self.settle()
            else:
                self.cancel()
        if len(self._pcm) < int(MIN_SPEECH_S * BYTES_PER_SECOND):
            return None
        if self._last_partial is not None and self._partial_covered >= len(self._pcm):
            return self._last_partial
        try:
            result = await self._transcribe(wav_from_pcm(bytes(self._pcm)), self._language)
        except SttUnavailableError:
            self._record_stt_sent(len(self._pcm), None)
            raise
        self._record_stt_sent(len(self._pcm), result.provider)
        if not result.text.strip() and self._last_partial is not None and self._last_partial.text.strip():
            return self._last_partial
        return result

    def cancel(self) -> None:
        if self._partial_task is not None:
            self._partial_task.cancel()
