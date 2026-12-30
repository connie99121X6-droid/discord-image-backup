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
  return 'Dual All-File Backup Bot is alive!'

def run():
  app.run(host='0.0.0.0', port=8080)

def keep_alive():
  t = Thread(target=run)
  t.start()

# --- 2. 機器人與雙頻道設定 ---
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# 你的兩個備份頻道 ID
ALL_BACKUP_CHANNEL_ID = 1507818841535217519
DELETED_LOG_CHANNEL_ID = 1507818888459862073

# 記憶體暫存區（最多保留最近 50 則附件訊息）
file_cache = OrderedDict()
MAX_CACHE_SIZE = 50
# 單一檔案大小上限：20MB（防止免費主機記憶體溢位，也符合 Discord 免費上傳上限）
MAX_FILE_SIZE = 20 * 1024 * 1024

@bot.event
async def on_ready():
  print(f'全格式備份機器人已上線：{bot.user}', flush=True)

@bot.event
async def on_message(message):
  if message.author.bot:
    return

  if message.attachments:
    print(f'偵測到附件！發送者：{message.author.name}，數量：{len(message.attachments)}', flush=True)
    all_channel = bot.get_channel(ALL_BACKUP_CHANNEL_ID)
    if not all_channel:
      print(f'找不到頻道 A ({ALL_BACKUP_CHANNEL_ID})，請確認機器人有權限查看該頻道！', flush=True)

    cached_files = []

    for attachment in message.attachments:
      # 檢查檔案大小是否超過 20MB
      if attachment.size > MAX_FILE_SIZE:
        print(f'檔案過大略過：{attachment.filename} ({attachment.size} bytes)', flush=True)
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
          print(f'已成功備份至頻道 A：{attachment.filename}', flush=True)

      except Exception as e:
        print(f'下載或存檔失敗：{e}', flush=True)

    if cached_files:
      file_cache[message.id] = {
          'author_mention': message.author.mention,
          'author_name': message.author.name,
          'channel_mention': message.channel.mention,
          'content': message.content,
          'files': cached_files,
      }
      if len(file_cache) > MAX_CACHE_SIZE:
        file_cache.popitem(last=False)

# 任務 2：監聽訊息刪除事件，把被刪除的檔案發到頻道 B
@bot.event
async def on_raw_message_delete(payload):
  if payload.message_id in file_cache:
    data = file_cache.pop(payload.message_id)
    deleted_channel = bot.get_channel(DELETED_LOG_CHANNEL_ID)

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
        print('已成功發送刪除抓包通知至頻道 B', flush=True)
      except Exception as e:
        print(f'發送刪除通知失敗：{e}', flush=True)

# --- 3. 啟動程式 ---
keep_alive()
bot.run(os.environ.get('DISCORD_TOKEN'))
