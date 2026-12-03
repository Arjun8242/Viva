"""tts.py: Stream text-to-speech audio from Sarvam AI."""

import asyncio
from collections.abc import Awaitable, Callable

import httpx

try:
    from config import (
        SARVAM_API_KEY,
        SARVAM_TTS_URL,
        TTS_LANGUAGE,
        TTS_MODEL,
        TTS_OUTPUT_FORMAT,
        TTS_SPEAKER,
    )
except (ImportError, ModuleNotFoundError):
    from backend.config import (
        SARVAM_API_KEY,
        SARVAM_TTS_URL,
        TTS_LANGUAGE,
        TTS_MODEL,
        TTS_OUTPUT_FORMAT,
        TTS_SPEAKER,
    )


def create_tts_client() -> httpx.AsyncClient:
    return httpx.AsyncClient(
        timeout=httpx.Timeout(connect=5.0, read=10.0, write=10.0, pool=5),
        limits=httpx.Limits(keepalive_expiry=60)
    )


async def warm_tts(client: httpx.AsyncClient):
    async def _discard(_: bytes) -> None:
        pass

    try:
        await stream_tts("Hi.", asyncio.Event(), _discard, client)
    except Exception as err:  # noqa: BLE001 - warm-up is best effort; a real call reports its own error
        print(f"[TTS] warm-up failed: {err}")

async def stream_tts(
    text: str,
    interrupt_event: asyncio.Event,
    on_chunk: Callable[[bytes], Awaitable[None]],
    client: httpx.AsyncClient,
    speaker: str = "",
) -> None:
    """Generate speech and pass each audio chunk to an async callback.

    speaker: a Sarvam bulbul:v3 voice (an interview persona's); "" uses TTS_SPEAKER.
    """

    headers = {
        "Content-Type": "application/json",
        "api-subscription-key": SARVAM_API_KEY,
    }

    payload = {
        "text": text,
        "language_code": TTS_LANGUAGE,
        "model": TTS_MODEL,
        "speaker": speaker or TTS_SPEAKER,
        "output_audio_codec": TTS_OUTPUT_FORMAT,
    }

    async with client.stream(
        "POST",
        SARVAM_TTS_URL,
        headers=headers,
        json=payload,
    ) as response:

        if not response.is_success:
            body = (await response.aread()).decode(
                "utf-8", errors="replace"
            )
            raise RuntimeError(
                f"TTS failed: {response.status_code}: {body[:100]}"
            )

        async for chunk in response.aiter_bytes():
            if interrupt_event.is_set():
                print("TTS stream interrupted")
                return

            if chunk:
                await on_chunk(chunk)
