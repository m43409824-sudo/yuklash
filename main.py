import os
import json
import asyncio
import re
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, ContextTypes, filters
import yt_dlp

# ========================== KONFIGURATSIYA ==========================
BOT_TOKEN = "8425655895:AAGVMLDDr54yfC3LY2iUHHKtJnevQxxk_C8"
ADMIN_USERNAMES = ["hunter0691"]
DOWNLOADS_FOLDER = "downloads"
DATA_FILE = "bot_data.json"

# Vaqtinchalik video ma'lumotlarini saqlash
pending_downloads = {}

# ========================== MA'LUMOTLAR BAZASI ==========================
def load_data():
    """JSON fayldan ma'lumotlarni yuklash"""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {
        "mandatory_channels": [],
        "users": {},
        "video_counter": 0
    }

def save_data(data):
    """JSON faylga ma'lumotlarni saqlash"""
    with open(DATA_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

# Global data
bot_data = load_data()

# ========================== PAPKA YARATISH ==========================
os.makedirs(DOWNLOADS_FOLDER, exist_ok=True)

# ========================== OBUNA TEKSHIRISH ==========================
async def check_subscription(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Foydalanuvchi barcha majburiy kanallarga obuna bo'lganligini tekshirish"""
    user_id = update.effective_user.id
    
    if not bot_data["mandatory_channels"]:
        return True
    
    for channel in bot_data["mandatory_channels"]:
        try:
            member = await context.bot.get_chat_member(channel, user_id)
            if member.status in ['left', 'kicked']:
                return False
        except Exception as e:
            print(f"Kanal tekshirishda xatolik {channel}: {e}")
            continue
    
    return True

async def send_subscription_message(update: Update):
    """Obuna bo'lish tugmalarini yuborish"""
    keyboard = []
    
    for channel in bot_data["mandatory_channels"]:
        try:
            channel_name = channel.replace("@", "")
            keyboard.append([InlineKeyboardButton(
                f"📢 {channel_name}", 
                url=f"https://t.me/{channel_name}"
            )])
        except:
            keyboard.append([InlineKeyboardButton(
                f"📢 Kanalga obuna bo'ling", 
                url=f"https://t.me/{channel.replace('@', '')}"
            )])
    
    keyboard.append([InlineKeyboardButton("✅ Obunani tekshirish", callback_data="check_sub")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        "❌ Botdan foydalanish uchun quyidagi kanallarga obuna bo'ling:\n\n"
        "Obuna bo'lgach, '✅ Obunani tekshirish' tugmasini bosing.",
        reply_markup=reply_markup
    )

# ========================== ADMIN TEKSHIRISH ==========================
def is_admin(username):
    """Foydalanuvchi admin ekanligini tekshirish"""
    return username in ADMIN_USERNAMES

# ========================== FORMAT ANIQLASH ==========================
def get_available_formats(formats):
    """Mavjud formatlarni aniqlash"""
    available = {
        '1080p': None,
        '720p': None,
        '480p': None,
        '360p': None,
        'audio': None
    }
    
    for f in formats:
        height = f.get('height', 0)
        ext = f.get('ext', '')
        vcodec = f.get('vcodec', 'none')
        acodec = f.get('acodec', 'none')
        
        # Video + audio formatlar
        if vcodec != 'none' and acodec != 'none' and ext == 'mp4':
            if height >= 1080 and not available['1080p']:
                available['1080p'] = f.get('format_id')
            elif height >= 720 and not available['720p']:
                available['720p'] = f.get('format_id')
            elif height >= 480 and not available['480p']:
                available['480p'] = f.get('format_id')
            elif height >= 360 and not available['360p']:
                available['360p'] = f.get('format_id')
        
        # Audio format
        if vcodec == 'none' and acodec != 'none' and not available['audio']:
            available['audio'] = f.get('format_id')
    
    return available

# ========================== KOMANDALAR ==========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start komandasi"""
    user = update.effective_user
    user_id = str(user.id)
    
    # Foydalanuvchini bazaga qo'shish
    if user_id not in bot_data["users"]:
        bot_data["users"][user_id] = {
            "username": user.username,
            "first_name": user.first_name,
            "join_date": datetime.now().isoformat()
        }
        save_data(bot_data)
    
    # Obunani tekshirish
    if not await check_subscription(update, context):
        await send_subscription_message(update)
        return
    
    welcome_text = f"""
👋 Assalomu alaykum, {user.first_name}!

🎥 Men sizga quyidagi ijtimoiy tarmoqlardan video yuklab berishim mumkin:
• YouTube
• Instagram
• TikTok
• Facebook
• Twitter
• Va ko'plab boshqalar

📎 Foydalanish uchun video linkini yuboring!

🎬 Keyin video sifatini tanlashingiz mumkin:
• 1080p (Full HD)
• 720p (HD)
• 480p (SD)
• 360p (Mobil)
• 🎵 Faqat audio

👨‍💼 Admin: @{ADMIN_USERNAMES[0]}
"""
    
    # Admin bo'lsa, admin panel tugmasini qo'shish
    if is_admin(user.username):
        keyboard = [[InlineKeyboardButton("⚙️ Admin Panel", callback_data="admin_panel")]]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await update.message.reply_text(welcome_text, reply_markup=reply_markup)
    else:
        await update.message.reply_text(welcome_text)

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin panel"""
    query = update.callback_query
    user = update.effective_user
    
    if not is_admin(user.username):
        await query.answer("❌ Sizda admin huquqi yo'q!", show_alert=True)
        return
    
    await query.answer()
    
    channels_list = "\n".join([f"• {ch}" for ch in bot_data["mandatory_channels"]]) if bot_data["mandatory_channels"] else "❌ Hozircha kanallar qo'shilmagan"
    
    text = f"""
⚙️ **ADMIN PANEL**

👥 Foydalanuvchilar: {len(bot_data["users"])}
📹 Yuklangan videolar: {bot_data["video_counter"]}

📢 **Majburiy kanallar:**
{channels_list}

📝 Kanal qo'shish: /addchannel @channel
🗑 Kanal o'chirish: /removechannel @channel
📊 Statistika: /stats
"""
    
    keyboard = [[InlineKeyboardButton("🔙 Orqaga", callback_data="back_to_main")]]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(text, reply_markup=reply_markup, parse_mode="Markdown")

async def add_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Majburiy kanal qo'shish"""
    user = update.effective_user
    
    if not is_admin(user.username):
        await update.message.reply_text("❌ Sizda admin huquqi yo'q!")
        return
    
    if len(context.args) == 0:
        await update.message.reply_text("❌ Kanal username kiriting!\n\nMisol: /addchannel @mychannel")
        return
    
    channel = context.args[0]
    if not channel.startswith("@"):
        channel = "@" + channel
    
    if channel in bot_data["mandatory_channels"]:
        await update.message.reply_text("❌ Bu kanal allaqachon ro'yxatda!")
        return
    
    try:
        # Kanalni tekshirish
        chat = await context.bot.get_chat(channel)
        bot_data["mandatory_channels"].append(channel)
        save_data(bot_data)
        await update.message.reply_text(f"✅ Kanal qo'shildi: {channel}\n📢 Nomi: {chat.title}")
    except Exception as e:
        await update.message.reply_text(f"❌ Xatolik: {str(e)}\n\nKanalning to'g'riligini tekshiring!")

async def remove_channel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Majburiy kanaldan o'chirish"""
    user = update.effective_user
    
    if not is_admin(user.username):
        await update.message.reply_text("❌ Sizda admin huquqi yo'q!")
        return
    
    if len(context.args) == 0:
        await update.message.reply_text("❌ Kanal username kiriting!\n\nMisol: /removechannel @mychannel")
        return
    
    channel = context.args[0]
    if not channel.startswith("@"):
        channel = "@" + channel
    
    if channel not in bot_data["mandatory_channels"]:
        await update.message.reply_text("❌ Bu kanal ro'yxatda yo'q!")
        return
    
    bot_data["mandatory_channels"].remove(channel)
    save_data(bot_data)
    await update.message.reply_text(f"✅ Kanal o'chirildi: {channel}")

async def stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Statistika"""
    user = update.effective_user
    
    if not is_admin(user.username):
        await update.message.reply_text("❌ Sizda admin huquqi yo'q!")
        return
    
    text = f"""
📊 **BOT STATISTIKASI**

👥 Jami foydalanuvchilar: {len(bot_data["users"])}
📹 Yuklangan videolar: {bot_data["video_counter"]}
📢 Majburiy kanallar: {len(bot_data["mandatory_channels"])}

💾 Ma'lumotlar bazasi: {DATA_FILE}
📁 Yuklamalar papkasi: {DOWNLOADS_FOLDER}
"""
    
    await update.message.reply_text(text, parse_mode="Markdown")

# ========================== VIDEO MA'LUMOTINI OLISH ==========================
async def process_video_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Video linkini tahlil qilish va format tanlash"""
    # Obunani tekshirish
    if not await check_subscription(update, context):
        await send_subscription_message(update)
        return
    
    url = update.message.text.strip()
    
    # URL tekshirish
    if not re.match(r'https?://', url):
        await update.message.reply_text("❌ Iltimos, to'g'ri link yuboring!")
        return
    
    # Ma'lumot olish jarayoni
    status_msg = await update.message.reply_text("🔍 Video ma'lumotlari tekshirilmoqda...")
    
    try:
        # Video ma'lumotini olish
        ydl_opts = {
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'socket_timeout': 30,
            'retries': 10,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept-Language': 'en-US,en;q=0.9',
            },
            'extractor_args': {
                'youtube': {
                    'skip': ['hls', 'dash'],
                    'player_client': ['android', 'web'],
                }
            },
        }
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
            
            title = info.get('title', 'Video')
            duration = info.get('duration', 0)
            thumbnail = info.get('thumbnail', '')
            uploader = info.get('uploader', 'Noma\'lum')
            
            # Davomiylikni formatlash
            minutes = duration // 60
            seconds = duration % 60
            duration_str = f"{minutes}:{seconds:02d}"
            
            # Mavjud formatlarni aniqlash
            formats = info.get('formats', [])
            available_formats = get_available_formats(formats)
            
            # Klaviatura yaratish
            keyboard = []
            
            if available_formats['1080p']:
                keyboard.append([InlineKeyboardButton("🎬 1080p (Full HD)", callback_data=f"dl_1080_{update.effective_user.id}")])
            
            if available_formats['720p']:
                keyboard.append([InlineKeyboardButton("📹 720p (HD)", callback_data=f"dl_720_{update.effective_user.id}")])
            
            if available_formats['480p']:
                keyboard.append([InlineKeyboardButton("📺 480p (SD)", callback_data=f"dl_480_{update.effective_user.id}")])
            
            if available_formats['360p']:
                keyboard.append([InlineKeyboardButton("📱 360p (Mobil)", callback_data=f"dl_360_{update.effective_user.id}")])
            
            if available_formats['audio']:
                keyboard.append([InlineKeyboardButton("🎵 Faqat Audio (MP3)", callback_data=f"dl_audio_{update.effective_user.id}")])
            
            keyboard.append([InlineKeyboardButton("❌ Bekor qilish", callback_data=f"cancel_{update.effective_user.id}")])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # Video ma'lumotini saqlash
            pending_downloads[update.effective_user.id] = {
                'url': url,
                'title': title,
                'formats': available_formats
            }
            
            # Ma'lumotni yuborish
            info_text = f"""
📹 **Video topildi!**

📝 Nomi: {title}
👤 Muallif: {uploader}
⏱ Davomiyligi: {duration_str}

🎬 Kerakli sifatni tanlang:
"""
            
            await status_msg.delete()
            await update.message.reply_text(info_text, reply_markup=reply_markup, parse_mode="Markdown")
            
    except Exception as e:
        error_message = str(e)
        
        # Xatolik turini aniqlash
        if 'timed out' in error_message.lower() or 'timeout' in error_message.lower():
            error_text = "❌ Ulanish vaqti tugadi!\n\n"
            error_text += "🔧 Yechimlar:\n"
            error_text += "• Internet ulanishini tekshiring\n"
            error_text += "• VPN yoqib ko'ring\n"
            error_text += "• Biroz kutib qayta urinib ko'ring\n\n"
            error_text += "💡 Yoki boshqa link yuboring."
        elif 'unable to download' in error_message.lower():
            error_text = "❌ Video yuklab bo'lmadi!\n\n"
            error_text += "Sabablari:\n"
            error_text += "• Video privat yoki o'chirilgan\n"
            error_text += "• Platform bloklangan\n"
            error_text += "• Link noto'g'ri\n\n"
            error_text += "💡 Boshqa link yuboring."
        else:
            error_text = f"❌ Xatolik:\n\n{error_message}\n\n💡 Boshqa link yuboring."
        
        await status_msg.edit_text(error_text)

# ========================== VIDEO YUKLASH ==========================
async def download_selected_format(update: Update, context: ContextTypes.DEFAULT_TYPE, quality: str):
    """Tanlangan formatda video yuklash"""
    query = update.callback_query
    user_id = update.effective_user.id
    
    await query.answer()
    
    # Foydalanuvchi ma'lumotlarini tekshirish
    if user_id not in pending_downloads:
        try:
            await query.edit_message_text("❌ Xatolik! Iltimos, linkni qaytadan yuboring.")
        except:
            await query.message.reply_text("❌ Xatolik! Iltimos, linkni qaytadan yuboring.")
        return
    
    video_data = pending_downloads[user_id]
    url = video_data['url']
    title = video_data['title']
    available_formats = video_data['formats']
    
    # Yuklanish jarayoni
    try:
        await query.edit_message_text("⏳ Video yuklab olinmoqda... Iltimos kuting!")
    except:
        await query.message.reply_text("⏳ Video yuklab olinmoqda... Iltimos kuting!")
    
    try:
        # Video counter oshirish
        bot_data["video_counter"] += 1
        video_number = bot_data["video_counter"]
        save_data(bot_data)
        
        # Fayl nomi
        if quality == 'audio':
            output_file = os.path.join(DOWNLOADS_FOLDER, f"audio_{video_number}.mp3")
            format_str = 'bestaudio/best'
            postprocessors = [{
                'key': 'FFmpegExtractAudio',
                'preferredcodec': 'mp3',
                'preferredquality': '192',
            }]
        else:
            output_file = os.path.join(DOWNLOADS_FOLDER, f"video_{video_number}.mp4")
            format_id = available_formats.get(quality)
            
            if not format_id:
                # Agar aniq format topilmasa, eng yaqin formatni tanlash
                if quality == '1080p':
                    format_str = 'best[height<=1080][ext=mp4]/best[ext=mp4]/best'
                elif quality == '720p':
                    format_str = 'best[height<=720][ext=mp4]/best[ext=mp4]/best'
                elif quality == '480p':
                    format_str = 'best[height<=480][ext=mp4]/best[ext=mp4]/best'
                else:  # 360p
                    format_str = 'best[height<=360][ext=mp4]/best[ext=mp4]/best'
            else:
                format_str = format_id
            
            postprocessors = []
        
        # yt-dlp sozlamalari
        ydl_opts = {
            'format': format_str,
            'outtmpl': output_file,
            'quiet': True,
            'no_warnings': True,
            'extract_flat': False,
            'postprocessors': postprocessors,
            'socket_timeout': 30,
            'retries': 10,
            'fragment_retries': 10,
            'extractor_retries': 5,
            'file_access_retries': 5,
            'http_headers': {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                'Accept-Language': 'en-US,en;q=0.9',
            },
            'extractor_args': {
                'youtube': {
                    'skip': ['hls', 'dash'],
                    'player_client': ['android', 'web'],
                }
            },
        }
        
        # Video yuklab olish
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            ydl.download([url])
        
        # Fayl hajmini tekshirish
        if not os.path.exists(output_file):
            # MP3 uchun fayl nomini tekshirish
            if quality == 'audio':
                base_name = output_file.replace('.mp3', '')
                possible_files = [f for f in os.listdir(DOWNLOADS_FOLDER) if f.startswith(f"audio_{video_number}")]
                if possible_files:
                    output_file = os.path.join(DOWNLOADS_FOLDER, possible_files[0])
        
        if not os.path.exists(output_file):
            try:
                await query.edit_message_text("❌ Video yuklab olinmadi. Iltimos, qaytadan urinib ko'ring.")
            except:
                await query.message.reply_text("❌ Video yuklab olinmadi. Iltimos, qaytadan urinib ko'ring.")
            del pending_downloads[user_id]
            return
        
        file_size = os.path.getsize(output_file)
        file_size_mb = file_size / (1024 * 1024)
        
        # Telegram maksimal fayl hajmi: 2GB (2000MB)
        if file_size > 2000 * 1024 * 1024:  # 2000MB (2GB)
            try:
                await query.edit_message_text(f"❌ Video juda katta ({file_size_mb:.1f}MB). Telegram maksimal hajmi 2GB.\n\nIltimos, pastroq sifatni tanlang.")
            except:
                await query.message.reply_text(f"❌ Video juda katta ({file_size_mb:.1f}MB). Telegram maksimal hajmi 2GB.\n\nIltimos, pastroq sifatni tanlang.")
            os.remove(output_file)
            del pending_downloads[user_id]
            return
        
        # Faylni yuborish
        try:
            await query.edit_message_text(f"📤 Yuborilmoqda... ({file_size_mb:.1f}MB)")
        except:
            await query.message.reply_text(f"📤 Yuborilmoqda... ({file_size_mb:.1f}MB)")
        
        # 50MB dan katta fayllar uchun document sifatida yuborish
        if file_size > 50 * 1024 * 1024:  # 50MB
            with open(output_file, 'rb') as doc:
                if quality == 'audio':
                    await query.message.reply_document(
                        document=doc,
                        caption=f"🎵 {title}\n\n💾 Hajmi: {file_size_mb:.1f}MB\n📁 Fayl: audio_{video_number}.mp3",
                        filename=f"audio_{video_number}.mp3"
                    )
                else:
                    await query.message.reply_document(
                        document=doc,
                        caption=f"📹 {title}\n🎬 Sifat: {quality}\n\n💾 Hajmi: {file_size_mb:.1f}MB\n📁 Fayl: video_{video_number}.mp4",
                        filename=f"video_{video_number}.mp4"
                    )
        else:
            # 50MB dan kichik fayllar uchun video/audio sifatida yuborish
            if quality == 'audio':
                with open(output_file, 'rb') as audio:
                    await query.message.reply_audio(
                        audio=audio,
                        caption=f"🎵 {title}\n\n💾 Hajmi: {file_size_mb:.1f}MB\n📁 Fayl: audio_{video_number}.mp3",
                        title=title
                    )
            else:
                with open(output_file, 'rb') as video:
                    await query.message.reply_video(
                        video=video,
                        caption=f"📹 {title}\n🎬 Sifat: {quality}\n\n💾 Hajmi: {file_size_mb:.1f}MB\n📁 Fayl: video_{video_number}.mp4",
                        supports_streaming=True
                    )
        
        # Faylni o'chirish
        os.remove(output_file)
        try:
            await query.delete_message()
        except:
            pass  # Agar xabar allaqachon o'chirilgan bo'lsa
        
        # Ma'lumotlarni tozalash
        del pending_downloads[user_id]
        
    except Exception as e:
        error_message = str(e)
        try:
            await query.edit_message_text(f"❌ Xatolik yuz berdi:\n\n{error_message}\n\nIltimos, boshqa format yoki link tanlang.")
        except:
            await query.message.reply_text(f"❌ Xatolik yuz berdi:\n\n{error_message}\n\nIltimos, boshqa format yoki link tanlang.")
        
        # Agar fayl yaratilgan bo'lsa, uni o'chirish
        if os.path.exists(output_file):
            os.remove(output_file)
        
        if user_id in pending_downloads:
            del pending_downloads[user_id]

# ========================== CALLBACK QUERY ==========================
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Tugma bosilganda"""
    query = update.callback_query
    data = query.data
    user_id = update.effective_user.id
    
    # Foydalanuvchi ID tekshirish
    if '_' in data:
        parts = data.split('_')
        if len(parts) >= 3:
            callback_user_id = int(parts[-1])
            if callback_user_id != user_id:
                await query.answer("❌ Bu sizning tugmangiz emas!", show_alert=True)
                return
    
    if data == "check_sub":
        # Obunani qayta tekshirish
        subscribed = True
        for channel in bot_data["mandatory_channels"]:
            try:
                member = await context.bot.get_chat_member(channel, user_id)
                if member.status in ['left', 'kicked']:
                    subscribed = False
                    break
            except:
                continue
        
        if subscribed:
            try:
                await query.edit_message_text("✅ Rahmat! Endi botdan foydalanishingiz mumkin.\n\n📎 Video linkini yuboring!")
            except:
                await query.message.reply_text("✅ Rahmat! Endi botdan foydalanishingiz mumkin.\n\n📎 Video linkini yuboring!")
        else:
            await query.answer("❌ Siz hali barcha kanallarga obuna bo'lmadingiz!", show_alert=True)
    
    elif data == "admin_panel":
        await admin_panel(update, context)
    
    elif data == "back_to_main":
        try:
            await query.edit_message_text("🏠 Asosiy menyu\n\n📎 Video linkini yuboring!")
        except:
            await query.message.reply_text("🏠 Asosiy menyu\n\n📎 Video linkini yuboring!")
    
    elif data.startswith("dl_1080_"):
        await download_selected_format(update, context, '1080p')
    
    elif data.startswith("dl_720_"):
        await download_selected_format(update, context, '720p')
    
    elif data.startswith("dl_480_"):
        await download_selected_format(update, context, '480p')
    
    elif data.startswith("dl_360_"):
        await download_selected_format(update, context, '360p')
    
    elif data.startswith("dl_audio_"):
        await download_selected_format(update, context, 'audio')
    
    elif data.startswith("cancel_"):
        if user_id in pending_downloads:
            del pending_downloads[user_id]
        try:
            await query.edit_message_text("❌ Yuklab olish bekor qilindi.\n\n📎 Yangi link yuboring!")
        except:
            await query.message.reply_text("❌ Yuklab olish bekor qilindi.\n\n📎 Yangi link yuboring!")
        await query.answer()

# ========================== ASOSIY FUNKSIYA ==========================
def main():
    """Botni ishga tushirish"""
    print("🤖 Bot ishga tushmoqda...")
    
    # Application yaratish (timeout sozlamalari bilan)
    from telegram.request import HTTPXRequest
    
    # Timeout sozlamalari
    request = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=30.0
    )
    
    application = Application.builder().token(BOT_TOKEN).request(request).build()
    
    # Handlerlar
    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("addchannel", add_channel))
    application.add_handler(CommandHandler("removechannel", remove_channel))
    application.add_handler(CommandHandler("stats", stats))
    application.add_handler(CallbackQueryHandler(button_callback))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, process_video_link))
    
    # Webhook yoki Polling rejimini aniqlash
    import os
    RENDER_EXTERNAL_URL = os.getenv("RENDER_EXTERNAL_URL")
    PORT = int(os.getenv("PORT", 10000))
    
    if RENDER_EXTERNAL_URL:
        # Webhook rejimi (Render Web Service)
        print(f"🌐 Webhook rejimi: {RENDER_EXTERNAL_URL}")
        
        # Webhook URL
        webhook_url = f"{RENDER_EXTERNAL_URL}/{BOT_TOKEN}"
        
        # Webhook sozlash
        application.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            url_path=BOT_TOKEN,
            webhook_url=webhook_url
        )
    else:
        # Polling rejimi (Local/Background Worker)
        print("🔄 Polling rejimi")
        print("✅ Bot muvaffaqiyatli ishga tushdi!")
        print("🎬 Video format tanlash imkoniyati faol!")
        application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()