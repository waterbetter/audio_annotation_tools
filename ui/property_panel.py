"""属性面板：显示元数据 + 自定义字段标注（下拉选择）"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QFormLayout, QLabel, QComboBox,
    QPushButton, QScrollArea, QFrame, QSizePolicy
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont
from core.description_model import DescriptionModel, READONLY_KEYS
from core.fields_config import FieldsConfig


class PropertyPanel(QWidget):
    # 信号：某字段值被修改 (field_name, value)
    fieldChanged = Signal(str, str)
    # 信号：请求打开字段管理对话框
    manageFieldsRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._desc_model: DescriptionModel = None
        self._fields_config: FieldsConfig = None
        self._combos: dict = {}  # field_name → QComboBox
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        title = QLabel("样本属性")
        font = QFont()
        font.setBold(True)
        title.setFont(font)
        layout.addWidget(title)

        # 元数据区（只读）
        meta_label = QLabel("元数据")
        meta_label.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(meta_label)

        self._meta_form = QFormLayout()
        self._meta_form.setLabelAlignment(Qt.AlignRight)
        layout.addLayout(self._meta_form)

        sep = QFrame()
        sep.setFrameShape(QFrame.HLine)
        sep.setStyleSheet("color: #444;")
        layout.addWidget(sep)

        # 标注字段区（可编辑）
        anno_label = QLabel("标注字段")
        anno_label.setStyleSheet("color: #888; font-size: 11px;")
        layout.addWidget(anno_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        self._anno_widget = QWidget()
        self._anno_form = QFormLayout(self._anno_widget)
        self._anno_form.setLabelAlignment(Qt.AlignRight)
        scroll.setWidget(self._anno_widget)
        layout.addWidget(scroll)

        self._btn_manage = QPushButton("⚙ 管理字段配置")
        self._btn_manage.clicked.connect(self.manageFieldsRequested)
        layout.addWidget(self._btn_manage)

    def load(self, desc_model: DescriptionModel, fields_config: FieldsConfig):
        self._desc_model = desc_model
        self._fields_config = fields_config
        self._combos.clear()
        self._refresh_meta()
        self._refresh_fields()

    def _refresh_meta(self):
        # 清空
        while self._meta_form.count():
            self._meta_form.removeRow(0)
        if self._desc_model is None:
            return
        key_labels = {
            "user_id": "用户ID",
            "session_id": "会话ID",
            "time": "时间",
            "duration_seconds": "时长(s)"
        }
        for key in ["user_id", "session_id", "time", "duration_seconds"]:
            val = self._desc_model.metadata.get(key, "—")
            label_text = key_labels.get(key, key)
            value_label = QLabel(val)
            value_label.setWordWrap(True)
            value_label.setStyleSheet("font-size: 11px;")
            self._meta_form.addRow(f"{label_text}:", value_label)

    def _refresh_fields(self):
        # 清空
        while self._anno_form.count():
            self._anno_form.removeRow(0)
        self._combos.clear()
        if self._desc_model is None or self._fields_config is None:
            return

        for field in self._fields_config.fields:
            name = field["name"]
            label = field["label"]
            options = field.get("options", [])

            combo = QComboBox()
            combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
            combo.addItem("（未设置）")
            combo.addItems(options)

            current = self._desc_model.annotations.get(name, "")
            if current in options:
                combo.setCurrentText(current)
            else:
                combo.setCurrentIndex(0)

            combo.currentTextChanged.connect(
                lambda text, n=name: self._on_field_changed(n, text)
            )
            self._combos[name] = combo
            self._anno_form.addRow(f"{label}:", combo)

    def refresh_fields(self):
        """字段配置变更后刷新"""
        self._refresh_fields()

    def _on_field_changed(self, name: str, text: str):
        if self._desc_model is None:
            return
        value = "" if text == "（未设置）" else text
        self._desc_model.set_annotation(name, value)
        self.fieldChanged.emit(name, value)
