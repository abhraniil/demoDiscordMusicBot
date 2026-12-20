FROM python:3.13-slim

LABEL org.opencontainers.image.title="TuneBot" \
      org.opencontainers.image.description="A self-hosted Discord music bot" \
      org.opencontainers.image.source="https://github.com/abhraniil/tunebot"

# FFmpeg decodes the audio, libopus encodes it for Discord, and Deno runs the JavaScript YouTube needs (via yt-dlp-ejs).
RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg libopus0 ca-certificates \
    && rm -rf /var/lib/apt/lists/*
COPY --from=denoland/deno:bin /deno /usr/local/bin/deno

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY bot ./bot
RUN useradd --create-home bot
USER bot

# yt-dlp changes often to keep up with YouTube; rebuild the image (or run `pip install -U yt-dlp`) when playback breaks.
CMD ["python", "-m", "bot"]
