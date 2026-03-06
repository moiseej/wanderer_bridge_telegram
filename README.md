# Wanderer Bridge

This service reads `rally_point_added` events from Wanderer SSE
and posts them to Telegram (yellow topic from config).

## Requirements

- Docker and Docker Compose
- Config file `wanderer_bridge.conf` in this directory
- Environment file `.env` with tokens

## Server setup

Run on your server:

```bash
mkdir -p ~/services
cd ~/services
git clone https://github.com/moiseej/wanderer_bridge_telegram.git
cd wanderer_bridge_telegram
```

## Environment

Create `.env` in this directory:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
WANDERER_API_TOKEN=your_wanderer_api_token
```

## Config example

Create `wanderer_bridge.conf` in this directory:

```ini
[telegram]
token = ${TELEGRAM_BOT_TOKEN}
chat_id = -1000000000000
admin_ids = 123456789

[topics]
y = 1

[wanderer]
base_url = https://your-domain
map_id = your-map-id
api_token = ${WANDERER_API_TOKEN}
event_type = rally_point_added #available options can be found in the Wanderer API documentation: https://wanderer.ltd/news/webhooks
```

`base_url` can include a custom port, for example: `http://your-host:8000`.

## Run

```bash
docker compose up -d --build
```

Run this command from the `wanderer_bridge_telegram` directory.

## Stop

```bash
docker compose down
```
