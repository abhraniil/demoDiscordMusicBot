# demoDiscordMusicBot

A Discord music bot with slash commands. It joins your voice channel and plays songs and playlists from YouTube, SoundCloud and the other sites [yt-dlp](https://github.com/yt-dlp/yt-dlp) supports, with a queue per server.

Built on discord.py 2.7, which supports Discord's DAVE voice encryption. Discord has required DAVE for every bot in voice channels since March 2026, so older versions can no longer play.

## Commands

| Command | What it does |
|---|---|
| `/play <query>` | Plays a link, a playlist link, or the first search result for your words. Joins your voice channel if needed |
| `/pause`, `/resume` | Pauses and resumes |
| `/skip` | Skips the current song |
| `/stop` | Stops, clears the queue and leaves |
| `/nowplaying` | Shows the current song, who asked for it, the loop mode and the volume |
| `/queue [page]` | Shows the queue, 10 songs per page, with the total length |
| `/remove <position>` | Removes a song from the queue |
| `/move <source> <target>` | Moves a song to another place in the queue |
| `/shuffle` | Shuffles the queue |
| `/clear` | Clears the queue but keeps the current song playing |
| `/loop <off, current song, whole queue>` | Sets what repeats |
| `/volume <0-150>` | Sets the volume |
| `/leave` | Leaves the voice channel |

Only people in the bot's voice channel can control playback. The bot also leaves by itself when:

- nothing has played for 5 minutes (`IDLE_TIMEOUT_SECONDS`), or
- everyone else has left the voice channel for a minute.

## Set up the bot on Discord

1. Create an application at the [Discord Developer Portal](https://discord.com/developers/applications).
2. Under **Bot**, click **Reset Token** and copy the token.
3. Under **OAuth2 → URL Generator**, tick the `bot` and `applications.commands` scopes, then the **Connect**, **Speak**, **Send Messages** and **Embed Links** permissions. Open the generated URL to add the bot to your server.

No privileged intents are needed.

## Run it

### With Docker (easiest)

The image includes FFmpeg, Opus and Deno.

```bash
cp .env.example .env          # then put your token in .env
docker build -t music-bot .
docker run -d --name music-bot --env-file .env --restart unless-stopped music-bot
```

### Without Docker

You need:

- **Python 3.11 or newer**: yt-dlp requires it.
- **FFmpeg** on your `PATH`. Windows: `winget install Gyan.FFmpeg`. macOS: `brew install ffmpeg`. Debian/Ubuntu: `sudo apt install ffmpeg`.
- **Opus**, on Linux only: `sudo apt install libopus0`. On Windows, discord.py includes it.
- **Deno**, which yt-dlp uses for YouTube. Windows: `winget install DenoLand.Deno`. macOS: `brew install deno`. Linux: see [deno.com](https://deno.com).

Then:

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env           # Windows: copy .env.example .env; then add your token
python -m bot
```

To check the voice setup, run `python -m discord --version`. It should list `davey`.

## Settings

All settings are read from `.env` (see [`.env.example`](.env.example)).

| Variable | Default | Meaning |
|---|---|---|
| `DISCORD_TOKEN` | required | Your bot token |
| `DEV_GUILD_ID` | empty | A server ID where slash commands register instantly. Leave empty to register them for all servers |
| `IDLE_TIMEOUT_SECONDS` | `300` | How long to wait with nothing to play before leaving |
| `DEFAULT_VOLUME_PERCENT` | `50` | Starting volume for each server |
| `MAX_PLAYLIST_SONGS` | `100` | The most songs taken from one playlist link |

## When YouTube stops working

YouTube changes often, and yt-dlp releases fixes quickly. Update it with `pip install -U "yt-dlp[default]"`, or rebuild the Docker image.

## Project layout

```
bot/
├── __main__.py      # starts the bot, registers slash commands
├── config.py        # reads .env
└── music/
    ├── cog.py       # slash commands and voice channel events
    ├── player.py    # one player per server: plays the queue, leaves when idle
    ├── queue.py     # queue logic: loop modes, move, remove, shuffle
    └── source.py    # yt-dlp search and FFmpeg audio
tests/               # pytest: queue, player loop (with a fake voice client), source helpers
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```
