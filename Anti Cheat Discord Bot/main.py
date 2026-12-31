import math
import os
import sys

import discord
from discord.ext import commands
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
COGS_DIR = os.path.join(BASE_DIR, "cogs")
ENV_FILE = os.path.join(BASE_DIR, ".env")

COMMAND_PREFIX = "="
STATUS = "=key / =key @user"


def create_intents():
    """
    The members and message content intents also have to be
    enabled for the bot on the Discord developer portal.
    """
    return discord.Intents(
        messages=True,
        guilds=True,
        members=True,
        message_content=True,
    )


def get_error_message(error):
    """The message for an error that was caused by the user, or None if it's a bug"""
    if isinstance(error, commands.NoPrivateMessage):
        return "This command only works in a server"

    if isinstance(error, commands.MemberNotFound):
        return "I could not find that user"

    if isinstance(error, commands.CommandOnCooldown):
        seconds = math.ceil(error.retry_after)
        unit = "second" if seconds == 1 else "seconds"

        return f"Wait {seconds} {unit} before you create another key"

    original_error = getattr(error, "original", None)
    if isinstance(original_error, discord.Forbidden):
        return "I need the Manage Roles, Manage Channels and Manage Webhooks permissions"

    return None


class VersaBot(commands.Bot):
    def __init__(self):
        super().__init__(
            command_prefix=COMMAND_PREFIX,
            intents=create_intents(),
            help_command=None,
        )

    async def setup_hook(self):
        """Load the cogs"""
        for filename in sorted(os.listdir(COGS_DIR)):
            name, extension = os.path.splitext(filename)

            if extension == ".py":
                await self.load_extension(f"cogs.{name}")
                print(f"Loaded: cog.{name}")

    async def on_ready(self):
        print(f"Launched: {self.user.name} // {self.user.id}")
        await self.change_presence(activity=discord.Game(name=STATUS))

    async def on_command_error(self, ctx, error):
        if isinstance(error, commands.CommandNotFound):
            return

        message = get_error_message(error)
        if message is None:
            raise error

        await ctx.send(message)


def main():
    load_dotenv(ENV_FILE)
    token = os.getenv("DISCORD_TOKEN")

    if not token:
        sys.exit("DISCORD_TOKEN is not set. Copy .env.example to .env and add your bot's token")

    VersaBot().run(token)


if __name__ == "__main__":
    main()
