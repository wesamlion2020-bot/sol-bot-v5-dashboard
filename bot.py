import os, json, asyncio, time
from pathlib import Path
import discord
from discord.ext import commands
from aiohttp import web, ClientSession

TOKEN=os.getenv("DISCORD_TOKEN","")
PREFIX=os.getenv("PREFIX","!")
DASHBOARD_API_URL=os.getenv("DASHBOARD_API_URL","http://localhost:5000").rstrip("/")
BOT_API_KEY=os.getenv("BOT_API_KEY","")
CONFIG_FILE=Path(os.getenv("BOT_CONFIG_FILE","bot_config.json"))
DEFAULT={"embeds":True,"embed_color":"#D4AF37","embed_title":"SOL SYSTEM","embed_footer":"SOL SYSTEM • V4 PRO","timestamp":True,
"commands":{},"prefix":"!","custom_commands":[],"auto_responses":[],"automod":{"anti_spam":False,"anti_links":False,"anti_invites":False,"anti_raid":False},
"welcome":{"enabled":False,"channel_id":0,"message":"Welcome {user} to {server}!"},
"logs":{"enabled":False,"channel_id":0},"tickets":{"enabled":False},"leveling":{"enabled":False},"economy":{"enabled":False},
"temp_voice":{"enabled":False},"permissions":{}}
def load_config():
    try: return {**DEFAULT,**json.loads(CONFIG_FILE.read_text())}
    except: return DEFAULT.copy()
config=load_config()
intents=discord.Intents.default(); intents.message_content=True; intents.members=True
def current_prefix(_bot, message):
    return str(config.get("prefix", PREFIX))
bot=commands.Bot(command_prefix=current_prefix,intents=intents,help_command=None)

async def refresh_config():
    global config
    while not bot.is_closed():
        try:
            async with ClientSession() as s:
                async with s.get(DASHBOARD_API_URL+"/api/bot/config",headers={"X-BOT-KEY":BOT_API_KEY},timeout=10) as r:
                    if r.status==200:
                        config=await r.json(); CONFIG_FILE.write_text(json.dumps(config,indent=2))
        except Exception as e: print("Config sync:",e)
        await asyncio.sleep(15)

def embed(title,desc="",color=None):
    c=config; col=color or c.get("embed_color","#D4AF37")
    try: value=int(str(col).replace("#",""),16)
    except: value=0xD4AF37
    e=discord.Embed(title=title or c.get("embed_title","SOL SYSTEM"),description=desc,color=value)
    if c.get("timestamp",True): e.timestamp=discord.utils.utcnow()
    if c.get("embed_footer"): e.set_footer(text=c["embed_footer"])
    return e

@bot.check
async def command_enabled(ctx):
    return config.get("commands",{}).get(ctx.command.qualified_name,{}).get("enabled",True)

@bot.event
async def on_ready():
    print(f"Logged in as {bot.user} | SOL SYSTEM V5 PRO")
    if not getattr(bot, "config_task", None) or bot.config_task.done():
        bot.config_task = asyncio.create_task(refresh_config())

@bot.event
async def on_member_join(member):
    w=config.get("welcome",{})
    if w.get("enabled") and w.get("channel_id"):
        ch=member.guild.get_channel(int(w["channel_id"]))
        if ch:
            await ch.send(embed=embed("Welcome!",w.get("message","Welcome {user}!").replace("{user}",member.mention).replace("{server}",member.guild.name)))

spam_cache={}

@bot.event
async def on_message(message):
    if message.author.bot: return
    a=config.get("automod",{})
    if a.get("anti_spam"):
        now=time.monotonic(); key=(message.guild.id if message.guild else 0,message.author.id)
        history=spam_cache.setdefault(key,[])
        history[:]=[t for t in history if now-t < 7]
        history.append(now)
        if len(history)>=6:
            try: await message.delete()
            except discord.Forbidden: pass
            try: await message.channel.send(embed=embed("AutoMod","Please slow down."),delete_after=5)
            except discord.HTTPException: pass
            return
    if a.get("anti_links") and ("http://" in message.content or "https://" in message.content):
        await message.delete(); await message.channel.send(embed=embed("AutoMod","Links are not allowed."),delete_after=5); return
    if a.get("anti_invites") and "discord.gg/" in message.content.lower():
        await message.delete(); await message.channel.send(embed=embed("AutoMod","Discord invites are not allowed."),delete_after=5); return
    # Dashboard-designed automatic replies (case-insensitive).
    if message.guild and message.content and not message.content.startswith(str(config.get("prefix", PREFIX))):
        content=message.content.strip().casefold()
        for rule in config.get("auto_responses", []):
            if not rule.get("enabled", True): continue
            trigger=str(rule.get("trigger", "")).strip()
            if not trigger: continue
            matched = content == trigger.casefold() if rule.get("match", "contains") == "exact" else trigger.casefold() in content
            if matched:
                reply=str(rule.get("response", ""))[:1800]
                reply=reply.replace("{user}", message.author.mention).replace("{server}", message.guild.name)
                if reply:
                    await message.channel.send(reply)
                break
    # Dashboard-defined commands (prefix + trigger). Moderation actions require
    # both the invoking member's permission and the bot's corresponding permission.
    prefix=str(config.get("prefix",PREFIX))
    if message.guild and message.content.startswith(prefix):
        parts=message.content[len(prefix):].strip().split(maxsplit=1)
        if parts:
            trigger=parts[0]
            custom=next((x for x in config.get("custom_commands",[]) if x.get("enabled",True) and x.get("trigger")==trigger),None)
            if custom:
                action=custom.get("action","reply")
                reason=(custom.get("response") or "Custom command used.").strip()
                if action=="reply":
                    await message.channel.send(reason or "Command executed.")
                else:
                    target=None
                    if message.mentions: target=message.mentions[0]
                    elif len(parts)>1:
                        raw=parts[1].split()[0].strip('<@!>')
                        if raw.isdigit(): target=message.guild.get_member(int(raw))
                    if target is None:
                        await message.channel.send(f"Usage: {prefix}{trigger} @member")
                        return
                    try:
                        if action=="ban":
                            if not message.author.guild_permissions.ban_members or not message.guild.me.guild_permissions.ban_members:
                                await message.channel.send("You or the bot are missing Ban Members permission."); return
                            await target.ban(reason=reason); await message.channel.send(f"Banned {target.mention}.")
                        elif action=="kick":
                            if not message.author.guild_permissions.kick_members or not message.guild.me.guild_permissions.kick_members:
                                await message.channel.send("You or the bot are missing Kick Members permission."); return
                            await target.kick(reason=reason); await message.channel.send(f"Kicked {target.mention}.")
                        elif action=="timeout":
                            if not message.author.guild_permissions.moderate_members or not message.guild.me.guild_permissions.moderate_members:
                                await message.channel.send("You or the bot are missing Moderate Members permission."); return
                            from datetime import timedelta
                            await target.timeout(discord.utils.utcnow()+timedelta(minutes=10),reason=reason); await message.channel.send(f"Timed out {target.mention} for 10 minutes.")
                        elif action=="warn":
                            if not message.author.guild_permissions.manage_messages:
                                await message.channel.send("You need Manage Messages permission."); return
                            data=read_warnings(); key=f"{message.guild.id}:{target.id}"; data.setdefault(key,[]).append({"moderator":message.author.id,"reason":reason,"at":discord.utils.utcnow().isoformat()}); write_warnings(data)
                            await message.channel.send(f"Warned {target.mention}: {reason}")
                    except discord.Forbidden:
                        await message.channel.send("Discord denied that action. Check bot role position and permissions.")
                    except discord.HTTPException:
                        await message.channel.send("Discord could not complete that action.")
                return
    await bot.process_commands(message)

@bot.command()
async def help(ctx):
    e=embed("SOL SYSTEM • Commands","**Moderation**: ban, kick, warn, warnings, clear\n**Utility**: ping, serverinfo, userinfo\n**Community**: rank, daily, balance, ticket\n**Games**: coinflip, 8ball")
    await ctx.send(embed=e)

@bot.command()
async def ping(ctx): await ctx.send(embed=embed("Pong!",f"Latency: {round(bot.latency*1000)} ms"))

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member:discord.Member, *, reason="No reason provided"):
    await member.ban(reason=reason); await ctx.send(embed=embed("Member banned",f"{member}\nReason: {reason}"))

@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member:discord.Member, *, reason="No reason provided"):
    await member.kick(reason=reason); await ctx.send(embed=embed("Member kicked",f"{member}\nReason: {reason}"))

@bot.command()
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount:int=10):
    deleted=await ctx.channel.purge(limit=max(1,min(amount,100)))
    await ctx.send(embed=embed("Messages cleared",f"Deleted {len(deleted)} messages."),delete_after=5)


@bot.command()
@commands.has_permissions(moderate_members=True)
async def timeout(ctx, member:discord.Member, minutes:int=10, *, reason="No reason provided"):
    minutes=max(1,min(minutes,10080))
    await member.timeout(discord.utils.utcnow()+__import__('datetime').timedelta(minutes=minutes),reason=reason)
    await ctx.send(embed=embed("Member timed out",f"{member} for {minutes} minutes.\nReason: {reason}"))

_warn_store=Path(os.getenv("WARNINGS_FILE","warnings.json"))
def read_warnings():
    try: return json.loads(_warn_store.read_text())
    except (OSError,ValueError): return {}
def write_warnings(data):
    tmp=_warn_store.with_suffix('.tmp'); tmp.write_text(json.dumps(data,indent=2)); tmp.replace(_warn_store)

@bot.command()
@commands.has_permissions(manage_messages=True)
async def warn(ctx, member:discord.Member, *, reason="No reason provided"):
    data=read_warnings(); key=f"{ctx.guild.id}:{member.id}"; data.setdefault(key,[]).append({"moderator":ctx.author.id,"reason":reason,"at":discord.utils.utcnow().isoformat()}); write_warnings(data)
    await ctx.send(embed=embed("Warning issued",f"{member.mention} has been warned.\nReason: {reason}"))

@bot.command()
@commands.has_permissions(manage_messages=True)
async def warnings(ctx, member:discord.Member):
    entries=read_warnings().get(f"{ctx.guild.id}:{member.id}",[])
    desc="\n".join(f"{i+1}. {x['reason']}" for i,x in enumerate(entries[-10:])) or "No warnings found."
    await ctx.send(embed=embed(f"Warnings • {member}",desc))

@bot.command()
async def serverinfo(ctx):
    g=ctx.guild; e=embed(g.name,f"Members: {g.member_count}\nChannels: {len(g.channels)}\nRoles: {len(g.roles)}")
    if g.icon: e.set_thumbnail(url=g.icon.url)
    await ctx.send(embed=e)

@bot.command()
async def userinfo(ctx, member:discord.Member=None):
    m=member or ctx.author; e=embed(str(m),f"ID: {m.id}\nJoined: {m.joined_at}\nCreated: {m.created_at}")
    e.set_thumbnail(url=m.display_avatar.url); await ctx.send(embed=e)

@bot.command()
async def coinflip(ctx):
    import random
    await ctx.send(embed=embed("Coin Flip",random.choice(["🪙 Heads!","🪙 Tails!"])))

@bot.command()
async def eightball(ctx, *, question="Will I win?"):
    import random
    await ctx.send(embed=embed("Magic 8-Ball",f"**{question}**\n"+random.choice(["Yes!","Definitely.","Ask again later.","Probably not.","No."])))

@bot.command()
@commands.has_permissions(manage_channels=True)
async def ticket(ctx):
    ch=await ctx.guild.create_text_channel(f"ticket-{ctx.author.name}",overwrites={ctx.guild.default_role:discord.PermissionOverwrite(view_channel=False),ctx.author:discord.PermissionOverwrite(view_channel=True,send_messages=True),ctx.guild.me:discord.PermissionOverwrite(view_channel=True)})
    await ch.send(embed=embed("Support Ticket",f"{ctx.author.mention}, staff will assist you here."))
    await ctx.send(embed=embed("Ticket created",ch.mention))

@bot.event
async def on_command_error(ctx,error):
    if isinstance(error,commands.CommandNotFound): return
    await ctx.send(embed=embed("Command Error",str(error)))

async def api_health(request):
    return web.json_response({"ok":True,"bot":str(bot.user) if bot.user else None,"guilds":len(bot.guilds)})
async def run_api():
    app=web.Application(); app.router.add_get("/health",api_health)
    runner=web.AppRunner(app); await runner.setup()
    site=web.TCPSite(runner,"0.0.0.0",int(os.getenv("BOT_API_PORT","8081"))); await site.start()

async def main():
    if not TOKEN: raise RuntimeError("Set DISCORD_TOKEN in environment.")
    await run_api()
    await bot.start(TOKEN)
asyncio.run(main())
