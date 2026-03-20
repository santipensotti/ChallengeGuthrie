import re

from .config import Config


TOKEN_RE = re.compile(r"[a-z0-9_]{2,}", re.IGNORECASE)


def tokenize(text: str) -> list[str]:
    """Simple tokenizer for deterministic routing."""
    return TOKEN_RE.findall((text or "").lower())


def score_bot(conversation_bot, user_message: str) -> int:
    """Score a bot based on token overlap with the user message."""
    bot = conversation_bot.bot
    bot_text = f"{bot.name} {bot.role or ''} {bot.system_prompt or ''}"

    message_tokens = set(tokenize(user_message))
    bot_tokens = set(tokenize(bot_text))

    return sum(1 for token in message_tokens if token in bot_tokens)


def choose_bot_for_message(conversation_bots: list, user_message: str):
    """
    Return the selected active ConversationBot.

    If the best score is below ROUTER_MIN_SCORE, fall back to the first active bot
    ordered by id so the app always returns a response.
    """
    if not conversation_bots:
        raise ValueError("No active bots available.")

    scored = [(cb, score_bot(cb, user_message)) for cb in conversation_bots]
    scored.sort(key=lambda item: (-item[1], item[0].id))

    best_bot, best_score = scored[0]

    if best_score < Config.ROUTER_MIN_SCORE:
        return min(conversation_bots, key=lambda cb: cb.id)

    return best_bot