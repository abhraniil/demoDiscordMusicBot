"""Slash commands for the music player."""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, Optional

import discord
from discord import app_commands
from discord.ext import commands

from ..config import Config
from .player import GuildPlayer
from .queue import LoopMode
from .source import SongNotFound, Track, find_tracks, format_duration

log = logging.getLogger(__name__)

PAGE_SIZE = 10
EMPTY_CHANNEL_GRACE = 60  # seconds to wait before leaving a voice channel with no listeners


def _title(track: Track) -> str:
    return discord.utils.escape_markdown(track.title)


def _link(track: Track) -> str:
    return f"[{_title(track)}]({track.page_url})"


class CommandError(app_commands.AppCommandError):
    """An error whose message is safe to show to the user."""


class Music(commands.Cog):
    def __init__(self, bot: commands.Bot, config: Config) -> None:
        self.bot = bot
        self.config = config
        self.players: Dict[int, GuildPlayer] = {}
        self.text_channels: Dict[int, int] = {}  # guild id -> channel for "now playing" messages
        self._empty_timers: Dict[int, asyncio.Task[None]] = {}

    # ---- helpers ---------------------------------------------------------

    def _player(self, guild: discord.Guild) -> GuildPlayer:
        player = self.players.get(guild.id)
        if player is None:
            player = GuildPlayer(
                guild,
                announce=lambda text, track, gid=guild.id: self._announce(gid, text, track),
                on_finished=lambda gid: self.players.pop(gid, None),
                idle_timeout=self.config.idle_timeout,
                default_volume=self.config.default_volume,
            )
            self.players[guild.id] = player
        return player

    async def _announce(self, guild_id: int, text: str, track: Optional[Track]) -> None:
        channel = self.bot.get_channel(self.text_channels.get(guild_id, 0))
        if not isinstance(channel, discord.abc.Messageable):
            return
        try:
            if track is None:
                await channel.send(text)
            else:
                await channel.send(embed=self._track_embed(text, track, self.players.get(guild_id)))
        except discord.HTTPException:
            log.warning("Couldn't post in channel %s", getattr(channel, "id", "?"))

    def _track_embed(self, heading: str, track: Track, player: Optional[GuildPlayer]) -> discord.Embed:
        embed = discord.Embed(title=heading, description=_link(track), colour=discord.Colour.blurple())
        embed.add_field(name="Length", value=track.duration_text)
        embed.add_field(name="Requested by", value=f"<@{track.requested_by}>")
        if player is not None:
            embed.add_field(name="Loop", value=player.queue.loop.value)
            embed.add_field(name="Volume", value=f"{round(player.volume * 100)}%")
            embed.add_field(name="Up next", value=str(len(player.queue)))
        if track.uploader:
            embed.set_footer(text=track.uploader)
        if track.thumbnail:
            embed.set_thumbnail(url=track.thumbnail)
        return embed

    @staticmethod
    def _member(interaction: discord.Interaction) -> discord.Member:
        if interaction.guild is None or not isinstance(interaction.user, discord.Member):
            raise CommandError("Music commands only work in a server.")
        return interaction.user

    def _require_same_channel(self, interaction: discord.Interaction) -> GuildPlayer:
        """The person must be in the bot's voice channel, and the bot must be playing there."""
        member = self._member(interaction)
        player = self.players.get(member.guild.id)
        voice = player.voice if player else None
        if player is None or voice is None:
            raise CommandError("I'm not playing anything right now.")
        if member.voice is None or member.voice.channel != voice.channel:
            raise CommandError(f"Join {voice.channel.mention} to control the music.")
        return player

    async def cog_app_command_error(
        self, interaction: discord.Interaction, error: app_commands.AppCommandError
    ) -> None:
        if isinstance(error, app_commands.CommandInvokeError):
            error = error.original  # type: ignore[assignment]
        if isinstance(error, CommandError):
            message = str(error)
        else:
            log.exception("Command failed", exc_info=error)
            message = "Something went wrong running that command."
        if interaction.response.is_done():
            await interaction.followup.send(message, ephemeral=True)
        else:
            await interaction.response.send_message(message, ephemeral=True)

    # ---- commands --------------------------------------------------------

    @app_commands.command(description="Play a song or playlist from a link, or search by name")
    @app_commands.describe(query="A link (YouTube, SoundCloud and more) or words to search for")
    @app_commands.guild_only()
    async def play(self, interaction: discord.Interaction, query: str) -> None:
        member = self._member(interaction)
        if member.voice is None or member.voice.channel is None:
            raise CommandError("Join a voice channel first.")
        channel = member.voice.channel
        voice = member.guild.voice_client
        if isinstance(voice, discord.VoiceClient) and voice.channel != channel and voice.is_playing():
            raise CommandError(f"I'm already playing in {voice.channel.mention}.")

        await interaction.response.defer(thinking=True)
        try:
            tracks = await find_tracks(query, member.id, self.config.max_playlist)
        except SongNotFound:
            raise CommandError(f"I couldn't find anything for `{discord.utils.escape_markdown(query)}`.")

        if voice is None:
            await channel.connect(self_deaf=True)
        elif voice.channel != channel:
            await voice.move_to(channel)  # type: ignore[union-attr]

        self.text_channels[member.guild.id] = interaction.channel_id or 0
        player = self._player(member.guild)
        added = player.queue.add_many(tracks)
        if added == 0:
            raise CommandError(f"The queue is full ({player.queue.max_size} songs).")
        player.notify_new_songs()

        if len(tracks) == 1:
            playing_now = player.queue.current is None and len(player.queue) == 1
            heading = "Starting" if playing_now else f"Added to the queue at position {len(player.queue)}"
            await interaction.followup.send(embed=self._track_embed(heading, tracks[0], None))
        else:
            skipped = len(tracks) - added
            note = f" ({skipped} didn't fit in the queue)" if skipped else ""
            await interaction.followup.send(f"Added **{added}** songs from the playlist{note}.")

    @app_commands.command(description="Skip the current song")
    @app_commands.guild_only()
    async def skip(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        current = player.queue.current
        if not player.skip() or current is None:
            raise CommandError("Nothing is playing.")
        await interaction.response.send_message(f"Skipped **{_title(current)}**.")

    @app_commands.command(description="Pause the music")
    @app_commands.guild_only()
    async def pause(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        voice = player.voice
        if voice is None or not voice.is_playing():
            raise CommandError("Nothing is playing.")
        voice.pause()
        await interaction.response.send_message("Paused. Use `/resume` to carry on.")

    @app_commands.command(description="Resume the music")
    @app_commands.guild_only()
    async def resume(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        voice = player.voice
        if voice is None or not voice.is_paused():
            raise CommandError("The music isn't paused.")
        voice.resume()
        await interaction.response.send_message("Resumed.")

    @app_commands.command(description="Stop the music, clear the queue and leave the voice channel")
    @app_commands.guild_only()
    async def stop(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        await player.shutdown()
        await interaction.response.send_message("Stopped, cleared the queue and left the voice channel.")

    @app_commands.command(name="nowplaying", description="Show the song that's playing")
    @app_commands.guild_only()
    async def now_playing(self, interaction: discord.Interaction) -> None:
        member = self._member(interaction)
        player = self.players.get(member.guild.id)
        if player is None or player.queue.current is None:
            raise CommandError("Nothing is playing.")
        await interaction.response.send_message(embed=self._track_embed("Now playing", player.queue.current, player))

    @app_commands.command(description="Show the queue")
    @app_commands.describe(page="Page number, 10 songs per page")
    @app_commands.guild_only()
    async def queue(self, interaction: discord.Interaction, page: app_commands.Range[int, 1] = 1) -> None:
        member = self._member(interaction)
        player = self.players.get(member.guild.id)
        if player is None or (player.queue.current is None and player.queue.is_empty()):
            raise CommandError("The queue is empty. Add a song with `/play`.")

        songs = player.queue.upcoming
        pages = max(1, -(-len(songs) // PAGE_SIZE))
        page = min(page, pages)
        start = (page - 1) * PAGE_SIZE
        lines = [
            f"`{i}.` {_link(t)} ({t.duration_text})"
            for i, t in enumerate(songs[start : start + PAGE_SIZE], start=start + 1)
        ]
        current = player.queue.current
        total = sum(t.duration or 0 for t in songs)
        embed = discord.Embed(title="Queue", colour=discord.Colour.blurple())
        if current:
            embed.add_field(name="Now playing", value=f"{_link(current)} ({current.duration_text})", inline=False)
        embed.add_field(name="Up next", value="\n".join(lines) or "Nothing yet.", inline=False)
        embed.set_footer(
            text=f"Page {page} of {pages} · {len(songs)} songs · {format_duration(total)} · loop {player.queue.loop.value}"
        )
        await interaction.response.send_message(embed=embed)

    @app_commands.command(description="Remove a song from the queue")
    @app_commands.describe(position="The song's number in /queue")
    @app_commands.guild_only()
    async def remove(self, interaction: discord.Interaction, position: app_commands.Range[int, 1]) -> None:
        player = self._require_same_channel(interaction)
        try:
            track = player.queue.remove(position)
        except IndexError:
            raise CommandError(f"There's no song at position {position}.")
        await interaction.response.send_message(f"Removed **{_title(track)}**.")

    @app_commands.command(description="Move a song to a different place in the queue")
    @app_commands.describe(source="The song's number in /queue", target="Where to put it")
    @app_commands.guild_only()
    async def move(
        self,
        interaction: discord.Interaction,
        source: app_commands.Range[int, 1],
        target: app_commands.Range[int, 1],
    ) -> None:
        player = self._require_same_channel(interaction)
        try:
            track = player.queue.move(source, target)
        except IndexError:
            raise CommandError(f"There's no song at position {source}.")
        new_position = player.queue.upcoming.index(track) + 1
        await interaction.response.send_message(f"Moved **{_title(track)}** to position {new_position}.")

    @app_commands.command(description="Shuffle the queue")
    @app_commands.guild_only()
    async def shuffle(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        if len(player.queue) < 2:
            raise CommandError("There need to be at least 2 songs in the queue to shuffle.")
        player.queue.shuffle()
        await interaction.response.send_message(f"Shuffled {len(player.queue)} songs.")

    @app_commands.command(description="Clear the queue but keep the current song playing")
    @app_commands.guild_only()
    async def clear(self, interaction: discord.Interaction) -> None:
        player = self._require_same_channel(interaction)
        count = player.queue.clear_upcoming()
        await interaction.response.send_message(f"Cleared {count} songs from the queue.")

    @app_commands.command(description="Repeat the current song, the whole queue, or nothing")
    @app_commands.describe(mode="What to repeat")
    @app_commands.choices(
        mode=[
            app_commands.Choice(name="Off", value=LoopMode.OFF.value),
            app_commands.Choice(name="Current song", value=LoopMode.TRACK.value),
            app_commands.Choice(name="Whole queue", value=LoopMode.QUEUE.value),
        ]
    )
    @app_commands.guild_only()
    async def loop(self, interaction: discord.Interaction, mode: app_commands.Choice[str]) -> None:
        player = self._require_same_channel(interaction)
        player.queue.loop = LoopMode(mode.value)
        await interaction.response.send_message(f"Loop set to **{mode.name.lower()}**.")

    @app_commands.command(description="Set the volume")
    @app_commands.describe(percent="0 to 150")
    @app_commands.guild_only()
    async def volume(self, interaction: discord.Interaction, percent: app_commands.Range[int, 0, 150]) -> None:
        player = self._require_same_channel(interaction)
        player.set_volume(percent / 100)
        await interaction.response.send_message(f"Volume set to {percent}%.")

    @app_commands.command(description="Leave the voice channel and clear the queue")
    @app_commands.guild_only()
    async def leave(self, interaction: discord.Interaction) -> None:
        member = self._member(interaction)
        player = self.players.get(member.guild.id)
        voice = member.guild.voice_client
        if voice is None:
            raise CommandError("I'm not in a voice channel.")
        if player is not None:
            await player.shutdown()
        else:
            await voice.disconnect(force=False)
        await interaction.response.send_message("Left the voice channel.")

    # ---- events ----------------------------------------------------------

    @commands.Cog.listener()
    async def on_voice_state_update(
        self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState
    ) -> None:
        guild = member.guild
        player = self.players.get(guild.id)

        # The bot was disconnected by someone else: clean up.
        if self.bot.user and member.id == self.bot.user.id and after.channel is None:
            if player is not None:
                await player.shutdown()
            return

        voice = guild.voice_client
        if player is None or voice is None or not isinstance(voice.channel, discord.VoiceChannel):
            return
        listeners = [m for m in voice.channel.members if not m.bot]
        timer = self._empty_timers.get(guild.id)
        if listeners:
            if timer:
                timer.cancel()
                self._empty_timers.pop(guild.id, None)
        elif timer is None:
            self._empty_timers[guild.id] = asyncio.create_task(self._leave_if_still_empty(guild))

    async def _leave_if_still_empty(self, guild: discord.Guild) -> None:
        try:
            await asyncio.sleep(EMPTY_CHANNEL_GRACE)
            voice = guild.voice_client
            player = self.players.get(guild.id)
            if player and voice and isinstance(voice.channel, discord.VoiceChannel):
                if not [m for m in voice.channel.members if not m.bot]:
                    await self._announce(guild.id, "Everyone left, so I stopped and left the voice channel.", None)
                    await player.shutdown()
        finally:
            self._empty_timers.pop(guild.id, None)

    async def cog_unload(self) -> None:
        for player in list(self.players.values()):
            await player.shutdown()
