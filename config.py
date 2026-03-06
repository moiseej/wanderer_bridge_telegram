import configparser
import os
from pathlib import Path


class Config:
    def __init__(self, config_path):
        config_path = Path(config_path)

        if not config_path.exists():
            raise FileNotFoundError(f"Config file not found: {config_path}")

        self.parser = configparser.ConfigParser(inline_comment_prefixes=("#", ";"))
        self.parser.read(config_path, encoding="utf-8")
        self._load_telegram()
        self._load_wanderer()

    def _load_telegram(self):
        tg = self.parser["telegram"]

        self.TOKEN = self._resolve_env_value(tg.get("token"), "telegram.token")
        if not self.TOKEN:
            raise ValueError("telegram.token is not set")

        self.CHAT_ID = tg.getint("chat_id")
        self.ADMIN_IDS = self._parse_admin_ids(tg.get("admin_ids", ""))
        self.TOPIC_IDS = {f"/{key}": int(value) for key, value in self.parser["topics"].items()}

    def _load_wanderer(self):
        wanderer = self.parser["wanderer"]

        self.WANDERER_BASE_URL = wanderer.get("base_url", "https://wanderer.ltd").rstrip("/")
        if not self.WANDERER_BASE_URL:
            raise ValueError("wanderer.base_url is not set")

        self.WANDERER_MAP_ID = wanderer.get("map_id")
        if not self.WANDERER_MAP_ID:
            raise ValueError("wanderer.map_id is not set")

        self.WANDERER_API_TOKEN = self._resolve_env_value(
            wanderer.get("api_token"),
            "wanderer.api_token",
        )
        if not self.WANDERER_API_TOKEN:
            raise ValueError("wanderer.api_token is not set")

        self.WANDERER_EVENT_TYPE = wanderer.get("event_type")
        if not self.WANDERER_EVENT_TYPE:
            raise ValueError("wanderer.event_type is not set")

    @staticmethod
    def _resolve_env_value(raw_value, field_name):
        if raw_value is None:
            return None

        value = raw_value.strip()
        if value.startswith("${") and value.endswith("}"):
            env_name = value[2:-1].strip()
            if not env_name:
                raise ValueError(f"{field_name} has invalid env placeholder")

            env_value = os.getenv(env_name)
            if not env_value:
                raise ValueError(f"{field_name} expects env var {env_name} to be set")
            return env_value

        return value

    @staticmethod
    def _parse_admin_ids(raw_value):
        admin_ids = []
        for value in raw_value.split(","):
            clean_value = value.strip()
            if not clean_value:
                continue
            admin_ids.append(int(clean_value))
        return admin_ids
