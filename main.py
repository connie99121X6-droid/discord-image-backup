from collections import OrderedDict
import io
import os
from threading import Thread
import discord
from discord.ext import commands
from flask import Flask

# --- 1. 防休眠網頁設定 (給 UptimeRobot 喚醒用) ---
app = Flask('')

@app.route('/')
def home():
  return 'Dual Image Backup Bot is alive!'

def run():
  app.run(host='0.0.0.0', port=8080)

def keep_alive():
  t = Thread(target=run)
  t.start()

# --- 2. 機器人與雙頻道設定 ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# 已幫你填入你的兩個頻道 ID
ALL_BACKUP_CHANNEL_ID = 1507818841535217519
DELETED_LOG_CHANNEL_ID = 1507818888459862073

# 記憶體暫存區（最多保留最近 100 則圖片訊息，防止免費主機記憶體溢位）
image_cache = OrderedDict()
MAX_CACHE_SIZE = 100

@bot.event
async def on_ready():
  print(f'雙模式圖片備份機器人已上線：{bot.user}')

@bot.event
async def on_message(message):
  if message.author.bot:
    return

  if message.attachments:
    all_channel = bot.get_channel(ALL_BACKUP_CHANNEL_ID)
    cached_files = []

    for attachment in message.attachments:
      if not attachment.filename.lower().endswith(
          ('.png', '.jpg', '.jpeg', '.gif', '.webp')
      ):
        continue

      try:
        file_bytes = await attachment.read()
        cached_files.append((attachment.filename, file_bytes))

        # 任務 1：全部自動存檔到頻道 A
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
        print(f'下載或存檔失敗：{e}')

    if cached_files:
      image_cache[message.id] = {
          'author_mention': message.author.mention,
          'author_name': message.author.name,
          'channel_mention': message.channel.mention,
          'content': message.content,
          'files': cached_files,
      }
      if len(image_cache) > MAX_CACHE_SIZE:
        image_cache.popitem(last=False)

# 任務 2：監聽訊息刪除事件，只把被刪除的圖片發到頻道 B
@bot.event
async def on_raw_message_delete(payload):
  if payload.message_id in image_cache:
    data = image_cache.pop(payload.message_id)
    deleted_channel = bot.get_channel(DELETED_LOG_CHANNEL_ID)

    if deleted_channel:
      discord_files = [
          discord.File(io.BytesIO(f_bytes), filename=f_name)
          for f_name, f_bytes in data['files']
      ]
      msg_text = data['content'] if data['content'] else '（無文字內容）'
      alert = (
          f'🚨 **偵測到圖片被刪除！**\n'
          f"👤 **原發送者**：{data['author_mention']} ({data['author_name']})\n"
          f"📍 **原頻道**：{data['channel_mention']}\n"
          f'💬 **附帶文字**：{msg_text}'
      )
      await deleted_channel.send(content=alert, files=discord_files)

# --- 3. 啟動程式 ---
keep_alive()
bot.run(os.environ.get('DISCORD_TOKEN'))
