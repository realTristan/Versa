"""Tests for the discord bot. These don't connect to Discord."""

import base64
import importlib.util
import os
import sys
import types
import unittest
from unittest import mock

sys.dont_write_bytecode = True
REPOSITORY_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOT_DIR = os.path.join(REPOSITORY_DIR, "Anti Cheat Discord Bot")
sys.path.append(BOT_DIR)

import discord

from cogs import core

# The program also has a main.py, so load this one with a different name
spec = importlib.util.spec_from_file_location("bot_main", os.path.join(BOT_DIR, "main.py"))
bot_main = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bot_main)


class BotTests(unittest.IsolatedAsyncioTestCase):
    async def test_loads_the_key_command(self):
        async with bot_main.VersaBot() as bot:
            await bot.setup_hook()
            self.assertIsNotNone(bot.get_command("key"))

    def test_requires_a_token(self):
        with (
            mock.patch.dict(os.environ, {"DISCORD_TOKEN": ""}),
            mock.patch.object(bot_main, "load_dotenv"),
        ):
            with self.assertRaises(SystemExit):
                bot_main.main()

    def test_find_channel(self):
        channels = [
            types.SimpleNamespace(topic=None),
            types.SimpleNamespace(topic="Anti cheat logs of me (12)"),
        ]
        self.assertIs(core.find_channel(channels, 12), channels[1])
        self.assertIsNone(core.find_channel(channels, 2))

    def create_context(self, manage_webhooks):
        channel = mock.AsyncMock(topic="logs (1)")
        channel.name = "me"
        channel.create_webhook.return_value = types.SimpleNamespace(
            name="Versa-ABC", url="https://discord.com/api/webhooks/1/a"
        )
        category = types.SimpleNamespace(name=core.CATEGORY_NAME, text_channels=[channel])
        author = mock.AsyncMock(spec=discord.Member, id=1)
        author.guild_permissions = discord.Permissions(manage_webhooks=manage_webhooks)
        author.display_avatar = types.SimpleNamespace(url="https://example.com/a.png")
        ctx = mock.AsyncMock(author=author, guild=mock.AsyncMock(categories=[category]))
        return ctx, channel

    async def test_key_reuses_the_channel(self):
        ctx, channel = self.create_context(manage_webhooks=False)
        await core.Versa.key.callback(core.Versa(None), ctx, member="@someone")
        ctx.guild.create_text_channel.assert_not_called()
        embed = ctx.author.send.call_args.kwargs["embed"]
        self.assertEqual(
            base64.b64decode(embed.fields[0].value), b"https://discord.com/api/webhooks/1/a"
        )

    async def test_closed_dms(self):
        ctx, channel = self.create_context(manage_webhooks=False)
        ctx.author.send.side_effect = discord.Forbidden(mock.Mock(status=403, reason=""), "")
        await core.Versa.key.callback(core.Versa(None), ctx)
        channel.send.assert_awaited_once()
        ctx.send.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
