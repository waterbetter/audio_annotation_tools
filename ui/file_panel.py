"""文件浏览面板：递归扫描目录，显示 user_id/session 树"""
import os
import re
from PySide6.QtWidgets import QWidget, QVBoxLayout, QTreeWidget, QTreeWidgetItem, QLabel
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QIcon, QFont


def _natural_key(s: str):
    """自然排序 key，使 user10 < user11 < user100"""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r'(\d+)', s)]


class FilePanel(QWidget):
    # 信号：选中某个 session 目录
    sessionSelected = Signal(str)  # session 目录的完整路径

    def __init__(self, parent=None):
        super().__init__(parent)
        self._root_dir: str = ""
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        label = QLabel("文件列表")
        font = QFont()
        font.setBold(True)
        label.setFont(font)
        layout.addWidget(label)

        self._tree = QTreeWidget()
        self._tree.setHeaderHidden(True)
        self._tree.setIndentation(16)
        self._tree.itemDoubleClicked.connect(self._on_item_double_clicked)
        self._tree.itemClicked.connect(self._on_item_clicked)
        layout.addWidget(self._tree)

    def load_directory(self, root_dir: str):
        self._root_dir = root_dir
        self._tree.clear()
        if not os.path.isdir(root_dir):
            return

        root_item = QTreeWidgetItem(self._tree, [os.path.basename(root_dir)])
        root_item.setData(0, Qt.UserRole, None)
        root_item.setExpanded(True)

        # 扫描 user_id 子目录（自然排序）
        for user_id in sorted(os.listdir(root_dir), key=_natural_key):
            user_path = os.path.join(root_dir, user_id)
            if not os.path.isdir(user_path) or user_id.startswith("."):
                continue
            user_item = QTreeWidgetItem(root_item, [f"用户 {user_id}"])
            user_item.setData(0, Qt.UserRole, None)
            user_item.setExpanded(True)

            session_paths = []  # 用于检查用户是否全部完成

            # 扫描 session 子目录（自然排序）
            for session in sorted(os.listdir(user_path), key=_natural_key):
                session_path = os.path.join(user_path, session)
                if not os.path.isdir(session_path) or session.startswith("."):
                    continue
                has_wav = os.path.exists(os.path.join(session_path, "source.wav"))
                has_stamp = os.path.exists(os.path.join(session_path, "stamp.txt"))
                is_annotated = os.path.exists(os.path.join(session_path, "stamp_manual.txt"))
                label = session
                if has_stamp:
                    try:
                        with open(os.path.join(session_path, "stamp.txt")) as f:
                            count = sum(1 for l in f if l.strip() and len(l.strip().split("\t")) >= 3)
                        label = f"{session}  [{count}]"
                    except Exception:
                        pass
                if is_annotated:
                    label = "★ " + label
                session_item = QTreeWidgetItem(user_item, [label])
                session_item.setData(0, Qt.UserRole, session_path)
                if not has_wav:
                    session_item.setDisabled(True)
                session_paths.append(session_path)

            # 若该用户下所有 session 均已标注，用户节点也加 ★
            if session_paths and all(
                os.path.exists(os.path.join(p, "stamp_manual.txt")) for p in session_paths
            ):
                user_item.setText(0, "★ 用户 " + user_id)

    def _on_item_clicked(self, item: QTreeWidgetItem, column: int):
        path = item.data(0, Qt.UserRole)
        if path:
            self.sessionSelected.emit(path)

    def _on_item_double_clicked(self, item: QTreeWidgetItem, column: int):
        path = item.data(0, Qt.UserRole)
        if path:
            self.sessionSelected.emit(path)

    def mark_annotated(self, session_path: str):
        """将某 session 标记为已标注（显示星标），并检查用户节点是否全部完成"""
        it = self._find_item(session_path)
        if it:
            text = it.text(0)
            if not text.startswith("★ "):
                it.setText(0, "★ " + text)
            # 检查父用户节点是否全部完成
            parent = it.parent()
            if parent and parent.data(0, Qt.UserRole) is None:
                all_done = all(
                    parent.child(i).text(0).startswith("★ ")
                    for i in range(parent.childCount())
                    if parent.child(i).data(0, Qt.UserRole) is not None
                )
                if all_done:
                    u_text = parent.text(0)
                    if not u_text.startswith("★ "):
                        parent.setText(0, "★ " + u_text)

    def _find_item(self, session_path: str) -> QTreeWidgetItem:
        def search(parent: QTreeWidgetItem):
            for i in range(parent.childCount()):
                child = parent.child(i)
                if child.data(0, Qt.UserRole) == session_path:
                    return child
                result = search(child)
                if result:
                    return result
            return None
        root = self._tree.invisibleRootItem()
        for i in range(root.childCount()):
            result = search(root.child(i))
            if result:
                return result
        return None
