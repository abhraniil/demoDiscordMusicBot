"""Runs GuildPlayer against a fake voice client, so the play loop is tested without Discord."""

import asyncio

import discord

from bot.music import player as player_module
from bot.music.player import GuildPlayer
from bot.music.queue import LoopMode
from bot.music.source import SongNotFound, Track


class FakeVoice(discord.VoiceClient):
    source = None  # replaces the real property, which only accepts AudioSource objects

    def __init__(self):  # skip the real constructor
        self.played = []
        self._after = None
        self.source = None
        self.disconnected = False

    def play(self, source, *, after=None, **_):
        self.played.append(source)
        self.source = source
        self._after = after

    def finish(self):
        after, self._after = self._after, None
        if after:
            after(None)

    def is_playing(self):
        return self._after is not None

    def is_paused(self):
        return False

    def stop(self):
        self.finish()

    async def disconnect(self, *, force=False):
        self.disconnected = True


class FakeGuild:
    id = 1

    def __init__(self, voice):
        self.voice_client = voice


def track(name):
    return Track(title=name, page_url=f"https://example.com/{name}", requested_by=1)


async def fake_open_audio(t, volume):
    if t.title == "broken":
        raise SongNotFound(t.page_url)
    return t.title


def make_player(monkeypatch, idle=5.0):
    monkeypatch.setattr(player_module, "open_audio", fake_open_audio)
    voice = FakeVoice()
    messages, finished = [], []

    async def announce(text, t):
        messages.append((text, t.title if t else None))

    p = GuildPlayer(FakeGuild(voice), announce, finished.append, idle_timeout=idle, default_volume=0.5)
    return p, voice, messages, finished


async def settle():
    for _ in range(5):
        await asyncio.sleep(0)


def test_plays_queue_in_order(monkeypatch):
    async def run():
        p, voice, messages, _ = make_player(monkeypatch)
        p.queue.add_many([track("a"), track("b")])
        p.notify_new_songs()
        await settle()
        assert voice.played == ["a"]
        voice.finish()
        await settle()
        assert voice.played == ["a", "b"]
        assert [m for m, _ in messages] == ["Now playing", "Now playing"]
        await p.shutdown()

    asyncio.run(run())


def test_skips_songs_that_fail_even_when_looping(monkeypatch):
    async def run():
        p, voice, messages, _ = make_player(monkeypatch)
        p.queue.loop = LoopMode.QUEUE
        p.queue.add_many([track("broken"), track("ok")])
        p.notify_new_songs()
        await settle()
        assert voice.played == ["ok"]
        assert all(t.title != "broken" for t in p.queue.upcoming)
        assert messages[0][0].startswith("Couldn't play")
        await p.shutdown()

    asyncio.run(run())


def test_loop_track_announces_once(monkeypatch):
    async def run():
        p, voice, messages, _ = make_player(monkeypatch)
        p.queue.loop = LoopMode.TRACK
        p.queue.add(track("a"))
        p.notify_new_songs()
        await settle()
        voice.finish()
        await settle()
        assert voice.played == ["a", "a"]
        assert len(messages) == 1
        await p.shutdown()

    asyncio.run(run())


def test_leaves_after_idle_timeout(monkeypatch):
    async def run():
        p, voice, messages, finished = make_player(monkeypatch, idle=0.05)
        p.queue.add(track("a"))
        p.notify_new_songs()
        await settle()
        voice.finish()
        await asyncio.sleep(0.2)
        assert voice.disconnected
        assert finished == [1]
        assert "left the voice channel" in messages[-1][0]

    asyncio.run(run())


def test_new_song_wakes_an_idle_player(monkeypatch):
    async def run():
        p, voice, _, _ = make_player(monkeypatch)
        p.notify_new_songs()
        await settle()
        assert voice.played == []
        p.queue.add(track("late"))
        p.notify_new_songs()
        await settle()
        assert voice.played == ["late"]
        await p.shutdown()

    asyncio.run(run())
