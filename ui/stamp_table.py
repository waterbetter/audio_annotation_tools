"""时间段标注列表：QTableWidget，type 列用 QComboBox"""
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QComboBox, QLabel, QHeaderView, QInputDialog, QAbstractItemView
)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QFont
from core.stamp_model import StampModel


class StampTable(QWidget):
    # 信号：用户修改了某行 (index, start, end, type)
    stampEdited = Signal(int, float, float, str)
    # 信号：用户新增标注
    stampAdded = Signal()
    # 信号：用户删除标注 (index)
    stampRemoved = Signal(int)
    # 信号：选中行 (index)
    stampSelected = Signal(int)
    # 信号：合并选中行 (list of int)
    stampMerged = Signal(list)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._model: StampModel = None
        self._updating = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        header = QLabel("时间段标注")
        font = QFont()
        font.setBold(True)
        header.setFont(font)
        layout.addWidget(header)

        self._table = QTableWidget(0, 4)
        self._table.setHorizontalHeaderLabels(["#", "开始(s)", "结束(s)", "类型"])
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self._table.setSelectionBehavior(QTableWidget.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._table.setEditTriggers(QTableWidget.DoubleClicked | QTableWidget.SelectedClicked)
        self._table.verticalHeader().setVisible(False)
        self._table.itemChanged.connect(self._on_item_changed)
        self._table.itemSelectionChanged.connect(self._on_selection_changed)
        layout.addWidget(self._table)

        btn_layout = QHBoxLayout()
        self._btn_add = QPushButton("+ 新增")
        self._btn_del = QPushButton("− 删除")
        self._btn_merge = QPushButton("⊞ 合并")
        self._btn_add_type = QPushButton("⚙ 添加类型")
        self._btn_add.clicked.connect(self._on_add)
        self._btn_del.clicked.connect(self._on_delete)
        self._btn_merge.clicked.connect(self._on_merge)
        self._btn_add_type.clicked.connect(self._on_add_type)
        btn_layout.addWidget(self._btn_add)
        btn_layout.addWidget(self._btn_del)
        btn_layout.addWidget(self._btn_merge)
        btn_layout.addWidget(self._btn_add_type)
        layout.addLayout(btn_layout)

    def load_model(self, model: StampModel):
        self._model = model
        self._refresh()

    def _refresh(self):
        if self._model is None:
            return
        self._updating = True
        self._table.setRowCount(0)
        for i, stamp in enumerate(self._model.stamps):
            self._table.insertRow(i)
            idx_item = QTableWidgetItem(str(i + 1))
            idx_item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            self._table.setItem(i, 0, idx_item)
            self._table.setItem(i, 1, QTableWidgetItem(f"{stamp.start:.3f}"))
            self._table.setItem(i, 2, QTableWidgetItem(f"{stamp.end:.3f}"))
            # type 列：QComboBox
            combo = QComboBox()
            combo.addItems(self._model.type_list)
            combo.setCurrentText(stamp.type)
            combo.currentTextChanged.connect(lambda text, row=i: self._on_type_changed(row, text))
            self._table.setCellWidget(i, 3, combo)
        self._updating = False

    def refresh(self):
        self._refresh()

    def select_row(self, index: int):
        if 0 <= index < self._table.rowCount():
            self._table.selectRow(index)
            self._table.scrollToItem(self._table.item(index, 0))

    def update_row_times(self, index: int, start: float, end: float):
        """从外部（region 拖拽）更新行数据"""
        if 0 <= index < self._table.rowCount():
            self._updating = True
            self._table.item(index, 1).setText(f"{start:.3f}")
            self._table.item(index, 2).setText(f"{end:.3f}")
            self._updating = False

    def _on_item_changed(self, item: QTableWidgetItem):
        if self._updating or self._model is None:
            return
        row = item.row()
        col = item.column()
        if col not in (1, 2):
            return
        try:
            val = float(item.text())
        except ValueError:
            return
        stamp = self._model.stamps[row]
        start = val if col == 1 else stamp.start
        end = val if col == 2 else stamp.end
        self._model.update_stamp(row, start=start, end=end)
        combo = self._table.cellWidget(row, 3)
        type_ = combo.currentText() if combo else stamp.type
        self.stampEdited.emit(row, start, end, type_)

    def _on_type_changed(self, row: int, text: str):
        if self._updating or self._model is None:
            return
        self._model.update_stamp(row, type_=text)
        stamp = self._model.stamps[row]
        self.stampEdited.emit(row, stamp.start, stamp.end, text)

    def _on_selection_changed(self):
        selected = self._table.selectedItems()
        if selected:
            row = selected[0].row()
            self.stampSelected.emit(row)

    def _on_add(self):
        self.stampAdded.emit()

    def _on_delete(self):
        rows = self._table.selectedItems()
        if rows and self._model:
            row = rows[0].row()
            self.stampRemoved.emit(row)

    def _on_merge(self):
        if self._model is None:
            return
        indices = sorted(set(item.row() for item in self._table.selectedItems()))
        if len(indices) < 2:
            return
        self.stampMerged.emit(indices)

    def _on_add_type(self):
        if self._model is None:
            return
        text, ok = QInputDialog.getText(self, "添加类型", "输入新类型名称：")
        if ok and text.strip():
            self._model.add_type(text.strip())
            self._refresh()
