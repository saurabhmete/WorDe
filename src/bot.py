from __future__ import annotations

import asyncio
import logging
import re
from datetime import date
from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)
from telegram.constants import ParseMode

from src import database as db
from src import vocabulary as vocab
from src.scheduler import add_daily_job, start_scheduler, schedule_all_users

log = logging.getLogger(__name__)
LEVELS = ["A1", "A2", "B1", "B2"]


# ─── quiz helpers ────────────────────────────────────────────────────────────

async def send_quiz_question(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    """Send the current quiz question for an active quiz session."""
    session = db.get_active_quiz(chat_id)
    if not session:
        return

    idx = session["current_idx"]
    total = session["total"]
    word_ids = session["word_ids"]

    if idx >= total:
        await finish_quiz(chat_id, context, session)
        return

    word = vocab.get_by_id(word_ids[idx])
    if not word:
        db.advance_active_quiz(chat_id, correct=False)
        await send_quiz_question(chat_id, context)
        return

    all_words = vocab.get_all()
    options = vocab.make_quiz_options(word, all_words)
    keyboard = [
        [InlineKeyboardButton(opt, callback_data=f"answer:{word['id']}:{opt}") for opt in options[:2]],
        [InlineKeyboardButton(opt, callback_data=f"answer:{word['id']}:{opt}") for opt in options[2:]],
    ]
    await context.bot.send_message(
        chat_id,
        f"*Question {idx + 1} of {total}*\n\nWhat does *{word['word']}* mean in English?",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def finish_quiz(chat_id: int, context: ContextTypes.DEFAULT_TYPE, session: dict):
    score = session["score"]
    total = session["total"]
    pct = round(score / total * 100) if total else 0
    db.clear_active_quiz(chat_id)

    if pct == 100:
        emoji = "🏆"
        comment = "Perfect score! Incredible!"
    elif pct >= 80:
        emoji = "🎉"
        comment = "Great job! Keep it up!"
    elif pct >= 60:
        emoji = "💪"
        comment = "Good effort! Use /review to practise the ones you missed."
    else:
        emoji = "📚"
        comment = "Keep practising! Use /review to go over the tricky ones."

    await context.bot.send_message(
        chat_id,
        f"{emoji} *Quiz Complete!*\n\n"
        f"Score: *{score}/{total}* ({pct}%)\n\n"
        f"{comment}",
        parse_mode=ParseMode.MARKDOWN,
    )


# ─── daily word delivery ─────────────────────────────────────────────────────

async def send_words(chat_id: int, context: ContextTypes.DEFAULT_TYPE):
    user = db.get_user(chat_id)
    if not user:
        return
    db.update_streak(chat_id)
    sent_ids = db.get_sent_word_ids(chat_id)
    words = vocab.pick_daily_words(sent_ids, user["level"], user["words_per_day"])
    if not words:
        await context.bot.send_message(
            chat_id,
            "🎉 You've learned all words at your level! Use /level to advance."
        )
        return

    db.mark_words_sent(chat_id, [w["id"] for w in words])

    # Build all cards and send as a single message (chunk if near Telegram's 4096-char limit)
    today = date.today().strftime("%A, %d %B %Y")
    header = f"🗓 *{today}*\n\n"
    SEPARATOR = "\n\n━━━━━━━━━━\n\n"
    SEP_LEN = len(SEPARATOR)
    LIMIT = 4000
    cards = [vocab.format_word_card(w, i + 1, len(words)) for i, w in enumerate(words)]
    chunk: list[str] = []
    chunk_len = 0
    first_chunk = True
    for card in cards:
        if chunk and chunk_len + SEP_LEN + len(card) > LIMIT:
            prefix = header if first_chunk else ""
            await context.bot.send_message(chat_id, prefix + SEPARATOR.join(chunk), parse_mode=ParseMode.MARKDOWN)
            first_chunk = False
            chunk, chunk_len = [], 0
        chunk.append(card)
        chunk_len += (SEP_LEN if chunk_len else 0) + len(card)
    if chunk:
        prefix = header if first_chunk else ""
        await context.bot.send_message(chat_id, prefix + SEPARATOR.join(chunk), parse_mode=ParseMode.MARKDOWN)

    # Single "start quiz" prompt after all cards
    word_ids = [w["id"] for w in words]
    db.start_active_quiz(chat_id, word_ids)
    await context.bot.send_message(
        chat_id,
        f"📚 *{len(words)} new word{'s' if len(words) > 1 else ''} sent!*\n\n"
        "Take a moment to read through them, then test yourself when you're ready 👇",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🎯 Start Quiz", callback_data="startquiz")
        ]]),
    )

    streak = db.get_user(chat_id)["streak"]
    if streak and streak % 7 == 0:
        await context.bot.send_message(
            chat_id,
            f"🔥 *{streak}-day streak!* Keep it up, you're doing amazing!",
            parse_mode=ParseMode.MARKDOWN,
        )


# ─── command handlers ────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    user = db.get_user(chat_id)
    app = context.application
    add_daily_job(chat_id, *map(int, user["send_time"].split(":")),
                  lambda cid, _app=app: asyncio.create_task(send_words(cid, _app)))
    await update.message.reply_text(
        "🇩🇪 *Welcome to WorDe — Daily German Vocabulary!*\n\n"
        "I'll send you German words every day to help you learn German through English.\n\n"
        "*How it works:*\n"
        "1️⃣ Words arrive every day at your chosen time\n"
        "2️⃣ Read through all the cards at your own pace\n"
        "3️⃣ Tap *Start Quiz* when you're ready — one question at a time\n"
        "4️⃣ Use /review to practise words you've struggled with\n\n"
        "*Commands:*\n"
        "• /words `5` — words per day (1–20)\n"
        "• /settime `08:00` — delivery time (UTC)\n"
        "• /level — set your CEFR level\n"
        "• /quiz — quiz on recent words\n"
        "• /review — practise your weakest words\n"
        "• /progress — your learning stats\n"
        "• /send — get today's words right now\n\n"
        f"Level: *{user['level']}* | Words/day: *{user['words_per_day']}* | Time: *{user['send_time']} UTC*\n\n"
        "Let's start! 🚀",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    await update.message.reply_text("📬 Sending your words now...")
    await send_words(chat_id, context)


async def cmd_words(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    if not context.args or not context.args[0].isdigit():
        user = db.get_user(chat_id)
        await update.message.reply_text(
            f"Current daily word count: *{user['words_per_day']}*\nUsage: `/words 5` (1–20)",
            parse_mode=ParseMode.MARKDOWN,
        )
        return
    n = max(1, min(20, int(context.args[0])))
    db.update_user(chat_id, words_per_day=n)
    await update.message.reply_text(f"✅ Set to *{n}* words per day.", parse_mode=ParseMode.MARKDOWN)


async def cmd_settime(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    if not context.args or not re.match(r"^\d{1,2}:\d{2}$", context.args[0]):
        user = db.get_user(chat_id)
        await update.message.reply_text(
            f"Current delivery time: *{user['send_time']} UTC*\nUsage: `/settime 08:00`",
            parse_mode=ParseMode.MARKDOWN,
        )
        return
    h, m = map(int, context.args[0].split(":"))
    if not (0 <= h <= 23 and 0 <= m <= 59):
        await update.message.reply_text("❌ Invalid time. Use HH:MM (e.g. 08:30).")
        return
    time_str = f"{h:02d}:{m:02d}"
    db.update_user(chat_id, send_time=time_str)
    app = context.application

    async def _send(cid, _app=app):
        await send_words(cid, _app)

    add_daily_job(chat_id, h, m, _send)
    await update.message.reply_text(
        f"⏰ Words will arrive at *{time_str} UTC* every day.",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_level(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    user = db.get_user(chat_id)
    keyboard = [[InlineKeyboardButton(lvl, callback_data=f"setlevel:{lvl}") for lvl in LEVELS]]
    await update.message.reply_text(
        f"Your current level: *{user['level']}*\n\n"
        "Choose your level — daily words are mixed so new vocab comes with revision:\n\n"
        "🟢 *A1* — Beginner · 100% A1 words\n"
        "🟡 *A2* — Elementary · 80% A2 new + 20% A1 revision\n"
        "🟠 *B1* — Intermediate · 70% B1 new + 30% A1/A2 revision\n"
        "🔴 *B2* — Upper-Intermediate · 60% B2 new + 40% A1–B1 revision\n\n"
        "_Already studied up to B1? Jump straight to B2._",
        parse_mode=ParseMode.MARKDOWN,
        reply_markup=InlineKeyboardMarkup(keyboard),
    )


async def cmd_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    sent_ids = list(db.get_sent_word_ids(chat_id))
    if not sent_ids:
        await update.message.reply_text("You haven't received any words yet! Use /send to get started.")
        return
    import random
    sample = sent_ids[-20:] if len(sent_ids) > 20 else sent_ids
    random.shuffle(sample)
    quiz_ids = sample[:5]
    db.start_active_quiz(chat_id, quiz_ids)
    await update.message.reply_text(
        f"🧠 *Quick Quiz — {len(quiz_ids)} questions!*\n\nLet's see what you remember...",
        parse_mode=ParseMode.MARKDOWN,
    )
    await send_quiz_question(chat_id, context)


async def cmd_review(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    review_ids = db.get_review_words(chat_id, n=5)
    if not review_ids:
        await update.message.reply_text(
            "No review words yet — answer some quizzes first!\n"
            "Your weakest words will appear here for extra practice."
        )
        return
    words = vocab.get_by_ids(review_ids)
    await update.message.reply_text(
        "🔄 *Review: Your Weakest Words*\n\nStudy these cards, then take the quiz 👇",
        parse_mode=ParseMode.MARKDOWN,
    )
    for w in words:
        await update.message.reply_text(vocab.format_word_card(w), parse_mode=ParseMode.MARKDOWN)
    db.start_active_quiz(chat_id, review_ids)
    await update.message.reply_text(
        "Ready to test yourself on these?",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("🎯 Start Review Quiz", callback_data="startquiz")
        ]]),
    )


async def cmd_progress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    db.upsert_user(chat_id)
    user = db.get_user(chat_id)
    stats = db.get_stats(chat_id)
    total = stats.get("total_sent") or 0
    quizzed = stats.get("total_quizzed") or 0
    correct = stats.get("total_correct") or 0
    accuracy = round(correct / quizzed * 100) if quizzed else 0
    all_vocab = vocab.get_all()
    level_counts = {lvl: len([w for w in all_vocab if w["level"] == lvl]) for lvl in LEVELS}
    await update.message.reply_text(
        f"📊 *Your Learning Progress*\n\n"
        f"🇩🇪 Words learned: *{total}*\n"
        f"🧠 Quizzes answered: *{quizzed}*\n"
        f"✅ Correct: *{correct}* ({accuracy}%)\n"
        f"🔥 Streak: *{user['streak']} days*\n"
        f"📈 Level: *{user['level']}*\n\n"
        f"*Vocabulary in system:*\n"
        + "\n".join(f"  {lvl}: {cnt} words" for lvl, cnt in level_counts.items())
        + "\n\n_Consistency is the key to fluency!_ 💪",
        parse_mode=ParseMode.MARKDOWN,
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🇩🇪 *WorDe — German Vocab Bot*\n\n"
        "*/start* — welcome & setup\n"
        "*/send* — get today's words now\n"
        "*/words N* — set words per day (1–20)\n"
        "*/settime HH:MM* — set delivery time (UTC)\n"
        "*/level* — change CEFR level\n"
        "*/quiz* — quick quiz on recent words\n"
        "*/review* — practise your weakest words\n"
        "*/progress* — your learning stats\n"
        "*/help* — this message",
        parse_mode=ParseMode.MARKDOWN,
    )


# ─── callback handler ────────────────────────────────────────────────────────

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    chat_id = query.message.chat.id
    data = query.data

    # Level selection
    if data.startswith("setlevel:"):
        lvl = data.split(":")[1]
        db.update_user(chat_id, level=lvl)
        desc = {"A1": "Beginner", "A2": "Elementary", "B1": "Intermediate", "B2": "Upper-Intermediate"}
        await query.edit_message_text(
            f"✅ Level set to *{lvl} — {desc.get(lvl, '')}*!\nUse /send to get your first batch.",
            parse_mode=ParseMode.MARKDOWN,
        )
        return

    # Start quiz
    if data == "startquiz":
        session = db.get_active_quiz(chat_id)
        if not session:
            await query.edit_message_text("No active quiz. Use /quiz to start one.")
            return
        await query.edit_message_text(
            f"🎯 *Quiz starting — {session['total']} question{'s' if session['total'] > 1 else ''}!*\n\nGood luck! 🍀",
            parse_mode=ParseMode.MARKDOWN,
        )
        await send_quiz_question(chat_id, context)
        return

    # Quiz answer
    if data.startswith("answer:"):
        parts = data.split(":", 2)
        word_id = int(parts[1])
        chosen = parts[2]
        word = vocab.get_by_id(word_id)
        if not word:
            return

        correct = chosen.strip().lower() == word["english"].strip().lower()
        db.record_quiz_result(chat_id, word_id, correct)
        db.advance_active_quiz(chat_id, correct)

        session = db.get_active_quiz(chat_id)
        if not session:
            return

        answered = session["current_idx"]
        total = session["total"]

        if correct:
            result_text = (
                f"✅ *Correct!* ({answered}/{total})\n\n"
                f"*{word['word']}* = {word['english']}\n"
                f"_{word['example_de']}_"
            )
        else:
            result_text = (
                f"❌ *Not quite!* ({answered}/{total})\n\n"
                f"You chose: _{chosen}_\n"
                f"Correct: *{word['english']}*\n"
                f"_{word['example_de']}_"
            )

        await query.edit_message_text(result_text, parse_mode=ParseMode.MARKDOWN)

        if answered >= total:
            await finish_quiz(chat_id, context, session)
        else:
            await send_quiz_question(chat_id, context)
        return


# ─── app factory ─────────────────────────────────────────────────────────────

def build_app(token: str) -> Application:
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("send", cmd_send))
    app.add_handler(CommandHandler("words", cmd_words))
    app.add_handler(CommandHandler("settime", cmd_settime))
    app.add_handler(CommandHandler("level", cmd_level))
    app.add_handler(CommandHandler("quiz", cmd_quiz))
    app.add_handler(CommandHandler("review", cmd_review))
    app.add_handler(CommandHandler("progress", cmd_progress))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CallbackQueryHandler(handle_callback))
    return app
