"""TuneBot. Start it with: python -m bot"""

from __future__ import annotations

import logging
import sys

import discord
from discord.ext import commands

from .config import Config, ConfigError
from .music.cog import Music

log = logging.getLogger("tunebot")


class MusicBot(commands.Bot):
    def __init__(self, config: Config) -> None:
        intents = discord.Intents.default()  # slash commands don't need the message content intent
        super().__init__(command_prefix=commands.when_mentioned, intents=intents, help_command=None)
        self.config = config

    async def setup_hook(self) -> None:
        await self.add_cog(Music(self, self.config))
        if self.config.dev_guild_id:
            # Copying to one server makes new commands show up there straight away.
            guild = discord.Object(id=self.config.dev_guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            log.info("Synced %d commands to server %s", len(synced), self.config.dev_guild_id)
        else:
            synced = await self.tree.sync()
            log.info("Synced %d commands globally", len(synced))

    async def on_ready(self) -> None:
        log.info("TuneBot logged in as %s in %d servers", self.user, len(self.guilds))
        await self.change_presence(activity=discord.Activity(type=discord.ActivityType.listening, name="/play"))


def main() -> int:
    discord.utils.setup_logging(level=logging.INFO)
    try:
        config = Config.from_env()
    except ConfigError as error:
        log.error("%s", error)
        return 1
    MusicBot(config).run(config.token, log_handler=None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
