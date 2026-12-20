# demoDiscordMusicBot

A small Discord bot that joins your voice channel and plays audio from a YouTube link or search, with a simple queue. Written in Python with discord.py, youtube_dl and FFmpeg.

> **Status: old demo, not maintained.** It was written for discord.py 1.x. discord.py 2.x requires intents and drops `pass_context`, and youtube_dl is no longer updated, so it needs changes (for example switching to yt-dlp) to run today.

## Commands

The prefix is `.`

| Command | Aliases | What it does |
|---|---|---|
| `.join` | | Joins your voice channel |
| `.leave` | | Leaves the voice channel |
| `.play <url or search>` | `.p`, `.song` | Joins your channel if needed, clears the queue and plays the song |
| `.add <url or search>` | `.a`, `.add_to_queue` | Adds a song to the queue |
| `.pause` | `.pa`, `.pau` | Pauses playback |
| `.resume` | `.r`, `.res` | Resumes playback |
| `.stop` | `.s` | Stops playback |

## Run it

1. Install Python 3 and [FFmpeg](https://ffmpeg.org/) (FFmpeg must be on your `PATH`).
2. Install the libraries:
   ```bash
   pip install "discord.py[voice]<2" youtube_dl
   ```
3. Create a bot in the [Discord Developer Portal](https://discord.com/developers/applications), invite it to your server, and copy its token.
4. Put the token in place of the `"token-"` placeholder in the last line of `test-bot.py`. Don't commit the real token.
5. Start it:
   ```bash
   python test-bot.py
   ```
