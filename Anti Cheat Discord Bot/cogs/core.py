import base64
import secrets
import string

import discord
from discord.ext import commands
from discord.utils import get

CATEGORY_NAME = "versa anti cheat"
ROLE_NAME = "Versa"

EMBED_TITLE = "Versa Anti Cheat"
EMBED_COLOR = 16711758

WEBHOOK_ID_CHARACTERS = string.ascii_uppercase + string.digits
WEBHOOK_ID_LENGTH = 3

# Discord's error code for a channel that can't have any more webhooks
TOO_MANY_WEBHOOKS = 30007

# Discord doesn't allow more channels than this in a category
MAX_CATEGORY_CHANNELS = 50

# How many keys a normal member can create
MAX_KEYS = 3
MAX_KEYS_SECONDS = 60


# HELPERS
# ///////////////////////////////////////////////////////////////
def find_channel(channels, user_id: int):
    """
    Discord changes the name of new channels and users can rename themselves, so
    the user's id is kept in the channel topic to find the channel again.
    """
    for channel in channels:
        if channel.topic and channel.topic.endswith(f"({user_id})"):
            return channel

    return None


def create_vac_key(webhook_url: str):
    """A VAC key is the base64 encoded webhook url"""
    return base64.b64encode(webhook_url.encode("ascii")).decode("ascii")


def get_key_cooldown(ctx: commands.Context):
    """Staff don't have a limit, because they create the keys for a whole tournament"""
    if ctx.author.guild_permissions.manage_webhooks:
        return None

    return commands.Cooldown(MAX_KEYS, MAX_KEYS_SECONDS)


def create_webhook_name():
    characters = [secrets.choice(WEBHOOK_ID_CHARACTERS) for _ in range(WEBHOOK_ID_LENGTH)]
    webhook_id = "".join(characters)

    return f"Versa-{webhook_id}"


# EMBEDS
# ///////////////////////////////////////////////////////////////
def create_embed(author: discord.Member, title: str):
    embed = discord.Embed(
        title=title,
        color=EMBED_COLOR,
        timestamp=discord.utils.utcnow(),
    )
    embed.set_footer(icon_url=author.display_avatar.url, text=str(author))

    return embed


def create_channel_embed(author, channel, webhook: discord.Webhook, vac_key: str):
    created_at = discord.utils.utcnow().strftime("%A %d %B %Y")

    embed = create_embed(author, EMBED_TITLE)
    embed.add_field(name="Webhook Name", value=webhook.name)
    embed.add_field(name="Webhook Created", value=created_at)
    embed.add_field(name="Webhook Channel", value=f"#{channel.name}")
    embed.add_field(name="Webhook URL", value=webhook.url)
    embed.add_field(name="VAC Key", value=vac_key)

    return embed


def create_user_embed(author, webhook: discord.Webhook, vac_key: str):
    embed = create_embed(author, f"{EMBED_TITLE} [{webhook.name}]")
    embed.add_field(name="VAC Key", value=vac_key)

    return embed


# SERVER SETUP
# ///////////////////////////////////////////////////////////////
async def get_role(guild: discord.Guild):
    role = get(guild.roles, name=ROLE_NAME)

    if role is None:
        role = await guild.create_role(name=ROLE_NAME)

    return role


async def get_category(guild: discord.Guild):
    """Get the category, or create a new one that only the Versa role can see"""
    category = get(guild.categories, name=CATEGORY_NAME)

    if category is not None:
        return category

    role = await get_role(guild)
    hidden = discord.PermissionOverwrite(send_messages=False, read_messages=False)
    visible = discord.PermissionOverwrite(send_messages=True, read_messages=True)
    manage = discord.PermissionOverwrite(
        send_messages=True,
        read_messages=True,
        manage_webhooks=True,
    )

    overwrites = {
        guild.default_role: hidden,
        role: visible,
        guild.me: manage,
    }
    return await guild.create_category(CATEGORY_NAME, overwrites=overwrites)


async def get_channel(guild: discord.Guild, user: discord.Member):
    """Get the user's channel, or create a new one. Returns None if the category is full"""
    category = await get_category(guild)
    channel = find_channel(category.text_channels, user.id)

    if channel is not None:
        return channel

    if len(category.channels) >= MAX_CATEGORY_CHANNELS:
        return None

    topic = f"Anti cheat logs of {user} ({user.id})"
    return await guild.create_text_channel(str(user), category=category, topic=topic)


# COMMANDS
# ///////////////////////////////////////////////////////////////
class Versa(commands.Cog):
    def __init__(self, client):
        self.client = client

    async def get_key_owner(self, ctx: commands.Context, member: str):
        """Staff can create a key for someone else"""
        is_staff = ctx.author.guild_permissions.manage_webhooks

        if member and is_staff:
            return await commands.MemberConverter().convert(ctx, member)

        return ctx.author

    async def create_webhook(self, ctx: commands.Context, channel):
        """Returns None if the channel can't have any more webhooks"""
        try:
            return await channel.create_webhook(name=create_webhook_name())
        except discord.HTTPException as err:
            if err.code != TOO_MANY_WEBHOOKS:
                raise

        await ctx.send(f"#{channel.name} has too many webhooks, delete the old ones first")
        return None

    # Only one at a time, or else two of them could both create the same channel
    @commands.command()
    @commands.guild_only()
    @commands.dynamic_cooldown(get_key_cooldown, commands.BucketType.member)
    @commands.max_concurrency(1, commands.BucketType.guild, wait=True)
    async def key(self, ctx: commands.Context, *, member: str = ""):
        """Create a vac key"""
        user = await self.get_key_owner(ctx, member)
        channel = await get_channel(ctx.guild, user)

        if channel is None:
            await ctx.send(f'The "{CATEGORY_NAME}" category is full, delete the old channels first')
            return

        webhook = await self.create_webhook(ctx, channel)

        if webhook is None:
            return

        vac_key = create_vac_key(webhook.url)
        await channel.send(embed=create_channel_embed(ctx.author, channel, webhook, vac_key))

        try:
            await user.send(embed=create_user_embed(ctx.author, webhook, vac_key))
        except discord.Forbidden:
            await ctx.send(f"I could not send a DM to {user}. The VAC key is in #{channel.name}")


async def setup(client):
    await client.add_cog(Versa(client))
