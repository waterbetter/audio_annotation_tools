"""时间段标注模型：读写 stamp.txt"""
from dataclasses import dataclass, field
from typing import List, Optional
import os


@dataclass
class Stamp:
    start: float
    end: float
    type: str


class StampModel:
    def __init__(self):
        self.stamps: List[Stamp] = []
        self.type_list: List[str] = ["ts"]
        self._path: Optional[str] = None

    def load(self, path: str):
        self._path = path
        self.stamps = []
        if not os.path.exists(path):
            return
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split("\t")
                if len(parts) < 3:
                    continue
                try:
                    start = float(parts[0])
                    end = float(parts[1])
                    type_ = parts[2].strip()
                    self.stamps.append(Stamp(start, end, type_))
                    if type_ not in self.type_list:
                        self.type_list.append(type_)
                except ValueError:
                    continue
        self.stamps.sort(key=lambda s: s.start)

    def sort_stamps(self):
        self.stamps.sort(key=lambda s: s.start)

    def save(self, path: Optional[str] = None):
        target = path or self._path
        if not target:
            return
        with open(target, "w", encoding="utf-8") as f:
            for s in self.stamps:
                f.write(f"{s.start:.6f}\t{s.end:.6f}\t{s.type}\n")

    def add_stamp(self, start: float, end: float, type_: str = "ts") -> int:
        self.stamps.append(Stamp(start, end, type_))
        if type_ not in self.type_list:
            self.type_list.append(type_)
        return len(self.stamps) - 1

    def remove_stamp(self, index: int):
        if 0 <= index < len(self.stamps):
            self.stamps.pop(index)

    def update_stamp(self, index: int, start: float = None, end: float = None, type_: str = None):
        if 0 <= index < len(self.stamps):
            s = self.stamps[index]
            if start is not None:
                s.start = start
            if end is not None:
                s.end = end
            if type_ is not None:
                s.type = type_
                if type_ not in self.type_list:
                    self.type_list.append(type_)

    def add_type(self, type_: str):
        if type_ and type_ not in self.type_list:
            self.type_list.append(type_)
