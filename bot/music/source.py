"""Finding songs with yt-dlp and turning them into audio Discord can play."""

from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from functools import partial
from typing import Any, Dict, List, Optional

import discord
import yt_dlp

URL_PATTERN = re.compile(r"^https?://", re.IGNORECASE)

# Used to find songs. Playlists are listed without resolving each entry, which keeps big playlists fast.
_SEARCH_OPTIONS: Dict[str, Any] = {
    "quiet": True,
    "no_warnings": True,
    "noplaylist": False,
    "extract_flat": "in_playlist",
    "default_search": "ytsearch",
    "skip_download": True,
}

# Used right before a song plays, to get a fresh audio stream URL (they expire after a few hours).
_STREAM_OPTIONS: Dict[str, Any] = {
    "quiet": True,
    "no_warnings": True,
    "noplaylist": True,
    "format": "bestaudio/best",
    "skip_download": True,
}

_FFMPEG_BEFORE = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5 -nostdin"
_FFMPEG_OPTIONS = "-vn"


class SongNotFound(Exception):
    pass


@dataclass
class Track:
    title: str
    page_url: str
    requested_by: int
    duration: Optional[int] = None  # seconds; None for live streams or unknown
    uploader: Optional[str] = None
    thumbnail: Optional[str] = None

    @property
    def duration_text(self) -> str:
        return format_duration(self.duration)


def format_duration(seconds: Optional[int]) -> str:
    if seconds is None:
        return "live"
    seconds = int(seconds)
    hours, rest = divmod(seconds, 3600)
    minutes, secs = divmod(rest, 60)
    return f"{hours}:{minutes:02}:{secs:02}" if hours else f"{minutes}:{secs:02}"


def _entry_url(entry: Dict[str, Any]) -> Optional[str]:
    url = entry.get("webpage_url") or entry.get("original_url") or entry.get("url")
    if url and not URL_PATTERN.match(url) and entry.get("ie_key") == "Youtube":
        url = f"https://www.youtube.com/watch?v={url}"
    return url


def _to_track(entry: Dict[str, Any], requested_by: int) -> Optional[Track]:
    url = _entry_url(entry)
    if not url:
        return None
    thumbnails = entry.get("thumbnails") or []
    thumbnail = entry.get("thumbnail") or (thumbnails[-1].get("url") if thumbnails else None)
    duration = entry.get("duration")
    return Track(
        title=entry.get("title") or url,
        page_url=url,
        requested_by=requested_by,
        duration=int(duration) if duration else None,
        uploader=entry.get("uploader") or entry.get("channel"),
        thumbnail=thumbnail,
    )


def _search_blocking(query: str, requested_by: int, max_playlist: int) -> List[Track]:
    target = query if URL_PATTERN.match(query) else f"ytsearch1:{query}"
    with yt_dlp.YoutubeDL(_SEARCH_OPTIONS) as ydl:
        info = ydl.extract_info(target, download=False)
    if not info:
        raise SongNotFound(query)
    entries = info.get("entries")
    if entries is None:
        track = _to_track(info, requested_by)
        tracks = [track] if track else []
    else:
        tracks = [t for t in (_to_track(e, requested_by) for e in list(entries)[:max_playlist] if e) if t]
    if not tracks:
        raise SongNotFound(query)
    return tracks


async def find_tracks(query: str, requested_by: int, max_playlist: int = 100) -> List[Track]:
    """Finds songs for a URL, playlist URL or search words. Raises SongNotFound."""
    loop = asyncio.get_running_loop()
    try:
        return await loop.run_in_executor(None, partial(_search_blocking, query, requested_by, max_playlist))
    except yt_dlp.utils.DownloadError as error:
        raise SongNotFound(query) from error


def _stream_url_blocking(page_url: str) -> Dict[str, Any]:
    with yt_dlp.YoutubeDL(_STREAM_OPTIONS) as ydl:
        info = ydl.extract_info(page_url, download=False)
    if not info or not info.get("url"):
        raise SongNotFound(page_url)
    return info


async def open_audio(track: Track, volume: float) -> discord.PCMVolumeTransformer:
    """Gets a fresh stream for the track and wraps it so the volume can change while it plays."""
    loop = asyncio.get_running_loop()
    try:
        info = await loop.run_in_executor(None, partial(_stream_url_blocking, track.page_url))
    except yt_dlp.utils.DownloadError as error:
        raise SongNotFound(track.page_url) from error
    if track.duration is None and info.get("duration"):
        track.duration = int(info["duration"])
    if not track.thumbnail:
        track.thumbnail = info.get("thumbnail")
    before = _FFMPEG_BEFORE
    user_agent = (info.get("http_headers") or {}).get("User-Agent")
    if user_agent:
        before += f' -user_agent "{user_agent}"'
    audio = discord.FFmpegPCMAudio(info["url"], before_options=before, options=_FFMPEG_OPTIONS)
    return discord.PCMVolumeTransformer(audio, volume=volume)
