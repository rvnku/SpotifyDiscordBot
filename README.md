# SpotifyDiscordBot
Discord bot for playing music from the user's Spotify client

## Specificity
With this bot, you can play music in the voice channel only by linking your Spotify account, and control playback directly using your favorite Spotify player.

## Features
- Link Spotify account via `/link`
- Play music from Spotify via `/play`
- Persisted authentication via cached tokens (no need to re-login after restart)

## Requirements
- Python 3.10+
- FFmpeg (installed and in PATH)
- [librespot](https://github.com/librespot-org/librespot) — download or build
- A Spotify Premium account ⚠️
- A public IP or a domain (if hosting remotely) for OAuth callback

## Installing
1. Clone this repository to your server with public IP or your home device
> ```sh
> git clone https://github.com/rvnku/SpotifyDiscordBot.git
> ```
2. Create a [Discord bot](https://discord.com/developers/applications/) and specify its `TOKEN` in `.env`
3. Create a [Spotify application](https://developer.spotify.com/) and specify its `CLIENT_ID` and `CLIENT_SECRET` in `.env`
4. If you are going to use the bot on the server, add the fields `HOST`, `PORT` and `CERT` (path to the certificate directory) to `.env`
5. Set Redirect URI in Spotify Dashboard to `https://HOST:PORT/auth/callback` or `http://127.0.0.1:PORT/auth/callback`
6. Install the requirements via `pip` or `uv` package manager
> ```sh
> pip install -r requirements.txt
> # or
> uv pip install -r requirements.txt
> ```
7. Run with `python main.py`

### Example of `.env` file
```
TOKEN=your_discord_bot_token
CLIENT_ID=your_spotify_client_id
CLIENT_SECRET=your_spotify_client_secret
HOST=123.123.123.123  # optional
PORT=443              # optional
CERT=/path/to/cert    # optional
```

## Using
Invite the bot to your Discord guild and run `/link` to link the Spotify account and after `/play` to play music from Spotify in voice channel

## License
MIT
