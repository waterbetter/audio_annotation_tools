"""description.txt 读写：解析元数据，追加/更新自定义标注字段"""
import os
import re
from typing import Dict, Optional

# 原始元数据 key，只读展示
READONLY_KEYS = {"user_id", "session_id", "time", "duration_seconds"}
_LINE_RE = re.compile(r'^"([^"]+)":\s*"([^"]*)"')


class DescriptionModel:
    def __init__(self):
        self._path: Optional[str] = None
        self.metadata: Dict[str, str] = {}    # 只读元数据
        self.annotations: Dict[str, str] = {} # 可编辑标注字段

    def load(self, path: str):
        self._path = path
        self.metadata = {}
        self.annotations = {}
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                m = _LINE_RE.match(line.strip())
                if m:
                    key, value = m.group(1), m.group(2)
                    if key in READONLY_KEYS:
                        self.metadata[key] = value
                    else:
                        self.annotations[key] = value

    def set_annotation(self, key: str, value: str):
        """设置标注字段值（内存中，需调用 save() 持久化）"""
        if key not in READONLY_KEYS:
            self.annotations[key] = value

    def save(self, path: Optional[str] = None):
        target = path or self._path
        if not target:
            return
        # 读取原始文件行（保留只读字段的原始格式）
        lines = []
        if os.path.exists(target):
            with open(target, "r", encoding="utf-8") as f:
                lines = f.readlines()

        # 更新已有的 annotation 行
        updated_keys = set()
        new_lines = []
        for line in lines:
            m = _LINE_RE.match(line.strip())
            if m:
                key = m.group(1)
                if key in self.annotations:
                    new_lines.append(f'"{key}": "{self.annotations[key]}"\n')
                    updated_keys.add(key)
                    continue
            new_lines.append(line)

        # 追加新字段
        for key, value in self.annotations.items():
            if key not in updated_keys:
                new_lines.append(f'"{key}": "{value}"\n')

        with open(target, "w", encoding="utf-8") as f:
            f.writelines(new_lines)
