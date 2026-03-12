"""全局字段配置：~/.audio_annotation/fields_config.json"""
import json
import os
from typing import List, Dict

CONFIG_DIR = os.path.expanduser("~/.audio_annotation")
CONFIG_PATH = os.path.join(CONFIG_DIR, "fields_config.json")

DEFAULT_FIELDS = [
    {
        "name": "value_level",
        "label": "价值等级",
        "options": ["2（有优化价值）", "1（一般价值）", "0（无价值）"]
    },
    {
        "name": "bg_type",
        "label": "背景类型",
        "options": ["安静背景", "噪声背景", "人声背景"]
    },
    {
        "name": "scene",
        "label": "场景",
        "options": ["开放空间", "混响环境"]
    },
    {
        "name": "text_type",
        "label": "文本类型",
        "options": ["单句", "短文本对话", "长文本对话", "短 + 长文本对话"]
    },
    {
        "name": "wearer_voice",
        "label": "佩戴者语音",
        "options": ["男", "女", "无"]
    },
    {
        "name": "other_voice",
        "label": "第二对话人语音",
        "options": ["有", "无"]
    },
    {
        "name": "language",
        "label": "语言",
        "options": ["中文", "外语", "无"]
    }
]


class FieldsConfig:
    def __init__(self):
        self.fields: List[Dict] = []
        self.load()

    def load(self):
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.fields = data.get("fields", [])
                return
            except (json.JSONDecodeError, KeyError):
                pass
        self.fields = [dict(f) for f in DEFAULT_FIELDS]
        self.save()

    def save(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"fields": self.fields}, f, ensure_ascii=False, indent=2)

    def add_field(self, name: str, label: str, options: List[str] = None):
        if not any(f["name"] == name for f in self.fields):
            self.fields.append({"name": name, "label": label, "options": options or []})
            self.save()

    def remove_field(self, name: str):
        self.fields = [f for f in self.fields if f["name"] != name]
        self.save()

    def update_field(self, name: str, label: str = None, options: List[str] = None):
        for f in self.fields:
            if f["name"] == name:
                if label is not None:
                    f["label"] = label
                if options is not None:
                    f["options"] = options
                self.save()
                return

    def get_field(self, name: str) -> Dict:
        for f in self.fields:
            if f["name"] == name:
                return f
        return {}
