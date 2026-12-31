from discord.ext import commands
from dotenv import load_dotenv
import discord, os, sys

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# // Bot Permissions. The members and message content intents also have to be
# // enabled for the bot on the Discord developer portal
intents = discord.Intents(
    messages=True,
    guilds=True,
    members=True,
    message_content=True
)

class VersaBot(commands.Bot):
    # // Load cogs
    async def setup_hook(self):
        for filename in sorted(os.listdir(os.path.join(BASE_DIR, 'cogs'))):
            if filename.endswith('.py'):
                await self.load_extension(f'cogs.{filename[:-3]}')
                print(f'Loaded: cog.{filename[:-3]}')

    # // On Bot Ready
    async def on_ready(self):
        print(f'Launched: {self.user.name} // {self.user.id}')
        await self.change_presence(activity=discord.Game(name="=key / =key @user"))

    # // Command Errors
    async def on_command_error(self, ctx, error):
        if isinstance(error, (commands.CommandNotFound, commands.MissingPermissions)):
            return
        if isinstance(error, commands.NoPrivateMessage):
            return await ctx.send('This command only works in a server')
        if isinstance(error, commands.MemberNotFound):
            return await ctx.send('I could not find that user')
        if isinstance(error, commands.CommandInvokeError) and isinstance(error.original, discord.Forbidden):
            return await ctx.send('I need the Manage Roles, Manage Channels and Manage Webhooks permissions')
        raise error

def main():
    load_dotenv(os.path.join(BASE_DIR, '.env'))
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        sys.exit('DISCORD_TOKEN is not set. Copy .env.example to .env and add the token of your bot')
    VersaBot(command_prefix='=', intents=intents, help_command=None).run(token)

if __name__ == '__main__':
    main()
