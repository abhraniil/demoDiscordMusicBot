"""One player per server: plays the queue in order and leaves the voice channel when idle."""

from __future__ import annotations

import asyncio
import logging
from typing import Awaitable, Callable, Optional

import discord

from .queue import MusicQueue
from .source import SongNotFound, Track, open_audio

log = logging.getLogger(__name__)

Announce = Callable[[str, Optional[Track]], Awaitable[None]]


class GuildPlayer:
    def __init__(
        self,
        guild: discord.Guild,
        announce: Announce,
        on_finished: Callable[[int], None],
        idle_timeout: float,
        default_volume: float,
    ) -> None:
        self.guild = guild
        self.queue: MusicQueue[Track] = MusicQueue()
        self.volume = default_volume
        self._announce = announce
        self._on_finished = on_finished
        self._idle_timeout = idle_timeout
        self._wake = asyncio.Event()
        self._song_done = asyncio.Event()
        self._task: Optional[asyncio.Task[None]] = None
        self._last_announced: Optional[Track] = None

    # ---- lifecycle -------------------------------------------------------

    @property
    def voice(self) -> Optional[discord.VoiceClient]:
        client = self.guild.voice_client
        return client if isinstance(client, discord.VoiceClient) else None

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run(), name=f"player-{self.guild.id}")

    def notify_new_songs(self) -> None:
        self.start()
        self._wake.set()

    async def shutdown(self) -> None:
        """Stops playback, empties the queue and leaves the voice channel."""
        self.queue.clear()
        if self._task and not self._task.done() and self._task is not asyncio.current_task():
            self._task.cancel()
        voice = self.voice
        if voice:
            voice.stop()
            await voice.disconnect(force=False)
        self._on_finished(self.guild.id)

    # ---- controls --------------------------------------------------------

    def skip(self) -> bool:
        voice = self.voice
        if not voice or not (voice.is_playing() or voice.is_paused()):
            return False
        self.queue.skip()
        voice.stop()  # the after-callback moves on to the next song
        return True

    def set_volume(self, volume: float) -> None:
        self.volume = volume
        voice = self.voice
        if voice and isinstance(voice.source, discord.PCMVolumeTransformer):
            voice.source.volume = volume

    # ---- the loop --------------------------------------------------------

    async def _run(self) -> None:
        try:
            while True:
                track = self.queue.advance()
                if track is None:
                    if not await self._wait_for_songs():
                        await self._announce("Nothing played for a while, so I left the voice channel.", None)
                        await self.shutdown()
                        return
                    continue
                await self._play(track)
        except asyncio.CancelledError:
            raise
        except Exception:  # keep one bad song from killing the player silently
            log.exception("Player for guild %s stopped", self.guild.id)
            await self._announce("Something went wrong with playback, so I stopped.", None)
            await self.shutdown()

    async def _wait_for_songs(self) -> bool:
        self._wake.clear()
        if not self.queue.is_empty():
            return True
        try:
            await asyncio.wait_for(self._wake.wait(), timeout=self._idle_timeout)
            return True
        except asyncio.TimeoutError:
            return False

    async def _play(self, track: Track) -> None:
        voice = self.voice
        if voice is None:
            self.queue.clear()
            return
        try:
            audio = await open_audio(track, self.volume)
        except SongNotFound:
            await self._announce(f"Couldn't play **{discord.utils.escape_markdown(track.title)}**, skipping it.", None)
            self.queue.drop_current()
            return

        self._song_done.clear()
        loop = asyncio.get_running_loop()

        def after(error: Optional[Exception]) -> None:
            if error:
                log.warning("Playback error in guild %s: %s", self.guild.id, error)
            loop.call_soon_threadsafe(self._song_done.set)

        voice.play(audio, after=after)
        if track is not self._last_announced:  # don't repeat the message when looping one song
            self._last_announced = track
            await self._announce("Now playing", track)
        await self._song_done.wait()
