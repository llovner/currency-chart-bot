import telebot
import requests
import os
from datetime import date, timedelta
import matplotlib
matplotlib.use("Agg")  # рисуем без окна — сохраняем в файл
import matplotlib.pyplot as plt
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
if not BOT_TOKEN:
    raise SystemExit("Нет токена! Создай .env со строкой TELEGRAM_BOT_TOKEN=...")

bot = telebot.TeleBot(BOT_TOKEN)


def get_history(code, days=7):
    """Возвращает список (дата, курс) за последние days дней.
    Берём ежедневные архивы с cbr-xml-daily.ru."""
    result = []
    d = date.today()
    checked = 0
    while len(result) < days and checked < days * 3:  # на случай выходных
        url = f"https://www.cbr-xml-daily.ru/archive/{d.year}/{d.month:02d}/{d.day:02d}/daily_json.js"
        try:
            r = requests.get(url, timeout=10)
            if r.status_code == 200:
                data = r.json()
                val = data["Valute"].get(code)
                if val:
                    rate = val["Value"] / val["Nominal"]
                    result.append((d.isoformat(), rate))
        except Exception:
            pass  # день недоступен — пропускаем
        d -= timedelta(days=1)
        checked += 1
    result.reverse()  # старые дни первыми
    return result


def make_chart(code, history):
    """Рисует график курса и сохраняет в PNG."""
    dates = [x[0] for x in history]
    rates = [x[1] for x in history]

    fig, ax = plt.subplots(figsize=(8, 4.5), dpi=100)
    ax.plot(dates, rates, marker="o", color="#1d7ed6", linewidth=2)

    # Подписи к точкам
    for dt, rate in history:
        ax.annotate(f"{rate:.2f}", (dt, rate),
                    textcoords="offset points", xytext=(0, 8),
                    ha="center", fontsize=8)

    ax.set_title(f"Курс {code} к рублю (ЦБ РФ)", fontsize=13)
    ax.set_ylabel("₽ за единицу валюты")
    ax.grid(True, linestyle="--", alpha=0.4)
    fig.autofmt_xdate(rotation=45)  # даты под углом, чтобы не слипались
    fig.tight_layout()

    path = f"chart_{code}.png"
    fig.savefig(path)
    plt.close(fig)
    return path


@bot.message_handler(commands=["start"])
def start(message):
    bot.send_message(
        message.chat.id,
        "Привет! Я рисую графики курсов 💱📈\n\n"
        "Напиши: `/history USD 7` — курс доллара за 7 дней.\n"
        "Число дней можно менять: `/history EUR 14`.",
        parse_mode="Markdown",
    )


@bot.message_handler(commands=["help"])
def help_command(message):
    bot.send_message(
        message.chat.id,
        "🤖 Формат: `/history ВАЛЮТА ДНЕЙ`\n\n"
        "Примеры:\n"
        "• `/history USD 7`\n"
        "• `/history EUR 14`\n"
        "• `/history CNY 30`\n\n"
        "Данные — официальные архивы ЦБ РФ.",
        parse_mode="Markdown",
    )


@bot.message_handler(commands=["history"])
def history(message):
    parts = message.text.split()
    if len(parts) not in (2, 3):
        bot.reply_to(message, "Формат: `/history USD 7`", parse_mode="Markdown")
        return

    code = parts[1].upper()
    days = 7
    if len(parts) == 3:
        try:
            days = int(parts[2])
        except ValueError:
            bot.reply_to(message, "Количество дней должно быть числом!")
            return
        if days < 2 or days > 60:
            bot.reply_to(message, "Давай от 2 до 60 дней 🙂")
            return

    bot.send_chat_action(message.chat.id, "typing")
    history_data = get_history(code, days)

    if len(history_data) < 2:
        bot.reply_to(message, f"Не нашёл данных по {code}. Проверь код валюты (USD, EUR, CNY...)")
        return

    path = make_chart(code, history_data)
    with open(path, "rb") as photo:
        first, last = history_data[0], history_data[-1]
        change = last[1] - first[1]
        arrow = "📈" if change > 0 else ("📉" if change < 0 else "➖")
        caption = (
            f"{arrow} {code} за {len(history_data)} дней:\n"
            f"Было {first[1]:.2f} ₽ → стало {last[1]:.2f} ₽\n"
            f"Изменение: {change:+.2f} ₽"
        )
        bot.send_photo(message.chat.id, photo, caption=caption)
    os.remove(path)  # подчищаем файл за собой


if __name__ == "__main__":
    print("Бот-график запущен!")
    bot.infinity_polling(skip_pending=True)
