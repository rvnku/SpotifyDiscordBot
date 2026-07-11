from disnake import FFmpegPCMAudio, Intents, Member
from flask import Flask, redirect, request
from spotipy.oauth2 import SpotifyOAuth
from subprocess import DEVNULL, Popen
from disnake.ext.commands import Bot, Context, guild_only
from threading import Thread
import dotenv, os, asyncio


dotenv.load_dotenv()


token = os.getenv('TOKEN', '')
client_id = os.getenv('CLIENT_ID')
client_secret = os.getenv('CLIENT_SECRET')
redirect_uri = 'http://127.0.0.1:8080/auth/callback'
scope = 'streaming user-read-email user-read-private'


bot = Bot('!', intents=Intents.all())
app = Flask(__name__)
states = {}
players = {}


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

@bot.command()
async def link(ctx: Context):
    await ctx.reply(f'http://127.0.0.1:8080/auth/login?user_id={ctx.author.id}')

@bot.command()
@guild_only()
async def play(ctx: Context):
    assert ctx.guild and isinstance(ctx.author, Member)
    if not (access_token := states.get(str(ctx.author.id), None)):
        return await ctx.reply('Unauthorized. Run !link command to authorize')
    if not (voice := (ctx.author.voice and ctx.author.voice.channel)):
        return await ctx.reply('You are not in the voice channel')
    player = await voice.connect()

    fifo_path = '/tmp/spotify_pipe_' + str(ctx.guild.id)
    if os.path.exists(fifo_path):
        os.unlink(fifo_path)
    os.mkfifo(fifo_path)

    cmd = [
        'librespot',
        '-n', 'Renmei',
        '-k', access_token,
        '-B', 'pipe',
        '-d', fifo_path,
        '-b', '320',
    ]
    process = await asyncio.to_thread(Popen, cmd, stdout=DEVNULL, stderr=DEVNULL)

    if process.poll() is not None:
        await ctx.reply('Error when starting librespot')
        if os.path.exists(fifo_path):
            os.unlink(fifo_path)
        return
    try:
        source = FFmpegPCMAudio(
            fifo_path,
            before_options='-re -f s16le -ar 44100 -ac 2',
        )
    except Exception as exc:
        await ctx.reply(f'FFmpeg error: {exc}')
        process.terminate()
        if os.path.exists(fifo_path):
            os.unlink(fifo_path)
        return
    player.play(source, after=lambda e: print(f'Playback finished due exception: {e}' if e else None))
    players[ctx.guild.id] = {
        'process': process,
        'player': player,
        'fifo_path': fifo_path
    }

    await ctx.reply('Select Renmei device to play music')


if __name__ == '__main__':
    thread = Thread(target=lambda: app.run(port=8080), daemon=True)
    thread.start()
    bot.run(token)
