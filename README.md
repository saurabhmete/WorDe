# WorDe — Daily German Vocabulary Bot 🇩🇪

A Telegram bot that delivers German vocabulary every day, explained in English. Built for someone who wants to learn German seriously — with spaced repetition, NLTK-powered memory aids, interactive quizzes, streak tracking, and automatic nightly backups.

---

## Table of Contents

1. [How It Works](#how-it-works)
2. [Features](#features)
3. [User Flow](#user-flow)
4. [Commands](#commands)
5. [Vocabulary System](#vocabulary-system)
6. [Project Structure](#project-structure)
7. [Local Setup](#local-setup)
8. [Raspberry Pi Deployment](#raspberry-pi-deployment)
9. [Managing the Service](#managing-the-service)
10. [Database and Backups](#database-and-backups)
11. [Updating the Bot](#updating-the-bot)
12. [Configuration Reference](#configuration-reference)

---

## How It Works

WorDe sends your girlfriend (or anyone learning German) a batch of German words every day at a time she chooses. The words arrive as clean reading cards — no pressure. When she's ready, she taps **Start Quiz** and answers one question at a time. Her results are tracked, weak words resurface in `/review`, and a streak counter keeps her motivated.

Everything is explained in English. German grammar hints (articles, plurals) are shown alongside each word so she builds correct habits from day one.

---

## Features

| Feature | Details |
|---|---|
| **Daily delivery** | 1–20 words per day, delivered at a chosen time |
| **CEFR levels** | A1 → A2 → B1 → B2, 1170+ words |
| **Level mixing** | Higher levels include revision words from lower levels |
| **Word cards** | German word, article, plural, part of speech, English translation, example sentence (DE + EN), memory tip |
| **NLTK enrichment** | English synonyms and WordNet definitions added to every card to strengthen memory anchors |
| **Separated quiz** | Words arrive first for reading; quiz starts only when the user taps Ready |
| **One-at-a-time quiz** | 4-option multiple choice, one question per message, score shown at the end |
| **Review mode** | Surfaces the words answered wrong most often for targeted practice |
| **Streak tracking** | Daily streak counter, milestone message every 7 days |
| **Progress stats** | Words learned, quiz accuracy, streak, vocabulary breakdown |
| **Nightly backup** | Database backed up automatically at 02:00 UTC, last 7 days kept |

---

## User Flow

### First time

1. User opens the bot and taps **Start** or sends `/start`
2. Bot sends a welcome message explaining how it works, lists all commands, and shows current defaults (A1 level, 5 words/day, 08:00 UTC)
3. User is registered in the database and her daily delivery job is scheduled

### Setup (one time)

User personalises before the first words arrive:

```
/level        → shows 4 buttons: A1 / A2 / B1 / B2
                tap to select → confirmed instantly

/words 7      → set 7 words per day

/settime 07:30 → words arrive at 07:30 UTC every day
```

### Every day at chosen time

The bot sends N word cards, one message per word. Each card looks like this:

```
📖 Word of the Day

🇩🇪 das Haus
   Article: das | Plural: die Häuser
   Type: Noun

🇬🇧 English: house
   Synonyms: home, dwelling, residence, abode
   Definition: a dwelling place for a family

💬 Example:
   Das Haus ist sehr groß.
   The house is very big.

💡 Memory tip: —

Level: 🟢 A1
```

After all cards have been sent, the bot sends a single prompt:

```
📚 5 new words sent!

Take a moment to read through them, then test yourself when you're ready 👇

[ 🎯 Start Quiz ]
```

### Quiz

When she taps **Start Quiz**:

- Questions arrive one at a time
- Each question shows the German word and 4 English options as inline buttons
- Tapping an answer reveals ✅ Correct or ❌ Not quite with the example sentence
- Next question follows immediately
- After the last question, a score summary is shown

```
Question 3 of 5

What does das Haus mean in English?

[ home ]      [ building ]
[ apartment ] [ house    ]
```

```
✅ Correct! (3/5)

das Haus = house
Das Haus ist sehr groß.
```

```
🎉 Quiz Complete!

Score: 4/5 (80%)

Great job! Keep it up!
```

### On demand

```
/send      → get today's words right now, doesn't wait for the schedule
/quiz      → random quiz from the last 20 received words (5 questions)
/review    → word cards + quiz for the words answered wrong most often
/progress  → full stats dashboard
```

### Streak milestones

Every 7 days, after the daily delivery:

```
🔥 7-day streak! Keep it up, you're doing amazing!
```

---

## Commands

| Command | Description |
|---|---|
| `/start` | Welcome message, registers user, starts daily schedule |
| `/send` | Get today's words immediately |
| `/words N` | Set words per day, e.g. `/words 7` (range: 1–20) |
| `/settime HH:MM` | Set delivery time in UTC, e.g. `/settime 08:00` |
| `/level` | Choose CEFR level via inline buttons (A1, A2, B1, B2) |
| `/quiz` | Quick quiz on 5 random recent words |
| `/review` | Study cards + quiz for weakest words |
| `/progress` | Words learned, quiz accuracy, streak, level |
| `/help` | List all commands |

---

## Vocabulary System

### Size and distribution

| Level | Description | Words |
|---|---|---|
| 🟢 A1 | Beginner | 232 |
| 🟡 A2 | Elementary | 313 |
| 🟠 B1 | Intermediate | 300 |
| 🔴 B2 | Upper-Intermediate | 325 |
| **Total** | | **1170** |

At 5 words/day this covers **over 8 months** before any word repeats at a single level.

### Word card fields

Every word in `data/vocabulary.json` has:

| Field | Example |
|---|---|
| `word` | `das Haus` |
| `article` | `das` |
| `plural` | `die Häuser` |
| `pos` | `noun` |
| `english` | `house` |
| `example_de` | `Das Haus ist sehr groß.` |
| `example_en` | `The house is very big.` |
| `level` | `A1` |
| `mnemonic` | Memory tip if there is one |

NLTK WordNet automatically adds English synonyms and a definition at delivery time — no extra fields needed.

### Level mixing (revision)

Picking a level does not mean *only* that level. Higher levels include revision words from lower levels so earlier vocabulary stays fresh:

| Chosen level | New words | Revision words |
|---|---|---|
| A1 | 100% A1 | — |
| A2 | 80% A2 | 20% A1 |
| B1 | 70% B1 | 30% A1 + A2 |
| B2 | 60% B2 | 40% A1 + A2 + B1 |

Example: at B2 with 5 words/day → 3 fresh B2 words + 2 revision words from earlier levels.

### Adding more words

Append entries to `data/vocabulary.json` following the existing format. Increment the `id` field. Restart the bot — no migrations needed.

```json
{
  "id": 1171,
  "word": "die Erfahrung",
  "base": "Erfahrung",
  "article": "die",
  "plural": "die Erfahrungen",
  "pos": "noun",
  "english": "experience",
  "example_de": "Das war eine tolle Erfahrung.",
  "example_en": "That was a great experience.",
  "level": "B1",
  "mnemonic": ""
}
```

---

## Project Structure

```
WorDe/
├── main.py                    # Entry point — starts bot and scheduler
├── setup.py                   # One-time NLTK data download
├── requirements.txt
├── worde.service              # systemd service file for Raspberry Pi
├── .env.example               # Environment variable template
├── data/
│   ├── vocabulary.json        # 1170 German words with full metadata
│   ├── worde.db               # SQLite database (auto-created on first run)
│   └── backups/               # Nightly database backups (auto-created)
│       ├── worde_2024-01-15.db
│       └── ...                # Last 7 days kept automatically
└── src/
    ├── database.py            # All SQLite operations + backup logic
    ├── vocabulary.py          # Word picker, NLTK enrichment, card formatter
    ├── scheduler.py           # APScheduler: daily delivery + nightly backup
    └── bot.py                 # All Telegram handlers
```

### What each file does

**`main.py`** — loads config, initialises the database, builds the Telegram app, registers the post-init hook that starts the scheduler and loads all user delivery jobs, then starts polling.

**`src/database.py`** — SQLite wrapper. Tables: `users` (settings + streak), `sent_words` (delivery history + quiz results per word), `active_quizzes` (live quiz state), `quiz_sessions` (history). Also contains `backup_db()` which uses SQLite's online backup API for safe hot copies.

**`src/vocabulary.py`** — loads `vocabulary.json`, picks daily words using the level-mix ratios, calls NLTK WordNet to enrich the English translation with synonyms and a definition, formats the word card string, and generates 4-option quiz choices.

**`src/scheduler.py`** — wraps APScheduler. Manages one cron job per user (their daily delivery time) and one fixed job for the nightly backup at 02:00 UTC.

**`src/bot.py`** — all Telegram command handlers and the callback query handler. Word delivery and quiz are fully separated: `send_words()` sends cards only, the quiz starts on user tap.

---

## Local Setup

### 1. Get a Telegram Bot Token

1. Open Telegram and search for **@BotFather**
2. Send `/newbot` and follow the prompts
3. Copy the token (looks like `123456789:ABCdef...`)

### 2. Configure environment

```bash
cp .env.example .env
```

Open `.env` and paste your token:

```
TELEGRAM_BOT_TOKEN=123456789:ABCdef...
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Download NLTK data (one time only)

```bash
python setup.py
```

This downloads WordNet and the Open Multilingual Wordnet from NLTK. Takes about 30 seconds.

### 5. Run the bot

```bash
python main.py
```

Open Telegram, find your bot, send `/start`.

---

## Raspberry Pi Deployment

### Recommended OS

**Ubuntu Server 24.04 LTS (64-bit)**

- Official MongoDB ARM64 packages (needed if sharing the Pi with other projects)
- Python 3.12 included
- LTS support until 2029
- Stable enough for a production trading bot or any other serious workload on the same Pi
- Flash using [Raspberry Pi Imager](https://www.raspberrypi.com/software/) → Other general-purpose OS → Ubuntu → Ubuntu Server 24.04 LTS (64-bit)

> **Why not the latest Ubuntu?** MongoDB publishes packages by codename. A brand-new release won't have official ARM64 packages on day one. Wait a few weeks after any new Ubuntu release before adopting it for a Pi running MongoDB.

### Step 1 — Copy the project to your Pi

Run this on your Windows machine (replace `<pi-ip>` with your Pi's IP address):

```bash
scp -r C:/Data/ai/WorDe pi@<pi-ip>:/home/ubuntu/worde
```

> The default user on Ubuntu Server is `ubuntu`, not `pi`.

### Step 2 — SSH into the Pi

```bash
ssh ubuntu@<pi-ip>
```

### Step 3 — Install Python and venv

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip
```

### Step 4 — Create virtual environment and install dependencies

```bash
cd /home/ubuntu/worde
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Step 5 — Download NLTK data

```bash
python setup.py
```

### Step 6 — Configure the bot token

```bash
cp .env.example .env
nano .env
```

Paste your bot token, then save: `Ctrl+X` → `Y` → `Enter`

### Step 7 — Test it manually first

```bash
python main.py
```

Open Telegram and send `/start` to your bot. When confirmed working, press `Ctrl+C`.

### Step 8 — Update the service file

The `worde.service` file uses `ubuntu` as the user. If your username differs, edit it first:

```bash
nano worde.service
# Change User=ubuntu and the two paths if needed
```

### Step 9 — Install as a systemd service

```bash
sudo cp worde.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable worde    # auto-start on boot
sudo systemctl start worde
```

### Step 10 — Verify it is running

```bash
sudo systemctl status worde
```

You should see `active (running)`.

### Step 11 — Watch live logs

```bash
sudo journalctl -u worde -f
```

Press `Ctrl+C` to stop following.

---

## Managing the Service

| Action | Command |
|---|---|
| Start | `sudo systemctl start worde` |
| Stop | `sudo systemctl stop worde` |
| Restart | `sudo systemctl restart worde` |
| Check status | `sudo systemctl status worde` |
| View live logs | `sudo journalctl -u worde -f` |
| View last 100 lines | `sudo journalctl -u worde -n 100` |
| Disable auto-start | `sudo systemctl disable worde` |

---

## Database and Backups

### What is stored

The SQLite database at `data/worde.db` contains everything needed to reconstruct a user's full learning history:

**`users` table** — one row per Telegram user

| Column | Description |
|---|---|
| `chat_id` | Telegram chat ID (primary key) |
| `words_per_day` | How many words to send daily |
| `send_time` | Delivery time in UTC (e.g. `08:00`) |
| `level` | Current CEFR level: A1, A2, B1, B2 |
| `streak` | Current daily streak count |
| `last_active` | Date of last activity (ISO format) |
| `created_at` | When the user first ran /start |

**`sent_words` table** — one row per word per user

| Column | Description |
|---|---|
| `word_id` | References vocabulary.json |
| `sent_at` | When the word was delivered |
| `quiz_shown` | Total times this word appeared in a quiz |
| `quiz_correct` | Total correct answers for this word |

This table drives both spaced repetition (unseen words first) and the `/review` command (words with lowest `quiz_correct / quiz_shown` ratio shown first).

**`active_quizzes` table** — persists live quiz state across bot restarts

**`quiz_sessions` table** — historical log of quiz sessions

### How streaks work

Every time a user receives words, `update_streak()` runs:

```
today = date.today()
last_active = user's last active date

if last_active == yesterday:  streak += 1   # chain continues
elif last_active == today:    no change      # already counted today
else:                         streak = 1    # chain broken, reset
```

### Nightly backup

Every night at **02:00 UTC** the scheduler runs a backup:

- Uses SQLite's **online backup API** — the copy is guaranteed consistent even if the bot is mid-write
- Saved to `data/backups/worde_YYYY-MM-DD.db`
- Backups older than **7 days are deleted automatically**

```
data/backups/
├── worde_2024-01-15.db   ← today
├── worde_2024-01-14.db
├── worde_2024-01-13.db
├── worde_2024-01-12.db
├── worde_2024-01-11.db
├── worde_2024-01-10.db
└── worde_2024-01-09.db   ← oldest kept (7 days)
```

To change the retention period, edit `KEEP_BACKUPS = 7` in `src/database.py`.

### Restoring from a backup

```bash
# Stop the bot
sudo systemctl stop worde

# Replace the live database with a backup
cp data/backups/worde_2024-01-14.db data/worde.db

# Restart
sudo systemctl start worde
```

### Manual backup on demand

```bash
cd /home/ubuntu/worde
source venv/bin/activate
python -c "from src.database import backup_db; backup_db()"
```

---

## Updating the Bot

When you change the code on your Windows machine:

```bash
# Copy updated files to the Pi
scp -r C:/Data/ai/WorDe ubuntu@<pi-ip>:/home/ubuntu/worde

# SSH in and restart the service
ssh ubuntu@<pi-ip>
sudo systemctl restart worde
```

If you added new Python dependencies:

```bash
source venv/bin/activate
pip install -r requirements.txt
sudo systemctl restart worde
```

---

## Configuration Reference

### `.env` file

| Variable | Description |
|---|---|
| `TELEGRAM_BOT_TOKEN` | Token from @BotFather — required |

### `src/database.py` constants

| Constant | Default | Description |
|---|---|---|
| `KEEP_BACKUPS` | `7` | Number of daily backups to retain |

### `src/vocabulary.py` constants

| Constant | Description |
|---|---|
| `REVISION_RATIO` | Dict controlling how many revision words each level gets. Edit to change the mix. |

```python
REVISION_RATIO = {
    "A1": 0.0,   # 100% A1 words
    "A2": 0.2,   # 80% A2 + 20% A1 revision
    "B1": 0.3,   # 70% B1 + 30% lower level revision
    "B2": 0.4,   # 60% B2 + 40% lower level revision
}
```

### `src/scheduler.py` — backup time

The backup runs at 02:00 UTC. To change it, edit the `CronTrigger` in `schedule_nightly_backup()`:

```python
trigger=CronTrigger(hour=2, minute=0, timezone="UTC")
#                   ^^^^^^ change this
```

### `worde.service` — important fields

| Field | Default | Description |
|---|---|---|
| `User` | `ubuntu` | OS user that runs the bot |
| `WorkingDirectory` | `/home/ubuntu/worde` | Project root |
| `ExecStart` | `/home/ubuntu/worde/venv/bin/python main.py` | Start command |
| `RestartSec` | `10` | Seconds before auto-restart on crash |

---

## Notes

- **Time zone:** All times are UTC. Germany is CET (UTC+1) in winter and CEST (UTC+2) in summer. So `07:00` UTC = `08:00` CET = `09:00` CEST.
- **Multiple users:** The bot supports multiple users out of the box. Each gets their own schedule, level, streak, and word history. All stored in the same `worde.db`.
- **Bot privacy:** By default BotFather sets bots to only respond to direct messages, which is fine for this use case.
- **Pi storage:** Each backup file is a copy of `worde.db`. For a typical user after a year of usage the database is well under 5 MB, so 7 backups use negligible space.
- **Python version:** Requires Python 3.9 or higher. Ubuntu 24.04 ships with Python 3.12.
