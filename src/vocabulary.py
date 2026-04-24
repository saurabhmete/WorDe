from __future__ import annotations

import json
import random
from pathlib import Path

try:
    import nltk
    from nltk.corpus import wordnet as wn
    _NLTK_READY = False

    def _ensure_nltk():
        global _NLTK_READY
        if _NLTK_READY:
            return
        for pkg in ("wordnet", "omw-1.4"):
            try:
                nltk.data.find(f"corpora/{pkg}")
            except LookupError:
                nltk.download(pkg, quiet=True)
        _NLTK_READY = True

except ImportError:
    wn = None
    def _ensure_nltk(): pass


VOCAB_PATH = Path(__file__).parent.parent / "data" / "vocabulary.json"
_VOCAB: list[dict] = []


def _load():
    global _VOCAB
    if not _VOCAB:
        with open(VOCAB_PATH, encoding="utf-8") as f:
            _VOCAB = json.load(f)
    return _VOCAB


def get_all() -> list[dict]:
    return _load()


def get_by_id(word_id: int) -> dict | None:
    for w in _load():
        if w["id"] == word_id:
            return w
    return None


def get_by_ids(word_ids: list[int]) -> list[dict]:
    id_set = set(word_ids)
    return [w for w in _load() if w["id"] in id_set]


def get_by_level(level: str) -> list[dict]:
    return [w for w in _load() if w["level"] == level]


LEVEL_ORDER = ["A1", "A2", "B1", "B2"]

# What fraction of daily words come from lower levels as revision.
# A1 has no prior levels so no revision. B2 gets 40% revision words.
REVISION_RATIO = {
    "A1": 0.0,
    "A2": 0.2,
    "B1": 0.3,
    "B2": 0.4,
}


def _levels_below(level: str) -> list[str]:
    idx = LEVEL_ORDER.index(level) if level in LEVEL_ORDER else 0
    return LEVEL_ORDER[:idx]


def pick_daily_words(
    sent_ids: set[int], level: str, n: int
) -> list[dict]:
    """
    Pick n words split between the user's current level and revision words
    from lower levels.

    Example for B2 with n=5:
      - 3 new B2 words  (60%)
      - 2 revision words from A1/A2/B1  (40%)
    """
    ratio = REVISION_RATIO.get(level, 0.0)
    n_revision = round(n * ratio)
    n_main = n - n_revision

    all_words = _load()

    # ── main level words (unseen first, loop if exhausted) ──────────────────
    main_unseen = [w for w in all_words if w["level"] == level and w["id"] not in sent_ids]
    if len(main_unseen) < n_main:
        main_unseen = [w for w in all_words if w["level"] == level]
    random.shuffle(main_unseen)
    main_picks = main_unseen[:n_main]

    # ── revision words from lower levels (random, seen or unseen) ───────────
    revision_picks: list[dict] = []
    if n_revision > 0:
        below = _levels_below(level)
        revision_pool = [w for w in all_words if w["level"] in below]
        random.shuffle(revision_pool)
        revision_picks = revision_pool[:n_revision]

    combined = main_picks + revision_picks
    random.shuffle(combined)
    return combined


def get_english_synonyms(english_word: str) -> list[str]:
    """Return up to 4 English synonyms via NLTK WordNet."""
    if wn is None:
        return []
    try:
        _ensure_nltk()
        synonyms: set[str] = set()
        for syn in wn.synsets(english_word):
            for lemma in syn.lemmas():
                name = lemma.name().replace("_", " ")
                if name.lower() != english_word.lower():
                    synonyms.add(name)
            if len(synonyms) >= 4:
                break
        return list(synonyms)[:4]
    except Exception:
        return []


def get_english_definition(english_word: str) -> str:
    """Return the first WordNet definition for the English translation."""
    if wn is None:
        return ""
    try:
        _ensure_nltk()
        synsets = wn.synsets(english_word)
        if synsets:
            return synsets[0].definition()
    except Exception:
        pass
    return ""


def format_word_card(word: dict, index: int = 1, total: int = 1) -> str:
    """
    Build the Telegram card for a single vocabulary word.
    Learning German through English — everything explained in English.
    """
    lines: list[str] = []

    # Header
    if total > 1:
        lines.append(f"📖 *Word {index}/{total}*")
    else:
        lines.append(f"📖 *Word of the Day*")
    lines.append("")

    # German word
    if word.get("article"):
        lines.append(f"🇩🇪 *{word['word']}*")
        lines.append(f"   Article: *{word['article']}* \\| Plural: *{word.get('plural') or '—'}*")
    else:
        lines.append(f"🇩🇪 *{word['word']}*")

    lines.append(f"   Type: _{word.get('pos', '').capitalize()}_")
    lines.append("")

    # English translation
    lines.append(f"🇬🇧 *English:* {word['english']}")

    # NLTK enrichment
    synonyms = get_english_synonyms(word["english"])
    if synonyms:
        lines.append(f"   _Synonyms: {', '.join(synonyms)}_")

    definition = get_english_definition(word["english"])
    if definition:
        lines.append(f"   _Definition: {definition}_")

    lines.append("")

    # Example
    lines.append(f"💬 *Example:*")
    lines.append(f"   {word['example_de']}")
    lines.append(f"   _{word['example_en']}_")
    lines.append("")

    # Mnemonic
    if word.get("mnemonic"):
        lines.append(f"💡 *Memory tip:* {word['mnemonic']}")
        lines.append("")

    # Level badge
    level_emoji = {"A1": "🟢", "A2": "🟡", "B1": "🟠", "B2": "🔴"}.get(word["level"], "⚪")
    lines.append(f"Level: {level_emoji} {word['level']}")

    return "\n".join(lines)


def make_quiz_options(correct_word: dict, all_words: list[dict]) -> list[str]:
    """Return 4 English translation options (1 correct + 3 distractors)."""
    distractors = [
        w["english"]
        for w in all_words
        if w["id"] != correct_word["id"] and w["pos"] == correct_word["pos"]
    ]
    if len(distractors) < 3:
        distractors = [w["english"] for w in all_words if w["id"] != correct_word["id"]]
    random.shuffle(distractors)
    options = [correct_word["english"]] + distractors[:3]
    random.shuffle(options)
    return options


def make_quiz_options_reverse(correct_word: dict, all_words: list[dict]) -> list[str]:
    """Return 4 German word options for English→German direction (1 correct + 3 distractors)."""
    distractors = [
        w["word"]
        for w in all_words
        if w["id"] != correct_word["id"] and w["pos"] == correct_word["pos"]
    ]
    if len(distractors) < 3:
        distractors = [w["word"] for w in all_words if w["id"] != correct_word["id"]]
    random.shuffle(distractors)
    options = [correct_word["word"]] + distractors[:3]
    random.shuffle(options)
    return options
