from collections import OrderedDict
import io
import os
from threading import Thread
import discord
from discord.ext import commands
from flask import Flask

# --- 1. 防休眠網頁設定 ---
app = Flask('')

@app.route('/')
def home():
  return 'Multi-Server Image Backup Bot is alive!'

def run():
  app.run(host='0.0.0.0', port=8080)

def keep_alive():
  t = Thread(target=run)
  t.start()

# --- 2. 機器人與多群組對照表設定 ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# 已填入你提供的兩個群組完整設定
SERVER_CONFIG = {
    # 群組 1：シャドウガーデン
    1478793875379192122: {
        'all': 1587810841535717519,      # 全部自動存檔
        'deleted': 1587810884598628373,  # 刪除圖片抓包
    },
    # 群組 2：第二個群組
    1497200482035437729: {
        'all': 1587822634635108492,      # 全部自動存檔
        'deleted': 1587822670601523292,  # 刪除圖片抓包
    },
}

file_cache = OrderedDict()
MAX_CACHE_SIZE = 100
MAX_FILE_SIZE = 20 * 1024 * 1024

@bot.event
async def on_ready():
  print(f'多群組圖片備份機器人已上線：{bot.user}', flush=True)

@bot.event
async def on_message(message):
  if message.author.bot or not message.guild:
    return

  config = SERVER_CONFIG.get(message.guild.id)
  if not config:
    return

  if message.attachments:
    all_channel = bot.get_channel(config['all'])
    if not all_channel:
      print(f"找不到群組 {message.guild.name} 的存檔頻道 ({config['all']})，請確認機器人權限！", flush=True)

    cached_files = []

    for attachment in message.attachments:
      if attachment.size > MAX_FILE_SIZE:
        continue

      try:
        file_bytes = await attachment.read()
        cached_files.append((attachment.filename, file_bytes))

        if all_channel:
          discord_file = discord.File(
              io.BytesIO(file_bytes), filename=attachment.filename
          )
          info = (
              f'📁 **自動存檔** | 發送者：{message.author.mention} |'
              f' 頻道：{message.channel.mention}'
          )
          await all_channel.send(content=info, file=discord_file)

      except Exception as e:
        print(f'下載或存檔失敗：{e}', flush=True)

    if cached_files:
      file_cache[message.id] = {
          'guild_id': message.guild.id,
          'author_mention': message.author.mention,
          'author_name': message.author.name,
          'channel_mention': message.channel.mention,
          'content': message.content,
          'files': cached_files,
      }
      if len(file_cache) > MAX_CACHE_SIZE:
        file_cache.popitem(last=False)

@bot.event
async def on_raw_message_delete(payload):
  if payload.message_id in file_cache:
    data = file_cache.pop(payload.message_id)
    config = SERVER_CONFIG.get(data['guild_id'])
    if not config:
      return

    deleted_channel = bot.get_channel(config['deleted'])
    if deleted_channel:
      try:
        discord_files = [
            discord.File(io.BytesIO(f_bytes), filename=f_name)
            for f_name, f_bytes in data['files']
        ]
        msg_text = data['content'] if data['content'] else '（無文字內容）'
        alert = (
            f'🚨 **偵測到檔案/圖片被刪除！**\n'
            f"👤 **原發送者**：{data['author_mention']} ({data['author_name']})\n"
            f"📍 **原頻道**：{data['channel_mention']}\n"
            f'💬 **附帶文字**：{msg_text}'
        )
        await deleted_channel.send(content=alert, files=discord_files)
      except Exception as e:
        print(f'發送刪除通知失敗：{e}', flush=True)

# --- 3. 啟動程式 ---
keep_alive()
bot.run(os.environ.get('DISCORD_TOKEN'))
