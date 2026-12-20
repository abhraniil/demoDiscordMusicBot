<div align="center">

<img src="docs/banner.png" alt="TuneBot, a self-hosted music bot for Discord" width="100%">

# TuneBot

**A simple, self-hosted music bot for Discord.**
Type `/play`, and it joins your voice channel and starts the music.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![discord.py](https://img.shields.io/badge/discord.py-2.7-5865F2?logo=discord&logoColor=white)
![yt-dlp](https://img.shields.io/badge/powered%20by-yt--dlp-red)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

[Features](#-features) · [Commands](#-commands) · [Quick start](#-quick-start) · [Settings](#%EF%B8%8F-settings) · [Troubleshooting](#-troubleshooting)

</div>

---

## ✨ Features

- **Play almost anything.** Paste a YouTube or SoundCloud link, a playlist link, or just type a song name. Links from the [other sites yt-dlp supports](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) work too.
- **A queue for every server.** Each server has its own queue, volume and loop setting.
- **Full queue control.** See it, move songs, remove them, shuffle or clear it.
- **Loop.** Repeat one song or the whole queue.
- **Tidy by default.** TuneBot leaves the voice channel when nothing has played for 5 minutes, or a minute after everyone else leaves.
- **Fair.** Only people in TuneBot's voice channel can skip, pause or change the queue.
- **Up to date with Discord.** It runs on discord.py 2.7, which supports the voice encryption Discord now requires for every bot.

## 🎧 Commands

Type `/` in any text channel to see them all. Discord fills in the options for you.

### Playing music

| Command | What it does | Example |
|---|---|---|
| `/play <song>` | Plays a link or playlist, or searches for the words you type. Joins your voice channel if needed, and adds to the queue if something is already playing | `/play lofi hip hop` |
| `/pause` | Pauses the current song | |
| `/resume` | Carries on from where you paused | |
| `/skip` | Skips to the next song | |
| `/stop` | Stops the music, clears the queue and leaves the voice channel | |
| `/nowplaying` | Shows the current song, who asked for it, the loop mode and the volume | |

### Managing the queue

| Command | What it does | Example |
|---|---|---|
| `/queue [page]` | Shows what's coming up, 10 songs per page, with the total length | `/queue 2` |
| `/remove <position>` | Removes a song, using its number from `/queue` | `/remove 3` |
| `/move <from> <to>` | Moves a song to another place in the queue | `/move 5 1` |
| `/shuffle` | Shuffles the queue | |
| `/clear` | Empties the queue but keeps the current song playing | |

### Settings while playing

| Command | What it does | Example |
|---|---|---|
| `/loop <mode>` | Choose **Off**, **Current song** or **Whole queue** | `/loop Whole queue` |
| `/volume <0–150>` | Sets the volume for everyone in the channel | `/volume 80` |
| `/leave` | Leaves the voice channel and clears the queue | |

> **Tip:** Join a voice channel before you use `/play`. TuneBot follows you in.

## 🚀 Quick start

TuneBot is self-hosted: you run your own copy of the bot. Setup takes about 10 minutes.

### 1. Create the bot on Discord

1. Open the [Discord Developer Portal](https://discord.com/developers/applications) and click **New Application**. Give it a name, such as *TuneBot*.
2. Go to **Bot**, click **Reset Token** and copy the token. Keep it secret: anyone with it can control your bot.
3. Go to **OAuth2 → URL Generator**:
   - Under **Scopes**, tick `bot` and `applications.commands`.
   - Under **Bot Permissions**, tick **Connect**, **Speak**, **Send Messages** and **Embed Links**.
4. Open the URL it generates and add the bot to your server.

TuneBot doesn't need any privileged intents.

Optional: on the **Bot** page, upload [`docs/avatar.png`](docs/avatar.png) as the bot's profile picture.

### 2. Get the code and add your token

```bash
git clone https://github.com/abhraniil/tunebot.git
cd tunebot
cp .env.example .env      # Windows: copy .env.example .env
```

Open `.env` and paste your token after `DISCORD_TOKEN=`.

### 3. Start it

Pick **one** of these two options.

<details open>
<summary><b>Option A: Docker (easiest)</b></summary>

The image already includes FFmpeg, Opus and Deno, so you don't need to install anything else.

```bash
docker build -t tunebot .
docker run -d --name tunebot --env-file .env --restart unless-stopped tunebot
```

See the logs with `docker logs -f tunebot`, and stop it with `docker stop tunebot`.

</details>

<details>
<summary><b>Option B: Run with Python</b></summary>

Install these first:

| You need | Why | Windows | macOS | Debian / Ubuntu |
|---|---|---|---|---|
| Python 3.11+ | Runs the bot | [python.org](https://www.python.org/downloads/) | `brew install python` | `sudo apt install python3 python3-venv` |
| FFmpeg | Decodes the audio | `winget install Gyan.FFmpeg` | `brew install ffmpeg` | `sudo apt install ffmpeg` |
| Opus | Encodes audio for Discord | Included with discord.py | `brew install opus` | `sudo apt install libopus0` |
| Deno | Needed by yt-dlp for YouTube | `winget install DenoLand.Deno` | `brew install deno` | see [deno.com](https://deno.com) |

Then run:

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m bot
```

</details>

When the log shows `TuneBot logged in as ...`, type `/play` in your server. 🎉

> **Commands not showing up?** Put your server's ID in `DEV_GUILD_ID` in `.env` and restart. Commands then appear in that server straight away. To copy the ID, turn on Developer Mode in Discord, then right-click your server.

## ⚙️ Settings

All settings live in `.env`. [`.env.example`](.env.example) lists them with comments.

| Setting | Default | What it does |
|---|---|---|
| `DISCORD_TOKEN` | *(required)* | Your bot's token |
| `DEV_GUILD_ID` | *(empty)* | A server ID where commands register instantly. Leave it empty to register them in every server |
| `IDLE_TIMEOUT_SECONDS` | `300` | How long TuneBot waits with nothing to play before it leaves |
| `DEFAULT_VOLUME_PERCENT` | `50` | Starting volume in each server (0–150) |
| `MAX_PLAYLIST_SONGS` | `100` | The most songs taken from one playlist link (1–500) |

## 🛠 Troubleshooting

| Problem | Fix |
|---|---|
| Slash commands don't appear | Set `DEV_GUILD_ID` (see above), or wait a while for them to register in every server. Check that you invited the bot with the `applications.commands` scope |
| It joins the channel but plays nothing | Check that FFmpeg is installed and on your `PATH`, and that the bot has the **Speak** permission |
| YouTube songs fail but others play | YouTube changes often. Update yt-dlp with `pip install -U "yt-dlp[default]"`, or rebuild the Docker image. Also check that Deno is installed |
| It can't join voice channels | Run `python -m discord --version`. The list should include `davey`, which is needed for Discord's voice encryption. If it's missing, run `pip install -U "discord.py[voice]"` |
| `DISCORD_TOKEN is not set` | Create `.env` from `.env.example` and add your token |

## 🧑‍💻 For developers

<details>
<summary>Project layout and tests</summary>

```
bot/
├── __main__.py      # starts the bot and registers slash commands
├── config.py        # reads settings from .env
└── music/
    ├── cog.py       # slash commands and voice channel events
    ├── player.py    # one player per server: plays the queue, leaves when idle
    ├── queue.py     # queue logic: loop modes, move, remove, shuffle
    └── source.py    # finds songs with yt-dlp and streams them through FFmpeg
tests/               # pytest: queue, player loop (with a fake voice client), helpers
docs/                # banner and avatar images (SVG sources included)
```

Run the tests:

```bash
pip install -r requirements-dev.txt
python -m pytest
```

</details>
