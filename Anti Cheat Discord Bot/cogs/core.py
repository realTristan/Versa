import base64, secrets, string
import discord
from discord.ext import commands
from discord.utils import get

CATEGORY_NAME = 'versa anti cheat'
EMBED_COLOR = 16711758

# // Discord changes the name of new channels and users can rename themselves, so
# // the user's id is kept in the channel topic to find the channel again
def find_channel(channels, user_id: int):
    return next((c for c in channels if c.topic and c.topic.endswith(f'({user_id})')), None)

# // A VAC key is the base64 encoded webhook url
def create_vac_key(webhook_url: str):
    return base64.b64encode(webhook_url.encode('ascii')).decode('ascii')

class Versa(commands.Cog):
    def __init__(self, client):
        self.client = client

    # // Function to send vac embed to channel
    async def send_channel_embed(self, ctx: commands.Context, channel, webhook: discord.Webhook, vac_key: str):
        embed = discord.Embed(title="Versa Anti Cheat", color=EMBED_COLOR, timestamp=discord.utils.utcnow())
        embed.add_field(name="Webhook Name", value=str(webhook.name))
        embed.add_field(name="Webhook Created", value=discord.utils.utcnow().strftime('%A %d %B %Y'))
        embed.add_field(name="Webhook Channel", value=f"#{channel.name}")
        embed.add_field(name="Webhook URL", value=str(webhook.url))
        embed.add_field(name="VAC Key", value=vac_key)
        embed.set_footer(icon_url=ctx.author.display_avatar.url, text=str(ctx.author))
        await channel.send(embed=embed)

    # // Function to send vac embed to user
    async def send_user_embed(self, ctx: commands.Context, user: discord.Member, webhook: discord.Webhook, vac_key: str):
        embed = discord.Embed(title=f"Versa Anti Cheat [{webhook.name}]", url='https://www.mediafire.com/file/75oymy90sydmipy/Versa_Anti_Cheat.zip/file', color=EMBED_COLOR, timestamp=discord.utils.utcnow())
        embed.add_field(name="VAC Key", value=vac_key)
        embed.set_footer(icon_url=ctx.author.display_avatar.url, text=str(ctx.author))
        await user.send(embed=embed)

    # // Get the category, or create a new one that only the Versa role can see
    async def get_category(self, guild: discord.Guild):
        category = get(guild.categories, name=CATEGORY_NAME)
        if category:
            return category
        role = get(guild.roles, name='Versa') or await guild.create_role(name='Versa')
        return await guild.create_category(CATEGORY_NAME, overwrites={
            guild.default_role: discord.PermissionOverwrite(send_messages=False, read_messages=False),
            role: discord.PermissionOverwrite(send_messages=True, read_messages=True),
            guild.me: discord.PermissionOverwrite(send_messages=True, read_messages=True, manage_webhooks=True)
        })

    # // Function to get a vac key. Staff can create a key for someone else
    @commands.command()
    @commands.guild_only()
    async def key(self, ctx: commands.Context, *, member: str = ''):
        user = ctx.author
        if member and ctx.author.guild_permissions.manage_webhooks:
            user = await commands.MemberConverter().convert(ctx, member)

        # // Get Channel / Create new and create a new webhook
        category = await self.get_category(ctx.guild)
        channel = find_channel(category.text_channels, user.id)
        if not channel:
            channel = await ctx.guild.create_text_channel(str(user), category=category, topic=f'Anti cheat logs of {user} ({user.id})')
        webhook_id = ''.join(secrets.choice(string.ascii_uppercase + string.digits) for _ in range(3))
        try:
            webhook = await channel.create_webhook(name=f"Versa-{webhook_id}")
        except discord.HTTPException as err:
            if err.code != 30007:  # // The channel has the most webhooks that Discord allows
                raise
            return await ctx.send(f'#{channel.name} has too many webhooks, delete the old ones first')

        # // Create the vac key and send the embed to the channel
        vac_key = create_vac_key(webhook.url)
        await self.send_channel_embed(ctx, channel, webhook, vac_key)
        try:
            await self.send_user_embed(ctx, user, webhook, vac_key)
        except discord.Forbidden:
            await ctx.send(f'I could not send a DM to {user}. The VAC key is in #{channel.name}')


async def setup(client):
    await client.add_cog(Versa(client))
