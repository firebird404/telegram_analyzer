
import warnings

warnings.filterwarnings('ignore')

import asyncio
import logging
import pandas as pd
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes
from telethon import TelegramClient
from telethon.tl.types import Channel, Message
import sys

API_ID='id'
API_HASH='hash'
BOT_TOKEN='token'


logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

print("=" * 70)
print("🤖 ТЕЛЕГРАМ АНАЛИЗАТОР КАНАЛОВ")
print("=" * 70)
print(f"✅ Бот: @{BOT_TOKEN.split(':')[0]}")
print(f"✅ API_ID: {API_ID}")
print(f"✅ API_HASH: {API_HASH[:10]}...")


def translate_day(day_en: str) -> str:
    days = {
        'Monday': 'Понедельник',
        'Tuesday': 'Вторник',
        'Wednesday': 'Среда',
        'Thursday': 'Четверг',
        'Friday': 'Пятница',
        'Saturday': 'Суббота',
        'Sunday': 'Воскресенье'
    }
    return days.get(day_en, day_en)


def get_post_format(message: Message) -> str:
    if message.photo:
        return 'Фото'
    elif message.video:
        return 'Видео'
    elif message.document:
        if hasattr(message.document, 'mime_type'):
            if 'video' in message.document.mime_type:
                return 'Видео'
        return 'Документ'
    elif message.poll:
        return 'Опрос'
    elif message.text:
        text_lower = message.text.lower()
        if 'кружок' in text_lower:
            return 'Кружок'
        elif len(message.text) > 300:
            return 'Текстовый пост'
        elif len(message.text) > 100:
            return 'Пост'
        else:
            return 'Сообщение'
    elif message.media:
        return 'Медиа'
    else:
        return 'Другое'


def extract_theme(message: Message) -> str:
    if message.text:
        lines = message.text.strip().split('\n')
        for line in lines:
            line = line.strip()
            if line and len(line) > 10:
                import re
                theme = re.sub(r'[^\w\sа-яА-ЯёЁ.,!?-]', '', line)
                if theme and len(theme) > 5:
                    return theme[:80] + ('...' if len(theme) > 80 else '')

    if message.photo:
        return 'Фотография'
    elif message.video:
        return 'Видео'
    elif message.document:
        return 'Документ'

    return 'Без темы'



async def smart_collect_posts(client, entity, user_limit: int = 100):

    logger.info(f"🔍 сбор до {user_limit} постов")

    posts_data = []
    collected_count = 0
    batch_size = min(100, user_limit)
    max_attempts = 20
    attempt = 0

    try:

        async for message in client.iter_messages(entity, limit=user_limit):
            collected_count += 1


            if not message.message and not message.media:
                continue


            post_date = message.date.strftime('%d.%m.%Y') if message.date else 'N/A'
            day_of_week = translate_day(message.date.strftime('%A') if message.date else 'N/A')

            post_info = {
                'Дата': post_date,
                'День недели': day_of_week,
                'Формат поста': get_post_format(message),
                'Тема': extract_theme(message),
                'Площадка': 'Telegram',
                'Ссылка': f"https://t.me/{entity.username if hasattr(entity, 'username') else entity.id}/{message.id}",
                'Выпущен': '✅',
                'ID сообщения': message.id,
                'Год': message.date.year if message.date else '',
                'Месяц': message.date.strftime('%B') if message.date else '',
                'Время': message.date.strftime('%H:%M') if message.date else ''
            }

            posts_data.append(post_info)


            if collected_count % 20 == 0:
                logger.info(f"📥 Собрано: {collected_count}/{user_limit} постов")


            if collected_count >= user_limit:
                logger.info(f"✅ Достигнут лимит пользователя: {user_limit} постов")
                break

        logger.info(f"🎯 Сбор завершен: {len(posts_data)} постов")

    except Exception as e:
        logger.error(f"⚠️  Ошибка во время сбора: {e}")
        # Не прерываем полностью, возвращаем что успели собрать

    return posts_data



async def analyze_channel_smart(channel_username: str, user_limit: int = 100):
    """
    Анализирует канал
    """
    logger.info(f"🔍 Умный анализ канала: {channel_username}, лимит: {user_limit}")

    try:
        client = TelegramClient(
            f'session_smart_{datetime.now().strftime("%Y%m%d_%H%M%S")}',
            int(API_ID),
            API_HASH
        )

        await client.connect()

        if not await client.is_user_authorized():
            logger.info("🔐 Требуется авторизация...")
            await client.start()


        try:
            entity = await client.get_entity(channel_username)
        except:
            try:
                entity = await client.get_entity(f'@{channel_username}')
            except:
                try:
                    entity = await client.get_entity(f'https://t.me/{channel_username}')
                except:
                    await client.disconnect()
                    return None, f"Канал '{channel_username}' не найден"

        if not isinstance(entity, Channel):
            await client.disconnect()
            return None, f"'{channel_username}' не является каналом"

        channel_title = getattr(entity, 'title', 'Без названия')
        logger.info(f"📺 Канал: {channel_title}")

        total_count = None
        try:

            channel_full = await client.get_entity(entity)
            if hasattr(channel_full, 'participants_count'):

                pass
        except:
            pass


        posts_data = await smart_collect_posts(client, entity, user_limit)

        await client.disconnect()

        if not posts_data:
            return None, "Не удалось собрать ни одного поста"
        actual_count = len(posts_data)
        status_message = ""

        if actual_count >= user_limit:
            status_message = f"✅ Достигнут установленный лимит: {user_limit} постов"
        elif actual_count < user_limit:
            status_message = f"ℹ️  Собрано {actual_count} постов (в канале меньше постов чем запрошено)"
        else:
            status_message = f"✅ Собрано {actual_count} постов"

        logger.info(f"📊 Итог: {status_message}")

        return posts_data, status_message

    except Exception as e:
        logger.error(f"❌ Критическая ошибка: {e}")
        return None, str(e)



async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /start"""
    await update.message.reply_text(
        f"🤖 анализатор Telegram каналов\n\n"
        f"✅ Бот: @{BOT_TOKEN.split(':')[0]}\n"
        f"✅ Собирает посты до указанного лимита\n"
        f"✅ Автоматически останавливается\n\n"
        f"📝 Команды:\n"
        f"/start - Начало\n"
        f"/analyze @канал - 100 постов\n"
        f"/analyze @канал 500 - 500 постов\n"
        f"/analyze @канал N - N постов \n"
        f"/analyze @канал 0 - все посты \n"
    )


async def analyze_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /analyze"""
    if not context.args:
        await update.message.reply_text(
            "📝 Использование: /analyze @имя_канала [лимит]\n\n"
            "Примеры:\n"
            "/analyze radioplankton - 100 постов\n"
            "/analyze @radioplankton 50 - 50 постов\n"
            "/analyze tass_agency 0 - ВСЕ посты\n"
            "/analyze breakingmash 1000 - 1000 постов\n\n"
            "/analyze radioplankton N - N постов\n"
            "⚠️  Лимит 0 = все посты (может быть долго!)"
        )
        return

    channel_name = context.args[0].replace('@', '')

    user_limit = 100  # по умолчанию

    if len(context.args) > 1:
        try:
            user_limit = int(context.args[1])
            if user_limit == 0:
                user_limit = 10000  # Очень большое число для "всех" постов
                limit_text = "все посты (макс. 10000)"
            elif user_limit > 10000:
                user_limit = 10000
                limit_text = f"10000 (максимум)"
            else:
                limit_text = f"{user_limit} постов"
        except:
            user_limit = 100
            limit_text = "100 постов (по умолчанию)"
    else:
        limit_text = "100 постов (по умолчанию)"

    status_msg = await update.message.reply_text(
        f"🔍 Анализ канала @{channel_name}\n"
        f"🎯 Цель: {limit_text}\n"
        f"⏳ Начинаю сбор...\n\n"
        f"📡 Подключаюсь к каналу..."
    )

    try:

        await status_msg.edit_text(
            f"🔍 Анализ канала @{channel_name}\n"
            f"🎯 Цель: {limit_text}\n"
            f"🔄 Собираю посты...\n\n"
            f"⏳ Пожалуйста, подождите..."
        )

        posts_data, collection_status = await analyze_channel_smart(channel_name, user_limit)

        if not posts_data:
            await status_msg.edit_text(
                f"❌ Не удалось собрать посты из @{channel_name}\n\n"
                f"Возможные причины:\n"
                f"1. Канал не существует\n"
                f"2. Канал приватный\n"
                f"3. В канале нет сообщений\n\n"
                f"Попробуйте: /analyze radioplankton 50"
            )
            return
        await status_msg.edit_text(
            f"✅ Сбор завершен!\n"
            f"📊 Собрано: {len(posts_data)} постов\n"
            f"📈 {collection_status}\n\n"
            f"💾 Сохраняю в Excel..."
        )


        df = pd.DataFrame(posts_data)


        try:
            df['Дата_сорт'] = pd.to_datetime(df['Дата'], format='%d.%m.%Y', errors='coerce')
            df = df.sort_values('Дата_сорт', ascending=False)
            df = df.drop('Дата_сорт', axis=1)
        except:
            pass

        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        filename = f"анализ_{channel_name}_{timestamp}.xlsx"


        df.to_excel(filename, index=False, sheet_name='Все посты')


        with pd.ExcelWriter(filename, engine='openpyxl', mode='a') as writer:

            if 'Формат поста' in df.columns:
                format_stats = df['Формат поста'].value_counts()
                format_df = pd.DataFrame({
                    'Формат поста': format_stats.index,
                    'Количество': format_stats.values,
                    'Процент': (format_stats.values / len(df) * 100).round(1)
                })
                format_df.to_excel(writer, sheet_name='Статистика форматов', index=False)


            if 'Год' in df.columns and 'Месяц' in df.columns:
                try:
                    df['Месяц_год'] = df.apply(
                        lambda row: f"{row['Год']}-{row['Месяц']}" if row['Год'] and row['Месяц'] else '',
                        axis=1
                    )
                    monthly_stats = df[df['Месяц_год'] != '']['Месяц_год'].value_counts().sort_index()
                    monthly_df = pd.DataFrame({
                        'Месяц': monthly_stats.index,
                        'Количество постов': monthly_stats.values
                    })
                    monthly_df.to_excel(writer, sheet_name='Статистика по месяцам', index=False)
                except:
                    pass


        summary = f"📊 СВОДКА АНАЛИЗА @{channel_name}:\n"
        summary += "=" * 40 + "\n"
        summary += f"• Собрано постов: {len(posts_data)}\n"
        summary += f"• Статус сбора: {collection_status}\n"

        if len(posts_data) > 0:

            dates = [p['Дата'] for p in posts_data if p['Дата'] != 'N/A']
            if dates:
                summary += f"• Первый пост: {dates[-1]}\n"
                summary += f"• Последний пост: {dates[0]}\n"


            if 'Формат поста' in df.columns:
                top_format = df['Формат поста'].mode()
                if not top_format.empty:
                    summary += f"• Самый частый формат: {top_format.iloc[0]}\n"
        await status_msg.edit_text(
            f"✅ Анализ @{channel_name} завершен!\n\n"
            f"{summary}\n\n"
            f"📎 Отправляю Excel файл..."
        )

        with open(filename, 'rb') as file:
            await update.message.reply_document(
                document=file,
                filename=filename,
                caption=f"📊 Анализ @{channel_name} ({len(posts_data)} постов)\n{collection_status}"
            )

        if len(posts_data) > 0:
            example = "📋 ПРИМЕРЫ СОБРАННЫХ ПОСТОВ:\n\n"

            example += "🆕 НОВЫЕ посты:\n"
            for i, post in enumerate(posts_data[:2], 1):
                example += f"{i}. {post['Дата']} - {post['Формат поста']}\n"
                example += f"   {post['Тема'][:50]}...\n"

            if len(posts_data) > 4:
                example += "\n🗓️ СТАРЫЕ посты:\n"
                for i, post in enumerate(posts_data[-2:], 1):
                    example += f"{i}. {post['Дата']} - {post['Формат поста']}\n"
                    example += f"   {post['Тема'][:50]}...\n"

            await update.message.reply_text(example)

    except Exception as e:
        logger.error(f"Ошибка в команде analyze: {e}")
        try:
            await status_msg.edit_text(
                f"❌ Ошибка при анализе @{channel_name}:\n{str(e)[:200]}\n\n"
                f"Попробуйте другой канал или меньший лимит."
            )
        except:
            await update.message.reply_text(
                f"❌ Ошибка при анализе @{channel_name}"
            )


async def test_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /test"""
    await update.message.reply_text(
        "🎯 ТЕСТОВЫЕ КАНАЛЫ:\n\n"
        "Для быстрого теста:\n"
        "/analyze radioplankton 20\n\n"
        "Для полного анализа:\n"
        "/analyze tass_agency 100\n"
        "/analyze rbc_news 200\n"
        "/analyze rt_russian 50\n\n"
        "⚠️  Рекомендации:\n"
        "• Начинайте с 20-50 постов\n"
        "• Для полного анализа ставьте 0 (ВСЕ посты)\n"
        "• Лимит 0 = все доступные посты"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /help"""
    await update.message.reply_text(
        "📖 УМНЫЙ АНАЛИЗАТОР КАНАЛОВ\n\n"
        "🔹 КАК РАБОТАЕТ:\n"
        "1. Устанавливает лимит сбора\n"
        "2. Собирает посты до лимита\n"
        "3. Останавливается при достижении лимита\n"
        "4. ИЛИ когда посты закончились\n\n"
        "🔹 КОМАНДЫ:\n"
        "/analyze @канал - 100 постов\n"
        "/analyze @канал 50 - 50 постов\n"
        "/analyze @канал 0 - ВСЕ посты\n"
        "/test - тестовые каналы\n\n"
        "🔹 РЕКОМЕНДАЦИИ:\n"
        "• Лимит 20-50 для быстрого теста\n"
        "• Лимит 100-500 для анализа\n"
        "• Лимит 0 для полного сбора"
    )


async def limits_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Команда /limits - информация о лимитах"""
    await update.message.reply_text(
        "⚡ ИНФОРМАЦИЯ О ЛИМИТАХ:\n\n"
        "📊 РЕКОМЕНДУЕМЫЕ ЛИМИТЫ:\n"
        "• 20-50 постов - быстрый тест (10-20 сек)\n"
        "• 100-200 постов - стандартный анализ (30-60 сек)\n"
        "• 500-1000 постов - глубокий анализ (2-5 мин)\n"
        "• 0 постов - ВСЕ доступные посты (до 10 мин)\n\n"
        "🛑 БОТ ОСТАНАВЛИВАЕТСЯ КОГДА:\n"
        "1. Достигнут указанный лимит\n"
        "2. ИЛИ закончились посты в канале\n"
        "3. ИЛИ произошла ошибка\n\n"
        "🎯 Примеры:\n"
        "/analyze radioplankton 30\n"
        "/analyze tass_agency 0"
    )

def main():
    """Запуск бота"""
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        app = Application.builder().token(BOT_TOKEN).build()

        app.add_handler(CommandHandler("start", start))
        app.add_handler(CommandHandler("analyze", analyze_command))
        app.add_handler(CommandHandler("test", test_command))
        app.add_handler(CommandHandler("help", help_command))
        app.add_handler(CommandHandler("limits", limits_command))

        print("\n✅ УМНЫЙ АНАЛИЗАТОР ГОТОВ!")
        print("\n" + "=" * 70)
        print("🚀 ЗАПУСКАЮ БОТА...")
        print("=" * 70)
        print(f"\n📱 Telegram: @{BOT_TOKEN.split(':')[0]}")
        print("💡 Команда: /start")
        print("🎯 Тест: /analyze radioplankton 30")
        print("⚡ Лимиты: /limits")
        print("\n⏳ Ожидание команд...")

        loop.run_until_complete(app.run_polling())

    except KeyboardInterrupt:
        print("\n\n👋 Бот остановлен")
    except Exception as e:
        print(f"\n❌ Ошибка: {e}")



if __name__ == "__main__":
    main()