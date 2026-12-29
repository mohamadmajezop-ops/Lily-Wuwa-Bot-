import os
import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
from dotenv import load_dotenv

load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
API_BASE = "https://api.resonance.rest"

intents = discord.Intents.default()
bot = commands.Bot(command_prefix="!", intents=intents)

async def api_get(path: str):
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(f"{API_BASE}{path}") as response:
            response.raise_for_status()
            return await response.json()

@bot.event
async def on_ready():
    try:
        synced = await bot.tree.sync()
        print(f"Lily is online as {bot.user}. Synced {len(synced)} commands.")
    except Exception as exc:
        print(f"Command sync failed: {exc}")

@bot.tree.command(name="ping", description="Check whether Lily is online")
async def ping(interaction: discord.Interaction):
    await interaction.response.send_message(
        f"🌸 Lily is online! Latency: {round(bot.latency * 1000)} ms",
        ephemeral=True
    )

@bot.tree.command(name="شخصيات", description="عرض قائمة شخصيات Wuthering Waves")
async def characters(interaction: discord.Interaction):
    await interaction.response.defer(ephemeral=True)
    try:
        data = await api_get("/characters")
        # API responses may evolve; handle common list wrappers safely.
        items = data if isinstance(data, list) else (
            data.get("data") or data.get("characters") or data.get("results") or []
        )
        if not items:
            await interaction.followup.send(
                "لم أتمكن من قراءة قائمة الشخصيات من مصدر البيانات حالياً.",
                ephemeral=True
            )
            return

        names = []
        for item in items[:25]:
            if isinstance(item, dict):
                name = item.get("name") or item.get("Name") or item.get("id")
                if name:
                    names.append(str(name))
        if not names:
            await interaction.followup.send("لم أجد أسماء شخصيات في استجابة المصدر.", ephemeral=True)
            return

        embed = discord.Embed(
            title="Wuthering Waves — Resonators",
            description="\n".join(f"• {name}" for name in names),
            color=discord.Color.from_rgb(160, 125, 220)
        )
        embed.set_footer(text="Lily • Character database preview")
        await interaction.followup.send(embed=embed, ephemeral=True)
    except Exception as exc:
        print(f"Character API error: {exc}")
        await interaction.followup.send(
            "تعذر الاتصال بقاعدة بيانات الشخصيات حالياً. سنعيد المحاولة لاحقاً.",
            ephemeral=True
        )

if not TOKEN:
    raise RuntimeError("DISCORD_TOKEN is missing. Copy .env.example to .env and add your bot token.")

bot.run(TOKEN)
