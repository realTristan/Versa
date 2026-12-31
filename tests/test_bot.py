"""Tests for the discord bot. These don't connect to Discord."""

import asyncio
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
from discord.ext import commands
from discord.ext.commands.view import StringView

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
        category = types.SimpleNamespace(
            name=core.CATEGORY_NAME, text_channels=[channel], channels=[channel]
        )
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

    async def test_full_category(self):
        ctx, channel = self.create_context(manage_webhooks=False)
        [category] = ctx.guild.categories
        category.text_channels = []
        category.channels = [channel] * core.MAX_CATEGORY_CHANNELS

        await core.Versa.key.callback(core.Versa(None), ctx)
        ctx.guild.create_text_channel.assert_not_called()
        self.assertIn("is full", ctx.send.call_args.args[0])

    async def test_two_keys_at_once_use_the_same_channel(self):
        ctx, channel = self.create_context(manage_webhooks=False)
        author, guild = ctx.author, ctx.guild
        [category] = guild.categories
        category.text_channels.clear()

        message = mock.AsyncMock(author=author, guild=guild, attachments=[])
        message.created_at = discord.utils.utcnow()
        message.edited_at = None

        async def create_channel(*args, **kwargs):
            await asyncio.sleep(0.01)
            category.text_channels.append(channel)
            return channel

        guild.id = 5
        guild.create_text_channel.side_effect = create_channel

        async with bot_main.VersaBot() as bot:
            await bot.setup_hook()
            key = bot.get_command("key")
            contexts = [
                commands.Context(message=message, bot=bot, view=StringView(""), command=key)
                for _ in range(2)
            ]
            await asyncio.gather(*[key.invoke(context) for context in contexts])

        guild.create_text_channel.assert_awaited_once()
        self.assertEqual(author.send.await_count, 2)

    def test_only_staff_can_create_a_lot_of_keys(self):
        staff, _ = self.create_context(manage_webhooks=True)
        self.assertIsNone(core.get_key_cooldown(staff))

        member, _ = self.create_context(manage_webhooks=False)
        self.assertEqual(core.get_key_cooldown(member).rate, core.MAX_KEYS)

    def test_cooldown_message(self):
        error = commands.CommandOnCooldown(mock.Mock(), 12.3, commands.BucketType.member)
        self.assertIn("13 seconds", bot_main.get_error_message(error))

        error = commands.CommandOnCooldown(mock.Mock(), 0.4, commands.BucketType.member)
        self.assertIn("1 second ", bot_main.get_error_message(error))

    async def test_closed_dms(self):
        ctx, channel = self.create_context(manage_webhooks=False)
        ctx.author.send.side_effect = discord.Forbidden(mock.Mock(status=403, reason=""), "")
        await core.Versa.key.callback(core.Versa(None), ctx)
        channel.send.assert_awaited_once()
        ctx.send.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
