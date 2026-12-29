import os
import json
import time
import logging
import unicodedata
from typing import Any

import aiohttp
import discord
from discord.ext import commands
from discord import app_commands

logging.basicConfig(level=logging.INFO, format='%(asctime)s %(levelname)s %(name)s: %(message)s')
log = logging.getLogger('lily')
TOKEN = os.getenv('DISCORD_TOKEN', '').strip()
DATA_URLS = [
    'https://raw.githubusercontent.com/WuwaMetric/WuwaMetric-Data/main/en-us/character/index.json',
    'https://cdn.jsdelivr.net/gh/WuwaMetric/WuwaMetric-Data@main/en-us/character/index.json',
]
HELLO = '馃尭 兀賴賱丕賸! 兀賳丕 賱賷賱賷貙 噩丕賴夭丞 賱賲爻丕毓丿鬲賰 賮賷 亘賳丕亍 卮禺氐賷丕鬲賰 賵鬲丨爻賷賳 賮乇賯賰 賮賷 Wuthering Waves. 賵賱丕 鬲賳爻賻... 兀賳丕 兀賮囟賱 賲賳 亘賵鬲 賰丕乇賱賵鬲丕! 馃槈鉁�'

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

_cache: list[dict[str, Any]] = []
_cache_at = 0.0


def clean_text(value: Any, default: str = '睾賷乇 賲毓乇賵賮') -> str:
    if value is None:
        return default
    if isinstance(value, dict):
        for key in ('name', 'value', 'en', 'title'):
            if key in value:
                return clean_text(value[key], default)
        return default
    if isinstance(value, list):
        return clean_text(value[0], default) if value else default
    return str(value)


def normalize_characters(payload: Any) -> list[dict[str, Any]]:
    rows = payload if isinstance(payload, list) else payload.get('characters', payload.get('data', payload)) if isinstance(payload, dict) else []
    if isinstance(rows, dict):
        rows = [dict(v, key=k) if isinstance(v, dict) else {'key': k, 'name': v} for k, v in rows.items()]
    result = []
    if not isinstance(rows, list):
        return result
    for item in rows:
        if not isinstance(item, dict):
            continue
        name = clean_text(item.get('name') or item.get('title') or item.get('displayName') or item.get('key'), '')
        if not name:
            continue
        element = item.get('element') or item.get('attribute') or item.get('type')
        weapon = item.get('weapon') or item.get('weaponType')
        rarity = item.get('rarity') or item.get('star')
        icon = item.get('icon') or item.get('image') or item.get('portrait') or item.get('avatar')
        if isinstance(icon, dict):
            icon = icon.get('url') or icon.get('src')
        result.append({'name': name, 'element': clean_text(element), 'weapon': clean_text(weapon),
                       'rarity': clean_text(rarity), 'icon': icon if isinstance(icon, str) else None})
    result.sort(key=lambda x: x['name'].casefold())
    return result


async def get_characters(force: bool = False) -> list[dict[str, Any]]:
    global _cache, _cache_at
    if _cache and not force and time.time() - _cache_at < 1800:
        return _cache
    timeout = aiohttp.ClientTimeout(total=18)
    headers = {'User-Agent': 'Lily-Wuwa-Discord-Bot/1.0'}
    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        last_error = None
        for url in DATA_URLS:
            try:
                async with session.get(url) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type=None)
                    parsed = normalize_characters(payload)
                    if not parsed:
                        raise ValueError('The character data format was empty or unexpected')
                    _cache, _cache_at = parsed, time.time()
                    return _cache
            except Exception as exc:
                last_error = exc
                log.warning('Character source failed (%s): %s', url, exc)
        raise RuntimeError(f'Could not load character data: {last_error}')


class CharacterSelect(discord.ui.Select):
    def __init__(self, characters: list[dict[str, Any]], page: int):
        start = page * 25
        options = [discord.SelectOption(label=c['name'][:100], description=f"{c['element']} 鈥� {c['weapon']}"[:100], value=str(start+i))
                   for i, c in enumerate(characters[start:start+25])]
        super().__init__(placeholder='丕禺鬲乇 卮禺氐賷丞 賱毓乇囟 賲毓賱賵賲丕鬲賴丕', min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        view: CharacterView = self.view  # type: ignore
        char = view.characters[int(self.values[0])]
        embed = discord.Embed(title=f"馃尭 {char['name']}", description='賲毓賱賵賲丕鬲 兀爻丕爻賷丞 賲賳 賯丕毓丿丞 丕賱亘賷丕賳丕鬲 丕賱賲鬲丕丨丞.')
        embed.add_field(name='丕賱毓賳氐乇', value=char['element'], inline=True)
        embed.add_field(name='丕賱爻賱丕丨', value=char['weapon'], inline=True)
        embed.add_field(name='丕賱賳丿乇丞', value=char['rarity'], inline=True)
        if char.get('icon', '').startswith('http'):
            embed.set_thumbnail(url=char['icon'])
        embed.set_footer(text='Lily 鈥� 賲毓賱賵賲丕鬲 丕賱卮禺氐賷丞 賮賯胤貙 賵賱賷爻鬲 鬲賵氐賷丞 亘賳丕亍 亘毓丿')
        await interaction.response.send_message(embed=embed, ephemeral=True)


class CharacterView(discord.ui.View):
    def __init__(self, characters: list[dict[str, Any]], page: int = 0):
        super().__init__(timeout=180)
        self.characters, self.page = characters, page
        self.add_item(CharacterSelect(characters, page))
        self.previous.disabled = page <= 0
        self.next.disabled = (page + 1) * 25 >= len(characters)

    @discord.ui.button(label='丕賱爻丕亘賯', style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(view=CharacterView(self.characters, self.page - 1))

    @discord.ui.button(label='丕賱鬲丕賱賷', style=discord.ButtonStyle.primary)
    async def next(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(view=CharacterView(self.characters, self.page + 1))


@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        log.info('Lily is online as %s. Synced %s commands.', bot.user, len(synced))
    except Exception:
        log.exception('Could not sync slash commands')


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return
    content = unicodedata.normalize('NFKC', message.content).casefold()
    if '賱賷賱賷' in content or 'lily' in content:
        await message.reply(HELLO, mention_author=False)
    await bot.process_commands(message)


@bot.tree.command(name='ping', description='丕賱鬲兀賰丿 賲賳 兀賳 賱賷賱賷 鬲毓賲賱')
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(f'馃尭 兀賴賱丕賸! 兀賳丕 賱賷賱賷貙 噩丕賴夭丞 賱賱賲爻丕毓丿丞. Pong: {round(bot.latency * 1000)} ms')


@bot.tree.command(name='卮禺氐賷丕鬲', description='毓乇囟 丕賱卮禺氐賷丕鬲 丕賱賲鬲丕丨丞 賮賷 Wuthering Waves')
async def characters(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    try:
        chars = await get_characters()
        if not chars:
            await interaction.followup.send('賱賲 兀噩丿 卮禺氐賷丕鬲 賮賷 賲氐丿乇 丕賱亘賷丕賳丕鬲 丨丕賱賷丕賸.')
            return
        pages = (len(chars) + 24) // 25
        embed = discord.Embed(title='馃尭 賲賰鬲亘丞 卮禺氐賷丕鬲 Wuthering Waves',
                              description=f'賵噩丿鬲 **{len(chars)}** 卮禺氐賷丞. 丕禺鬲乇 卮禺氐賷丞 賲賳 丕賱賯丕卅賲丞 兀丿賳丕賴.\n丕賱氐賮丨丞 1 賲賳 {pages}.',
                              color=discord.Color.from_rgb(235, 160, 205))
        embed.set_footer(text='Lily 鈥� 丕賱亘賷丕賳丕鬲 丕賱兀爻丕爻賷丞 賮賯胤貨 鬲賵氐賷丕鬲 丕賱亘賳丕亍 爻鬲囟丕賮 賱丕丨賯丕賸 亘毓丿 乇亘胤 賲氐丕丿乇 賲賵孬賵賯丞')
        await interaction.followup.send(embed=embed, view=CharacterView(chars))
    except Exception as exc:
        log.exception('Character command failed: %s', exc)
        await interaction.followup.send('鬲毓匕乇 鬲丨賲賷賱 亘賷丕賳丕鬲 丕賱卮禺氐賷丕鬲 丨丕賱賷丕賸. 噩乇賾亘 賲乇丞 兀禺乇賶 亘毓丿 賯賱賷賱.')


@bot.tree.command(name='鬲丨丿賷孬_丕賱亘賷丕賳丕鬲', description='鬲丨丿賷孬 賯丕卅賲丞 丕賱卮禺氐賷丕鬲 賲賳 賲氐丿乇 丕賱亘賷丕賳丕鬲')
async def update_data(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True, ephemeral=True)
    try:
        chars = await get_characters(force=True)
        await interaction.followup.send(f'馃尭 鬲賲 鬲丨丿賷孬 丕賱亘賷丕賳丕鬲 亘賳噩丕丨! 毓丿丿 丕賱卮禺氐賷丕鬲: **{len(chars)}**.')
    except Exception:
        log.exception('Manual data refresh failed')
        await interaction.followup.send('賱賲 兀鬲賲賰賳 賲賳 鬲丨丿賷孬 丕賱亘賷丕賳丕鬲 丕賱丌賳貨 爻兀丨丕賵賱 賲噩丿丿丕賸 賱丕丨賯丕賸.')


if __name__ == '__main__':
    if not TOKEN:
        raise RuntimeError('DISCORD_TOKEN is missing. Add it in your host environment variables.')
    bot.run(TOKEN)