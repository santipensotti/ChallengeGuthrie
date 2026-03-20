from dataclasses import dataclass
from datetime import datetime

from flask import Blueprint, abort, jsonify, render_template, request

from .config import Config
from .models import Bot, Conversation, ConversationBot, Message, db
from .ollama_client import OllamaError, generate_chat, list_models
from .router import choose_bot_for_message

bp = Blueprint("main", __name__)


@dataclass(frozen=True)
class RenderedMessage:
    bot_name: str
    created_at: datetime
    content: str


def _render_messages(messages: list[Message]) -> list[RenderedMessage]:
    rendered = []
    for message in messages:
        if message.sender_type == "user":
            bot_name = "You"
        else:
            bot_name = message.bot.name if message.bot is not None else "Bot"

        rendered.append(
            RenderedMessage(
                bot_name=bot_name,
                created_at=message.created_at,
                content=message.content,
            )
        )
    return rendered


def _get_conversation_or_404(conversation_id: int) -> Conversation:
    conversation = db.session.get(Conversation, conversation_id)
    if conversation is None:
        abort(404, "Conversation not found.")
    return conversation


def _get_or_create_initial_conversation() -> list[Conversation]:
    conversations = Conversation.query.order_by(Conversation.created_at.desc()).all()

    if conversations:
        return conversations

    conversation = Conversation(name="Conversation 1", created_at=datetime.utcnow())
    db.session.add(conversation)
    db.session.commit()

    email_bot = Bot.query.filter_by(name="EmailBot").first()
    if email_bot is not None:
        db.session.add(
            ConversationBot(
                conversation_id=conversation.id,
                bot_id=email_bot.id,
                active=True,
                model=Config.OLLAMA_DEFAULT_MODEL,
            )
        )
        db.session.commit()

    return Conversation.query.order_by(Conversation.created_at.desc()).all()


def _get_models_for_ui() -> list[str]:
    try:
        return list_models()
    except Exception:
        return [Config.OLLAMA_DEFAULT_MODEL] if Config.OLLAMA_DEFAULT_MODEL else []


def _render_bots_panel(conversation_id: int) -> str:
    _get_conversation_or_404(conversation_id)

    active_conversation_bots = (
        ConversationBot.query.filter_by(conversation_id=conversation_id, active=True)
        .join(Bot)
        .order_by(Bot.name.asc())
        .all()
    )

    all_bots = Bot.query.order_by(Bot.name.asc()).all()
    models = _get_models_for_ui()

    return render_template(
        "partials/bots_panel.html",
        conversation_id=conversation_id,
        active_conversation_bots=active_conversation_bots,
        all_bots=all_bots,
        models=models,
    )


def _load_messages(conversation_id: int) -> list[RenderedMessage]:
    messages = (
        Message.query.filter_by(conversation_id=conversation_id)
        .order_by(Message.created_at.asc())
        .all()
    )
    return _render_messages(messages)


@bp.get("/")
def index():
    conversations = _get_or_create_initial_conversation()
    active_conversation_id = conversations[0].id
    messages = _load_messages(active_conversation_id)

    return render_template(
        "index.html",
        conversations=conversations,
        active_conversation_id=active_conversation_id,
        messages=messages,
    )


@bp.get("/models")
def models():
    return jsonify({"models": _get_models_for_ui()})


@bp.get("/messages")
def get_messages():
    conversation_id = request.args.get("conversation_id", type=int)
    if not conversation_id:
        abort(400, "conversation_id is required.")

    _get_conversation_or_404(conversation_id)
    messages = _load_messages(conversation_id)
    return render_template("partials/messages.html", messages=messages)


@bp.post("/message")
def post_message():
    user_text = (request.form.get("message") or "").strip()
    conversation_id = request.form.get("conversation_id", type=int)

    if not user_text:
        abort(400, "message is required.")
    if not conversation_id:
        abort(400, "conversation_id is required.")

    conversation = _get_conversation_or_404(conversation_id)

    user_message = Message(
        conversation_id=conversation.id,
        bot_id=None,
        sender_type="user",
        content=user_text,
        created_at=datetime.utcnow(),
    )
    db.session.add(user_message)
    db.session.flush()

    active_conversation_bots = (
        ConversationBot.query.filter_by(conversation_id=conversation.id, active=True)
        .join(Bot)
        .all()
    )

    if not active_conversation_bots:
        email_bot = Bot.query.filter_by(name="EmailBot").first()
        if email_bot is None:
            abort(500, "Default bot EmailBot does not exist.")

        fallback_cb = ConversationBot(
            conversation_id=conversation.id,
            bot_id=email_bot.id,
            active=True,
            model=Config.OLLAMA_DEFAULT_MODEL,
        )
        db.session.add(fallback_cb)
        db.session.flush()
        active_conversation_bots = [fallback_cb]

    chosen_conversation_bot = choose_bot_for_message(active_conversation_bots, user_text)
    chosen_bot = chosen_conversation_bot.bot
    model = chosen_conversation_bot.model or Config.OLLAMA_DEFAULT_MODEL

    history_rows = (
        Message.query.filter(
            Message.conversation_id == conversation.id,
            Message.id != user_message.id,
        )
        .order_by(Message.created_at.desc())
        .limit(20)
        .all()
    )
    history_rows.reverse()

    history = []
    for item in history_rows:
        role = "user" if item.sender_type == "user" else "assistant"
        history.append({"role": role, "content": item.content})

    try:
        bot_response = generate_chat(
            model=model,
            system_prompt=chosen_bot.system_prompt,
            user_message=user_text,
            history=history,
        )
    except OllamaError as exc:
        bot_response = f"Sorry, I could not generate a response right now. ({exc})"

    bot_message = Message(
        conversation_id=conversation.id,
        bot_id=chosen_bot.id,
        sender_type="bot",
        content=bot_response,
        created_at=datetime.utcnow(),
    )
    db.session.add(bot_message)
    db.session.commit()

    messages = _load_messages(conversation.id)
    return render_template("partials/messages.html", messages=messages)


@bp.get("/conversations")
def get_conversations():
    conversations = Conversation.query.order_by(Conversation.created_at.desc()).all()
    return jsonify(
        {
            "conversations": [
                {"id": conversation.id, "name": conversation.name}
                for conversation in conversations
            ]
        }
    )


@bp.post("/conversations")
def create_conversation():
    count = Conversation.query.count()
    name = (request.form.get("name") or "").strip() or f"Conversation {count + 1}"

    conversation = Conversation(name=name, created_at=datetime.utcnow())
    db.session.add(conversation)
    db.session.commit()

    email_bot = Bot.query.filter_by(name="EmailBot").first()
    if email_bot is not None:
        db.session.add(
            ConversationBot(
                conversation_id=conversation.id,
                bot_id=email_bot.id,
                active=True,
                model=Config.OLLAMA_DEFAULT_MODEL,
            )
        )
        db.session.commit()

    if request.headers.get("HX-Request") == "true":
        conversations = Conversation.query.order_by(Conversation.created_at.desc()).all()
        return render_template(
            "partials/conversation_select_options.html",
            conversations=conversations,
            selected_id=conversation.id,
        )

    return jsonify({"conversation_id": conversation.id, "name": conversation.name})


@bp.get("/conversation_bots")
def get_conversation_bots():
    conversation_id = request.args.get("conversation_id", type=int)
    if not conversation_id:
        abort(400, "conversation_id is required.")

    _get_conversation_or_404(conversation_id)

    conversation_bots = (
        ConversationBot.query.filter_by(conversation_id=conversation_id)
        .join(Bot)
        .order_by(ConversationBot.id.asc())
        .all()
    )

    return jsonify(
        {
            "conversation_bots": [
                {
                    "conversation_bot_id": cb.id,
                    "bot_id": cb.bot_id,
                    "active": cb.active,
                    "name": cb.bot.name,
                    "role": cb.bot.role,
                    "model": cb.model,
                }
                for cb in conversation_bots
            ]
        }
    )


@bp.get("/conversation_bots_fragment")
def get_conversation_bots_fragment():
    conversation_id = request.args.get("conversation_id", type=int)
    if not conversation_id:
        abort(400, "conversation_id is required.")
    return _render_bots_panel(conversation_id)


@bp.post("/conversation_bots/add")
def add_bot_to_conversation():
    conversation_id = request.form.get("conversation_id", type=int)
    bot_id = request.form.get("bot_id", type=int)

    if not conversation_id or not bot_id:
        abort(400, "conversation_id and bot_id are required.")

    _get_conversation_or_404(conversation_id)

    conversation_bot = ConversationBot.query.filter_by(
        conversation_id=conversation_id,
        bot_id=bot_id,
    ).first()

    if conversation_bot is None:
        conversation_bot = ConversationBot(
            conversation_id=conversation_id,
            bot_id=bot_id,
            active=True,
        )
        db.session.add(conversation_bot)
    else:
        conversation_bot.active = True

    model = (request.form.get("model") or "").strip()
    if model:
        conversation_bot.model = model

    db.session.commit()
    return _render_bots_panel(conversation_id)


@bp.post("/conversation_bots/remove")
def remove_bot_from_conversation():
    conversation_id = request.form.get("conversation_id", type=int)
    bot_id = request.form.get("bot_id", type=int)

    if not conversation_id or not bot_id:
        abort(400, "conversation_id and bot_id are required.")

    conversation_bot = ConversationBot.query.filter_by(
        conversation_id=conversation_id,
        bot_id=bot_id,
    ).first()

    if conversation_bot is not None:
        db.session.delete(conversation_bot)
        db.session.commit()

    return _render_bots_panel(conversation_id)


@bp.post("/conversation_bots/model")
def update_conversation_bot_model():
    conversation_bot_id = request.form.get("conversation_bot_id", type=int)
    model = (request.form.get("model") or "").strip()

    if not conversation_bot_id or not model:
        abort(400, "conversation_bot_id and model are required.")

    conversation_bot = db.session.get(ConversationBot, conversation_bot_id)
    if conversation_bot is None:
        abort(404, "Conversation bot not found.")

    conversation_bot.model = model
    db.session.commit()

    return _render_bots_panel(conversation_bot.conversation_id)


@bp.post("/bots")
def create_bot():
    name = (request.form.get("name") or "").strip()
    role = (request.form.get("role") or "").strip()
    system_prompt = (request.form.get("system_prompt") or "").strip()

    if not name or not system_prompt:
        abort(400, "name and system_prompt are required.")

    existing = Bot.query.filter_by(name=name).first()
    if existing is not None:
        abort(409, "A bot with that name already exists.")

    bot = Bot(
        name=name,
        role=role,
        system_prompt=system_prompt,
        created_at=datetime.utcnow(),
    )
    db.session.add(bot)
    db.session.commit()

    conversation_id = request.form.get("conversation_id", type=int)
    if conversation_id is None:
        latest_conversation = Conversation.query.order_by(Conversation.created_at.desc()).first()
        conversation_id = latest_conversation.id if latest_conversation else None

    if conversation_id is None:
        return jsonify({"ok": True, "bot_id": bot.id, "name": bot.name})

    return _render_bots_panel(conversation_id)