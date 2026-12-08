import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from hmac import compare_digest
from pathlib import Path

import requests
from flask import Flask, abort, g, request
from telebot import TeleBot, types


app = Flask(__name__)
names = ("links", "voice", "echo", "keyboard", "api")
tokens = (Path.home() / "bot_tokens.txt").read_text().split()
if len(tokens) != 5 or len(set(tokens)) != 5:
    raise ValueError("В bot_tokens.txt нужны пять разных токенов.")

bots = {name: TeleBot(token, threaded=False) for name, token in zip(names, tokens)}
links, voice, echo, keyboard, api = (bots[name] for name in names)

sites = {
    "Тестирование": "https://docs.pytest.org — тесты на Python\n"
                    "https://playwright.dev — тестирование сайтов в браузере",
    "Программирование": "https://docs.python.org/ru/3/ — справочник по Python\n"
                        "https://developer.mozilla.org/ru/ — учебники по веб-разработке",
    "Базы данных": "https://www.postgresql.org/docs/ — руководства по PostgreSQL\n"
                   "https://www.sqlite.org/docs.html — документация SQLite",
}


def reply(message, text, reply_markup=None):
    g.answer = {"method": "sendMessage", "chat_id": message.chat.id, "text": text}
    if reply_markup is not None:
        g.answer["reply_markup"] = json.loads(reply_markup.to_json())


@links.message_handler(commands=["start"])
def show_sites(message):
    menu = types.ReplyKeyboardMarkup(resize_keyboard=True, row_width=1)
    menu.add(*sites)
    reply(message, "Выбери тему.", reply_markup=menu)


@links.message_handler(func=lambda message: message.text in sites)
def send_sites(message):
    reply(message, sites[message.text])


@voice.message_handler(content_types=["voice"])
def accept_voice(message):
    reply(message, "Голосовое получено.")


@echo.message_handler(content_types=["text"])
def talk_about_user(message):
    chat_id = message.chat.id
    with closing(sqlite3.connect(Path.home() / "bot_dialogs.sqlite3")) as db, db:
        db.execute("CREATE TABLE IF NOT EXISTS dialogs (chat_id INTEGER PRIMARY KEY, step TEXT)")
        db.execute("BEGIN IMMEDIATE")
        row = db.execute("SELECT step FROM dialogs WHERE chat_id = ?", (chat_id,)).fetchone()
        if message.text.split("@", 1)[0] == "/start":
            db.execute("INSERT OR REPLACE INTO dialogs VALUES (?, 'name')", (chat_id,))
            answer = "Как тебя зовут?"
        elif row == ("name",):
            db.execute("UPDATE dialogs SET step = 'age' WHERE chat_id = ?", (chat_id,))
            answer = f"Тебя зовут {message.text[:4000]}. Сколько тебе лет?"
        elif row == ("age",):
            db.execute("DELETE FROM dialogs WHERE chat_id = ?", (chat_id,))
            answer = f"Твой возраст — {message.text[:4000]}."
        else:
            answer = message.text
    reply(message, answer)


@keyboard.message_handler(commands=["start"])
def show_keyboard(message):
    menu = types.ReplyKeyboardMarkup(resize_keyboard=True)
    menu.add("Закрыть")
    reply(message, "Нажми «Закрыть».", reply_markup=menu)


@keyboard.message_handler(func=lambda message: message.text.strip().casefold() == "закрыть")
def hide_keyboard(message):
    reply(message, "Клавиатура закрыта.", reply_markup=types.ReplyKeyboardRemove())


@api.message_handler(commands=["start"])
def get_api_result(message):
    try:
        response = requests.get("https://api.github.com/users/andreyimmersion209-lab", timeout=5)
        response.raise_for_status()
        answer = response.json()["login"]
    except (requests.RequestException, ValueError, KeyError):
        answer = "GitHub сейчас недоступен. Попробуй /start позже."
    reply(message, answer)


def webhook_secret(bot):
    return sha256(bot.token.encode()).hexdigest()


@app.route("/bot/<name>", methods=["POST"])
def receive_update(name):
    bot = bots.get(name)
    if bot is None:
        abort(404)
    secret = request.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
    if not compare_digest(secret.encode(), webhook_secret(bot).encode()):
        abort(403)
    bot.process_new_updates([types.Update.de_json(request.get_json())])
    return g.get("answer", ("", 200))
