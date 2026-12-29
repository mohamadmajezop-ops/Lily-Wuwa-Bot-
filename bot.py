import os
import time
import logging
import unicodedata
from typing import Any

import aiohttp
import discord
from discord.ext import commands

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("lily")

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()

# WuwaMetric mirrors the Encore.moe v2 data API.
DATA_URLS = [
    "https://raw.githubusercontent.com/WuwaMetric/WuwaMetric-Data/main/en-us/character/index.json",
    "https://cdn.jsdelivr.net/gh/WuwaMetric/WuwaMetric-Data@main/en-us/character/index.json",
]

HELLO = (
    "🌸 أهلاً! أنا ليلي، جاهزة لمساعدتك في بناء شخصياتك "
    "وتحسين فرقك في Wuthering Waves.\n"
    "ولا تنسَ... أنا أفضل من بوت كارلوتا! 😉✨"
)

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

_cache: list[dict[str, Any]] = []
_cache_at = 0.0


def clean_text(value: Any, default: str = "غير معروف") -> str:
    if value is None:
        return default
    if isinstance(value, dict):
        for key in ("name", "value", "en", "title"):
            if key in value:
                return clean_text(value[key], default)
        return default
    if isinstance(value, list):
        return clean_text(value[0], default) if value else default
    return str(value)


def normalize_characters(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = payload.get("characters", payload.get("data", payload))
    else:
        rows = []

    if isinstance(rows, dict):
        rows = [
            dict(value, key=key) if isinstance(value, dict)
            else {"key": key, "name": value}
            for key, value in rows.items()
        ]

    if not isinstance(rows, list):
        return []

    result = []
    for item in rows:
        if not isinstance(item, dict):
            continue

        name = clean_text(
            item.get("name")
            or item.get("title")
            or item.get("displayName")
            or item.get("key"),
            "",
        )
        if not name:
            continue

        icon = (
            item.get("icon")
            or item.get("image")
            or item.get("portrait")
            or item.get("avatar")
            or item.get("iconUrl")
        )
        if isinstance(icon, dict):
            icon = icon.get("url") or icon.get("src")

        result.append({
            "name": name,
            "element": clean_text(
                item.get("element") or item.get("attribute") or item.get("type")
            ),
            "weapon": clean_text(item.get("weapon") or item.get("weaponType")),
            "rarity": clean_text(item.get("rarity") or item.get("star")),
            "icon": icon if isinstance(icon, str) else None,
        })

    result.sort(key=lambda character: character["name"].casefold())
    return result


async def get_characters(force: bool = False) -> list[dict[str, Any]]:
    global _cache, _cache_at

    if _cache and not force and time.time() - _cache_at < 1800:
        return _cache

    timeout = aiohttp.ClientTimeout(total=20)
    headers = {"User-Agent": "Lily-Wuwa-Discord-Bot/1.1"}
    last_error = None

    async with aiohttp.ClientSession(timeout=timeout, headers=headers) as session:
        for url in DATA_URLS:
            try:
                async with session.get(url) as response:
                    response.raise_for_status()
                    payload = await response.json(content_type=None)
                    parsed = normalize_characters(payload)
                    if not parsed:
                        raise ValueError("Character data was empty or had an unknown format")
                    _cache = parsed
                    _cache_at = time.time()
                    log.info("Loaded %s characters from %s", len(parsed), url)
                    return _cache
            except Exception as exc:
                last_error = exc
                log.warning("Character source failed (%s): %s", url, exc)

    raise RuntimeError(f"Could not load character data: {last_error}")


class CharacterSelect(discord.ui.Select):
    def __init__(self, characters: list[dict[str, Any]], page: int):
        start = page * 25
        page_items = characters[start:start + 25]
        options = [
            discord.SelectOption(
                label=character["name"][:100],
                description=f'{character["element"]} • {character["weapon"]}'[:100],
                value=str(start + index),
            )
            for index, character in enumerate(page_items)
        ]
        super().__init__(
            placeholder="اختر شخصية لعرض معلوماتها",
            min_values=1,
            max_values=1,
            options=options,
        )

    async def callback(self, interaction: discord.Interaction):
        view: CharacterView = self.view  # type: ignore
        character = view.characters[int(self.values[0])]

        embed = discord.Embed(
            title=f'🌸 {character["name"]}',
            description="معلومات أساسية من قاعدة البيانات المتاحة.",
            color=discord.Color.from_rgb(235, 160, 205),
        )
        embed.add_field(name="العنصر", value=character["element"], inline=True)
        embed.add_field(name="السلاح", value=character["weapon"], inline=True)
        embed.add_field(name="الندرة", value=character["rarity"], inline=True)

        icon = character.get("icon")
        if icon and icon.startswith(("https://", "http://")):
            embed.set_thumbnail(url=icon)

        embed.set_footer(
            text="Lily • معلومات أساسية فقط، وليست توصية بناء"
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


class CharacterView(discord.ui.View):
    def __init__(self, characters: list[dict[str, Any]], page: int = 0):
        super().__init__(timeout=180)
        self.characters = characters
        self.page = page
        self.add_item(CharacterSelect(characters, page))
        self.previous.disabled = page <= 0
        self.next.disabled = (page + 1) * 25 >= len(characters)

    @discord.ui.button(label="السابق", style=discord.ButtonStyle.secondary)
    async def previous(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.edit_message(
            view=CharacterView(self.characters, self.page - 1)
        )

    @discord.ui.button(label="التالي", style=discord.ButtonStyle.primary)
    async def next(
        self, interaction: discord.Interaction, button: discord.ui.Button
    ):
        await interaction.response.edit_message(
            view=CharacterView(self.characters, self.page + 1)
        )


@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        log.info("Lily is online as %s. Synced %s commands.", bot.user, len(synced))
    except Exception:
        log.exception("Could not sync slash commands")


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    content = unicodedata.normalize("NFKC", message.content).casefold()
    if "ليلي" in content or "lily" in content:
        await message.reply(HELLO, mention_author=False)

    await bot.process_commands(message)


@bot.tree.command(name="ping", description="التأكد من أن ليلي تعمل")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        f"🌸 أهلاً! أنا ليلي، جاهزة للمساعدة. Pong: {round(bot.latency * 1000)} ms"
    )


@bot.tree.command(name="شخصيات", description="عرض الشخصيات المتاحة في Wuthering Waves")
async def characters(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True)
    try:
        chars = await get_characters()
        pages = (len(chars) + 24) // 25
        embed = discord.Embed(
            title="🌸 مكتبة شخصيات Wuthering Waves",
            description=(
                f"وجدت **{len(chars)}** شخصية. اختر شخصية من القائمة أدناه.\n"
                f"الصفحة 1 من {pages}."
            ),
            color=discord.Color.from_rgb(235, 160, 205),
        )
        embed.set_footer(
            text="المعلومات الأساسية فقط؛ توصيات الأسلحة والإيكوهات ستضاف لاحقاً."
        )
        await interaction.followup.send(embed=embed, view=CharacterView(chars))
    except Exception as exc:
        log.exception("Character command failed: %s", exc)
        await interaction.followup.send(
            "تعذر تحميل بيانات الشخصيات حالياً. جرّب مرة أخرى بعد قليل."
        )


@bot.tree.command(name="تحديث_البيانات", description="تحديث قائمة الشخصيات من مصدر البيانات")
async def update_data(interaction: discord.Interaction):
    await interaction.response.defer(thinking=True, ephemeral=True)
    try:
        chars = await get_characters(force=True)
        await interaction.followup.send(
            f"🌸 تم تحديث البيانات بنجاح! عدد الشخصيات: **{len(chars)}**."
        )
    except Exception:
        log.exception("Manual data refresh failed")
        await interaction.followup.send(
            "لم أتمكن من تحديث البيانات الآن. سأحاول مجدداً لاحقاً."
        )


if __name__ == "__main__":
    if not TOKEN:
        raise RuntimeError(
            "DISCORD_TOKEN is missing. Add it in your host environment variables."
        )
    bot.run(TOKEN)
