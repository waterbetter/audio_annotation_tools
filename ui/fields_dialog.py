"""字段管理对话框：增删字段、增删选项"""
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QListWidgetItem,
    QPushButton, QLabel, QLineEdit, QInputDialog, QMessageBox,
    QSplitter, QWidget, QFormLayout
)
from PySide6.QtCore import Qt, Signal
from core.fields_config import FieldsConfig


class FieldsDialog(QDialog):
    configChanged = Signal()  # 配置发生变化时触发

    def __init__(self, fields_config: FieldsConfig, parent=None):
        super().__init__(parent)
        self._config = fields_config
        self.setWindowTitle("管理标注字段配置")
        self.setMinimumSize(560, 400)
        self._setup_ui()
        self._load_fields()

    def _setup_ui(self):
        layout = QVBoxLayout(self)

        splitter = QSplitter(Qt.Horizontal)

        # 左侧：字段列表
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        left_layout.addWidget(QLabel("字段列表"))
        self._field_list = QListWidget()
        self._field_list.currentRowChanged.connect(self._on_field_selected)
        left_layout.addWidget(self._field_list)
        btn_row = QHBoxLayout()
        self._btn_add_field = QPushButton("+ 添加字段")
        self._btn_del_field = QPushButton("− 删除字段")
        self._btn_add_field.clicked.connect(self._on_add_field)
        self._btn_del_field.clicked.connect(self._on_del_field)
        btn_row.addWidget(self._btn_add_field)
        btn_row.addWidget(self._btn_del_field)
        left_layout.addLayout(btn_row)

        # 右侧：选项列表
        right = QWidget()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(0, 0, 0, 0)
        self._options_header = QLabel("选项（请先选中左侧字段）")
        right_layout.addWidget(self._options_header)
        self._option_list = QListWidget()
        self._option_list.setDragDropMode(QListWidget.InternalMove)
        right_layout.addWidget(self._option_list)
        opt_btn_row = QHBoxLayout()
        self._btn_add_opt = QPushButton("+ 添加选项")
        self._btn_del_opt = QPushButton("− 删除选项")
        self._btn_add_opt.clicked.connect(self._on_add_option)
        self._btn_del_opt.clicked.connect(self._on_del_option)
        opt_btn_row.addWidget(self._btn_add_opt)
        opt_btn_row.addWidget(self._btn_del_opt)
        right_layout.addLayout(opt_btn_row)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setSizes([200, 340])
        layout.addWidget(splitter)

        # 底部按钮
        bottom = QHBoxLayout()
        bottom.addStretch()
        btn_ok = QPushButton("确定")
        btn_ok.setDefault(True)
        btn_ok.clicked.connect(self._on_ok)
        bottom.addWidget(btn_ok)
        layout.addLayout(bottom)

    def _load_fields(self):
        self._field_list.clear()
        for f in self._config.fields:
            item = QListWidgetItem(f"{f['label']} ({f['name']})")
            item.setData(Qt.UserRole, f["name"])
            self._field_list.addItem(item)
        self._option_list.clear()

    def _on_field_selected(self, row: int):
        if row < 0 or row >= len(self._config.fields):
            self._option_list.clear()
            return
        field = self._config.fields[row]
        self._options_header.setText(f"「{field['label']}」的选项")
        self._option_list.clear()
        for opt in field.get("options", []):
            self._option_list.addItem(opt)

    def _on_add_field(self):
        label, ok = QInputDialog.getText(self, "添加字段", "字段显示名（如：情绪）：")
        if not ok or not label.strip():
            return
        name, ok2 = QInputDialog.getText(
            self, "字段标识", "字段英文标识（如：emotion，用于文件存储）："
        )
        if not ok2 or not name.strip():
            return
        name = name.strip().replace(" ", "_")
        if any(f["name"] == name for f in self._config.fields):
            QMessageBox.warning(self, "重复", f"字段标识 '{name}' 已存在")
            return
        self._config.add_field(name, label.strip())
        self._load_fields()
        # 选中新字段
        self._field_list.setCurrentRow(len(self._config.fields) - 1)
        self.configChanged.emit()

    def _on_del_field(self):
        row = self._field_list.currentRow()
        if row < 0:
            return
        field = self._config.fields[row]
        ret = QMessageBox.question(
            self, "确认删除", f"删除字段「{field['label']}」？此操作不影响已有 description.txt。"
        )
        if ret == QMessageBox.Yes:
            self._config.remove_field(field["name"])
            self._load_fields()
            self.configChanged.emit()

    def _on_add_option(self):
        row = self._field_list.currentRow()
        if row < 0:
            return
        text, ok = QInputDialog.getText(self, "添加选项", "选项文本：")
        if ok and text.strip():
            field = self._config.fields[row]
            options = field.get("options", [])
            options.append(text.strip())
            self._config.update_field(field["name"], options=options)
            self._on_field_selected(row)
            self.configChanged.emit()

    def _on_del_option(self):
        row = self._field_list.currentRow()
        opt_row = self._option_list.currentRow()
        if row < 0 or opt_row < 0:
            return
        field = self._config.fields[row]
        options = field.get("options", [])
        if 0 <= opt_row < len(options):
            options.pop(opt_row)
            self._config.update_field(field["name"], options=options)
            self._on_field_selected(row)
            self.configChanged.emit()

    def _on_ok(self):
        # 同步选项顺序（支持拖拽排序）
        row = self._field_list.currentRow()
        if row >= 0:
            field = self._config.fields[row]
            options = [self._option_list.item(i).text() for i in range(self._option_list.count())]
            self._config.update_field(field["name"], options=options)
        self.accept()
