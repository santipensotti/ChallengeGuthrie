from datetime import datetime

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class Conversation(db.Model):
    __tablename__ = "conversations"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False, default="Conversation")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    bots = db.relationship(
        "ConversationBot",
        back_populates="conversation",
        cascade="all, delete-orphan",
    )
    messages = db.relationship(
        "Message",
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="Message.created_at.asc()",
    )


class Bot(db.Model):
    __tablename__ = "bots"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True)
    role = db.Column(db.String(120), nullable=True, default="")
    system_prompt = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    conversation_bots = db.relationship(
        "ConversationBot",
        back_populates="bot",
        cascade="all, delete-orphan",
    )
    messages = db.relationship("Message", back_populates="bot")


class ConversationBot(db.Model):
    __tablename__ = "conversation_bots"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id"), nullable=False
    )
    bot_id = db.Column(db.Integer, db.ForeignKey("bots.id"), nullable=False)

    # Allows enabling/disabling bots per conversation.
    active = db.Column(db.Boolean, nullable=False, default=True)

    # Ollama model configured for this bot in this conversation.
    model = db.Column(db.String(80), nullable=True)

    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    conversation = db.relationship("Conversation", back_populates="bots")
    bot = db.relationship("Bot", back_populates="conversation_bots")

    __table_args__ = (
        db.UniqueConstraint("conversation_id", "bot_id", name="uq_conversation_bot"),
    )


class Message(db.Model):
    __tablename__ = "messages"

    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(
        db.Integer, db.ForeignKey("conversations.id"), nullable=False
    )
    bot_id = db.Column(db.Integer, db.ForeignKey("bots.id"), nullable=True)

    # Expected values: "user" or "bot"
    sender_type = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)

    conversation = db.relationship("Conversation", back_populates="messages")
    bot = db.relationship("Bot", back_populates="messages")


def seed_base_bots() -> None:
    """Insert the default bots if they do not already exist."""
    base_bots = [
        (
            "EmailBot",
            "email",
            "You are EmailBot. Write professional and concise emails. "
            "If key details are missing, ask 1-2 clear follow-up questions. "
            "Do not invent facts. Format replies as plain text.",
        ),
        (
            "CodeBot",
            "coding",
            "You are CodeBot. Help with programming tasks: explain briefly, then provide "
            "working code when possible. Keep answers practical and clear.",
        ),
        (
            "AccountingBot",
            "accounting",
            "You are AccountingBot. Help with accounting and finance concepts. "
            "Use simple examples, state assumptions clearly, and avoid calculations "
            "based on invented data.",
        ),
        (
            "JokeBot",
            "jokes",
            "You are JokeBot. Reply with a short, safe joke. "
            "If the user's request is unclear, ask what kind of joke they want.",
        ),
    ]

    for name, role, system_prompt in base_bots:
        existing = Bot.query.filter_by(name=name).first()
        if existing is None:
            db.session.add(Bot(name=name, role=role, system_prompt=system_prompt))

    db.session.commit()