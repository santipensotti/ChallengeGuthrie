# Chatroom with Bots

Small Flask + HTMX chat application with multiple bots, SQLite persistence, and Ollama integration.

The app supports:
- multiple conversations
- automatic bot routing per message
- adding/removing bots from a conversation
- creating custom bots with custom system prompts
- selecting an Ollama model for each active bot

## Run the project

### 1. Copy the environment file

```bash
cp .env.example .env
```

### 2. Start the containers

```bash
docker compose up --build -d
```

### 3. Download an Ollama model

Recommended lightweight default:

```bash
docker exec -it challenge-ollama ollama pull gemma3:270m
```

Other possible options:

```bash
docker exec -it challenge-ollama ollama pull gemma3:1b
```

```bash
docker exec -it challenge-ollama ollama pull llama3.2
```

### 4. If you use a different model

Update `OLLAMA_DEFAULT_MODEL` in `.env`.

Example:

```env
OLLAMA_DEFAULT_MODEL=gemma3:1b
```

### 5. Open the app

Go to:

```text
http://localhost:5000
```

## Notes

* The Ollama container starts without models, so you must pull one before using the chat.
* The default model in `.env.example` is `gemma3:270m`.
* If you change the model, make sure the same model is downloaded in the Ollama container.

