from disnake import ApplicationCommandInteraction, ClientException, FFmpegPCMAudio, Intents, Member, VoiceClient
from disnake.ext.commands import InteractionBot, guild_only
from flask import Flask, redirect, request
from spotipy.oauth2 import SpotifyOAuth
from subprocess import DEVNULL, Popen
from threading import Thread
from typing import Optional
import dotenv, os, asyncio, logging


dotenv.load_dotenv()
logger = logging.getLogger(__name__)
bot = InteractionBot(intents=Intents.all())
app = Flask(__name__)
states = {}
players = {}


if not (token := os.getenv('TOKEN')):
    logger.error('The token must be specified in the environment')
    exit(1)
if not (client_id := os.getenv('CLIENT_ID')):
    logger.error('The client id must be specified in the environment')
    exit(1)
if not (client_secret := os.getenv('CLIENT_SECRET')):
    logger.error('The client secret must be specified in the environment')
    exit(1)
host = os.getenv('HOST', '127.0.0.1')
port = int(os.getenv('PORT', 8080))
cert = os.getenv('CERT', None)
url = f'http{'s' if cert else ''}://{host}:{port}'
redirect_uri = f'{url}/auth/callback'
login_uri = f'{url}/auth/login'
scope = 'streaming'


@app.route('/auth/login')
def auth():
    if not (user_id := request.args.get('user_id')):
        return 'Missing user_id', 400
    oauth = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope=scope,
        username=user_id,
        state=user_id
    )
    states[user_id] = oauth
    return redirect(oauth.get_authorize_url(user_id))

@app.route('/auth/callback')
def callback():
    if not (code := request.args.get('code')):
        return 'No code provided', 400
    if not (state := request.args.get('state')):
        return 'No state provided', 400
    if not (oauth := states.pop(state, None)):
        return 'Invalid state', 400

    try:
        access_token = oauth.get_access_token(code, as_dict=False)
    except Exception as exc:
        return f'Token exchange failed: {exc}', 400
    if not access_token:
        return 'Invalid code', 400
    states[state] = access_token

    return 'Device registered sucessfully'


@bot.listen()
async def on_ready():
    print('Bot is started')

@bot.slash_command()
async def link(inter: ApplicationCommandInteraction):
    user_id = inter.author.id
    await inter.send(f'{login_uri}?{user_id=}', ephemeral=True)

@bot.slash_command()
@guild_only()
async def play(inter: ApplicationCommandInteraction):
    assert inter.guild and isinstance(inter.author, Member)
    if not (access_token := states.get(str(inter.author.id), None)):
        if not (access_token := SpotifyOAuth(
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=redirect_uri,
            scope=scope,
            username=str(inter.author.id)
        ).get_access_token(as_dict=False)):
            return await inter.send('Unauthorized. Run !link command to authorize', ephemeral=True)
    if not (voice := (inter.author.voice and inter.author.voice.channel)):
        return await inter.send('You are not in the voice channel', ephemeral=True)
    if existing := players.get(inter.guild_id, None):
        if existing['user_id'] == inter.author.id:
            existing['process'].terminate()
        else:
            return await inter.send('The player is already busy now', ephemeral=True)

    await inter.response.defer()

    if isinstance(player := inter.guild.voice_client, VoiceClient):
        if voice != player.channel:
            if client := voice.guild.get_member(bot.user.id):
                await client.move_to(voice)
    else:
        if player:
            await player.disconnect(force=True)
        player = await voice.connect()

    path = '/tmp/spotify_pipe_' + str(inter.author.id)
    if os.path.exists(path):
        os.unlink(path)
    os.mkfifo(path)

    process = await asyncio.to_thread(Popen, [
        'librespot',
        '-n', bot.user.display_name,
        '-k', access_token,
        '-B', 'pipe',
        '-d', path,
        '-b', '320',
    ], stdout=DEVNULL, stderr=DEVNULL)
    players[inter.guild_id] = {
        'user_id': inter.author.id,
        'process': process,
        'path': path
    }

    try:
        source = FFmpegPCMAudio(path, before_options='-re -f s16le -ar 44100 -ac 2')
    except ClientException as exc:
        logger.error(f'FFmpeg error: {exc}')
        await inter.send('An error occurred during streaming')
        del players[inter.guild_id]
        process.terminate()
        if os.path.exists(path):
            os.unlink(path)
        await player.disconnect(force=True)
        return

    def after_callback(exc: Optional[Exception], guild_id: Optional[int]):
        if exc:
            logger.error(f'Playback finished due exception: {exc}')
            if player := players.pop(guild_id, None):
                if (process := player['process']).poll() is None:
                    process.terminate()
                if os.path.exists(path := player['path']):
                    os.unlink(path)
                if guild := bot.get_guild(guild_id or 0):
                    if voice := guild.voice_client:
                        asyncio.run_coroutine_threadsafe(voice.disconnect(force=True), bot.loop)

    player.play(source, after=lambda exc: after_callback(exc, inter.guild_id))
    await inter.send(f'Select {bot.user.display_name} device to play music')


def start_flask():
    if cert and os.path.isdir(cert):
        app.run(host=host, port=port, ssl_context=os.listdir(cert))
    else:
        app.run(host=host, port=port)

if __name__ == '__main__':
    thread = Thread(target=start_flask, daemon=True)
    thread.start()
    bot.run(token)
