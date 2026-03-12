"""主窗口：整合所有组件"""
import os
import threading
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter,
    QToolBar, QFileDialog, QMessageBox, QSlider, QLabel, QStatusBar
)
from PySide6.QtCore import Qt, QTimer, Signal, QThread, QObject
from PySide6.QtGui import QAction, QKeySequence, QIcon

from core.stamp_model import StampModel
from core.description_model import DescriptionModel
from core.fields_config import FieldsConfig
from core.audio_loader import load_audio, AudioData
from core.player import AudioPlayer

from ui.file_panel import FilePanel
from ui.audio_canvas import AudioCanvas
from ui.stamp_table import StampTable
from ui.property_panel import PropertyPanel
from ui.fields_dialog import FieldsDialog


class LoadAudioWorker(QObject):
    finished = Signal(object)  # AudioData
    error = Signal(str)

    def __init__(self, path: str):
        super().__init__()
        self._path = path

    def run(self):
        try:
            data = load_audio(self._path)
            self.finished.emit(data)
        except Exception as e:
            self.error.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("音频标注工具")
        self.resize(1400, 800)

        # 状态
        self._session_dir: str = ""
        self._stamp_model = StampModel()
        self._desc_model = DescriptionModel()
        self._fields_config = FieldsConfig()
        self._player = AudioPlayer()
        self._audio_data: AudioData = None
        self._unsaved = False
        self._load_thread: QThread = None
        self._load_worker: LoadAudioWorker = None
        self._old_load_threads: list = []  # 保持旧线程引用，防止 GC 导致 abort

        self._setup_ui()
        self._setup_player_timer()

    def _setup_ui(self):
        # 工具栏
        toolbar = QToolBar("主工具栏")
        toolbar.setMovable(False)
        self.addToolBar(toolbar)

        act_open = QAction("打开目录", self)
        act_open.setShortcut(QKeySequence("Ctrl+O"))
        act_open.triggered.connect(self._on_open_dir)
        toolbar.addAction(act_open)
        toolbar.addSeparator()

        self._act_play = QAction("▶ 播放", self)
        self._act_play.setShortcut(QKeySequence("Space"))
        self._act_play.triggered.connect(self._on_play_pause)
        toolbar.addAction(self._act_play)

        act_stop = QAction("■ 停止", self)
        act_stop.triggered.connect(self._on_stop)
        toolbar.addAction(act_stop)

        act_play_sel = QAction("▶ 选区", self)
        act_play_sel.setShortcut(QKeySequence("Shift+Space"))
        act_play_sel.triggered.connect(self._on_play_selection)
        toolbar.addAction(act_play_sel)

        act_locate = QAction("⊙ 定位", self)
        act_locate.setToolTip("定位到当前播放位置 (L)")
        act_locate.setShortcut(QKeySequence("L"))
        act_locate.triggered.connect(self._on_locate_cursor)
        toolbar.addAction(act_locate)
        toolbar.addSeparator()

        act_save = QAction("💾 保存", self)
        act_save.setShortcut(QKeySequence("Ctrl+S"))
        act_save.triggered.connect(self._on_save)
        toolbar.addAction(act_save)
        toolbar.addSeparator()

        act_help = QAction("❓ 帮助", self)
        act_help.setShortcut(QKeySequence("F1"))
        act_help.triggered.connect(self._on_show_help)
        toolbar.addAction(act_help)

        # 进度标签
        self._time_label = QLabel("  0.00 / 0.00 s  ")
        toolbar.addWidget(self._time_label)

        # 中央布局
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QHBoxLayout(central)
        main_layout.setContentsMargins(4, 4, 4, 4)
        main_layout.setSpacing(4)

        splitter = QSplitter(Qt.Horizontal)

        # 左：文件面板
        self._file_panel = FilePanel()
        self._file_panel.sessionSelected.connect(self._on_session_selected)
        self._file_panel.setMinimumWidth(180)
        self._file_panel.setMaximumWidth(280)
        splitter.addWidget(self._file_panel)

        # 中：波形+表格（垂直可拖拽分隔）
        center_splitter = QSplitter(Qt.Vertical)

        self._canvas = AudioCanvas()
        self._canvas.regionChanged.connect(self._on_region_changed)
        self._canvas.regionCreated.connect(self._on_region_created)
        self._canvas.seekRequested.connect(self._on_seek)
        self._canvas.regionSelected.connect(self._on_region_selected)
        self._canvas.selectionChanged.connect(self._on_selection_changed)
        center_splitter.addWidget(self._canvas)

        self._stamp_table = StampTable()
        self._stamp_table.stampEdited.connect(self._on_stamp_edited)
        self._stamp_table.stampAdded.connect(self._on_stamp_added)
        self._stamp_table.stampRemoved.connect(self._on_stamp_removed)
        self._stamp_table.stampSelected.connect(self._on_stamp_selected)
        self._stamp_table.stampMerged.connect(self._on_stamp_merged)
        center_splitter.addWidget(self._stamp_table)

        center_splitter.setSizes([600, 200])
        splitter.addWidget(center_splitter)

        # 右：属性面板
        self._property_panel = PropertyPanel()
        self._property_panel.fieldChanged.connect(self._on_field_changed)
        self._property_panel.manageFieldsRequested.connect(self._on_manage_fields)
        self._property_panel.setMinimumWidth(200)
        self._property_panel.setMaximumWidth(300)
        splitter.addWidget(self._property_panel)

        splitter.setSizes([220, 900, 240])
        main_layout.addWidget(splitter)

        # 状态栏
        self._status = QStatusBar()
        self.setStatusBar(self._status)
        self._status.showMessage("请打开目录或直接点击左侧文件列表中的会话")

        # 快捷键：Delete 删除选中 region
        from PySide6.QtGui import QShortcut
        delete_sc = QShortcut(QKeySequence(Qt.Key_Delete), self)
        delete_sc.activated.connect(self._delete_selected_stamp)

    def _setup_player_timer(self):
        self._timer = QTimer(self)
        self._timer.setInterval(50)  # 50ms 刷新游标
        self._timer.timeout.connect(self._update_cursor)
        self._player.on_position = None  # 用 timer 轮询代替回调

    # ─────────────────── 文件操作 ───────────────────

    def _on_open_dir(self):
        dir_ = QFileDialog.getExistingDirectory(self, "选择数据根目录")
        if dir_:
            self._file_panel.load_directory(dir_)
            self._status.showMessage(f"已加载目录：{dir_}")

    def _on_session_selected(self, session_dir: str):
        if self._unsaved:
            ret = QMessageBox.question(
                self, "未保存", "当前有未保存的修改，是否保存？",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel
            )
            if ret == QMessageBox.Save:
                self._on_save()
            elif ret == QMessageBox.Cancel:
                return

        self._session_dir = session_dir
        self._player.stop()
        self._act_play.setText("▶ 播放")
        self._timer.stop()

        # 加载标注：优先读手动标注文件，否则读原始 stamp.txt（只读导入）
        manual_path = os.path.join(session_dir, "stamp_manual.txt")
        stamp_path = manual_path if os.path.exists(manual_path) else os.path.join(session_dir, "stamp.txt")
        self._stamp_model = StampModel()
        self._stamp_model.load(stamp_path)
        self._stamp_table.load_model(self._stamp_model)

        # 加载元数据
        desc_path = os.path.join(session_dir, "description.txt")
        self._desc_model = DescriptionModel()
        self._desc_model.load(desc_path)
        self._property_panel.load(self._desc_model, self._fields_config)

        self._unsaved = False
        self._status.showMessage(f"正在加载音频：{os.path.basename(session_dir)} ...")

        # 异步加载音频
        wav_path = os.path.join(session_dir, "source.wav")
        self._load_audio_async(wav_path)

    def _load_audio_async(self, wav_path: str):
        # 断开旧 worker 的结果信号，避免旧结果覆盖新会话
        if self._load_worker is not None:
            try:
                self._load_worker.finished.disconnect(self._on_audio_loaded)
                self._load_worker.error.disconnect(self._on_audio_error)
            except RuntimeError:
                pass

        # 若旧线程仍在运行，保留 Python 引用防止 GC abort；线程结束后自动释放
        if self._load_thread is not None and self._load_thread.isRunning():
            old_thread = self._load_thread
            self._old_load_threads.append(old_thread)
            old_thread.finished.connect(lambda t=old_thread: self._old_load_threads.remove(t))

        thread = QThread()
        worker = LoadAudioWorker(wav_path)
        worker.moveToThread(thread)
        thread.started.connect(worker.run)
        worker.finished.connect(self._on_audio_loaded)
        worker.error.connect(self._on_audio_error)
        worker.finished.connect(thread.quit)
        worker.error.connect(thread.quit)
        self._load_thread = thread
        self._load_worker = worker
        thread.start()

    def _on_audio_loaded(self, audio_data: AudioData):
        self._audio_data = audio_data
        self._canvas.load_audio(audio_data)
        self._canvas.load_stamps(self._stamp_model)
        self._player.load(audio_data.samples, audio_data.sample_rate)
        dur = audio_data.duration
        self._time_label.setText(f"  0.00 / {dur:.2f} s  ")
        self._status.showMessage(
            f"已加载：{os.path.basename(self._session_dir)}  "
            f"时长 {dur:.2f}s  |  {len(self._stamp_model.stamps)} 个标注"
        )

    def _on_audio_error(self, msg: str):
        self._status.showMessage(f"音频加载失败：{msg}")

    # ─────────────────── 播放控制 ───────────────────

    def _on_play_pause(self):
        if self._audio_data is None:
            self._status.showMessage("请先选择会话加载音频")
            return
        if self._player.is_playing:
            self._player.pause()
            self._act_play.setText("▶ 播放")
            self._timer.stop()
        else:
            self._player.play()
            self._act_play.setText("⏸ 暂停")
            self._timer.start()

    def _on_stop(self):
        self._player.stop()
        self._act_play.setText("▶ 播放")
        self._timer.stop()
        self._canvas.update_cursor(0)
        self._update_time_label(0)

    def _on_locate_cursor(self):
        if self._audio_data is None:
            return
        self._canvas.scroll_to_time(self._player.current_time)

    def _on_play_selection(self):
        sel = self._canvas.get_selection()
        if sel is None:
            # 回落：播放当前选中的标注区间
            idx = self._canvas.get_selected_index()
            if idx >= 0 and self._stamp_model and idx < len(self._stamp_model.stamps):
                stamp = self._stamp_model.stamps[idx]
                sel = (stamp.start, stamp.end)
        if sel is None:
            self._status.showMessage("请先在波形图上拖拽选区，或在表格中选中一个标注")
            return
        start, end = sel
        self._player.play(start_time=start, end_time=end)
        self._act_play.setText("⏸ 暂停")
        self._timer.start()

    def _on_selection_changed(self, start: float, end: float):
        self._status.showMessage(
            f"已选区：{start:.3f}s — {end:.3f}s  |  时长 {end - start:.3f}s  （点击「+ 新增」可创建标注）")

    def _on_seek(self, time_sec: float):
        was_playing = self._player.is_playing
        self._player.seek(time_sec)
        self._canvas.update_cursor(time_sec)
        self._update_time_label(time_sec)
        if was_playing and not self._player.is_playing:
            self._player.play()
            self._timer.start()

    def _update_cursor(self):
        t = self._player.current_time
        self._canvas.update_cursor(t)
        self._canvas.auto_scroll(t)
        self._update_time_label(t)
        if self._player._play_error:
            self._status.showMessage(f"音频播放出错：{self._player._play_error}")
            self._player._play_error = None
            self._timer.stop()
            self._act_play.setText("▶ 播放")
            return
        if not self._player.is_playing:
            self._timer.stop()
            self._act_play.setText("▶ 播放")

    def _update_time_label(self, t: float):
        dur = self._audio_data.duration if self._audio_data else 0
        self._time_label.setText(f"  {t:.2f} / {dur:.2f} s  ")

    # ─────────────────── 标注操作 ───────────────────

    def _on_region_changed(self, index: int, start: float, end: float):
        self._stamp_table.update_row_times(index, start, end)
        self._mark_unsaved()

    def _on_region_created(self, start: float, end: float):
        if self._stamp_model:
            self._stamp_model.add_stamp(start, end)
            self._stamp_model.sort_stamps()
            self._stamp_table.refresh()
            self._canvas.refresh_regions()
            self._mark_unsaved()

    def _on_region_selected(self, index: int):
        self._stamp_table.select_row(index)
        self._canvas.zoom_to_region(index)

    def _on_stamp_edited(self, index: int, start: float, end: float, type_: str):
        self._stamp_model.sort_stamps()
        self._stamp_table.refresh()
        self._canvas.refresh_regions()
        self._mark_unsaved()

    def _on_stamp_added(self):
        sel = self._canvas.get_selection()
        if sel is not None:
            t, end = sel
        else:
            t = self._player.current_time if self._audio_data else 0.0
            end = min(t + 0.5, self._audio_data.duration if self._audio_data else t + 0.5)
        self._stamp_model.add_stamp(t, end)
        self._stamp_model.sort_stamps()
        self._stamp_table.refresh()
        self._canvas.refresh_regions()
        self._mark_unsaved()

    def _on_stamp_removed(self, index: int):
        self._stamp_model.remove_stamp(index)
        self._stamp_table.refresh()
        self._canvas.refresh_regions()
        self._mark_unsaved()

    def _on_stamp_merged(self, indices: list):
        if len(indices) < 2 or not self._stamp_model:
            return
        stamps = [self._stamp_model.stamps[i] for i in indices]
        merged_start = min(s.start for s in stamps)
        merged_end   = max(s.end   for s in stamps)
        merged_type  = stamps[0].type
        for i in sorted(indices, reverse=True):
            self._stamp_model.remove_stamp(i)
        self._stamp_model.add_stamp(merged_start, merged_end, merged_type)
        self._stamp_model.sort_stamps()
        self._stamp_table.refresh()
        self._canvas.refresh_regions()
        self._mark_unsaved()

    def _on_stamp_selected(self, index: int):
        self._canvas.select_region(index)
        self._canvas.zoom_to_region(index)      # 缩放视图到该区间
        if self._stamp_model and 0 <= index < len(self._stamp_model.stamps):
            t = self._stamp_model.stamps[index].start
            self._player.seek(t)
            self._canvas.update_cursor(t)
            self._update_time_label(t)

    def _delete_selected_stamp(self):
        idx = self._canvas.get_selected_index()
        if idx >= 0:
            self._stamp_model.remove_stamp(idx)
            self._stamp_table.refresh()
            self._canvas.refresh_regions()
            self._mark_unsaved()

    # ─────────────────── 属性字段 ───────────────────

    def _on_field_changed(self, name: str, value: str):
        self._mark_unsaved()

    def _on_manage_fields(self):
        dlg = FieldsDialog(self._fields_config, self)
        dlg.configChanged.connect(self._property_panel.refresh_fields)
        dlg.exec()

    def _on_show_help(self):
        from ui.help_dialog import HelpDialog
        dlg = HelpDialog(self)
        dlg.exec()

    # ─────────────────── 保存 ───────────────────

    def _on_save(self):
        if not self._session_dir:
            return
        # 时间戳标注保存到 stamp_manual.txt，不覆盖原始 stamp.txt
        stamp_path = os.path.join(self._session_dir, "stamp_manual.txt")
        self._stamp_model.save(stamp_path)
        desc_path = os.path.join(self._session_dir, "description.txt")
        self._desc_model.save(desc_path)
        self._file_panel.mark_annotated(self._session_dir)
        self._unsaved = False
        self._status.showMessage(f"已保存：{os.path.basename(self._session_dir)}  → stamp_manual.txt")

    def _mark_unsaved(self):
        self._unsaved = True
        name = os.path.basename(self._session_dir) if self._session_dir else ""
        self._status.showMessage(f"未保存  {name}  （Ctrl+S 保存）")

    def closeEvent(self, event):
        if self._unsaved:
            ret = QMessageBox.question(
                self, "退出", "有未保存的修改，是否保存后退出？",
                QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel
            )
            if ret == QMessageBox.Save:
                self._on_save()
            elif ret == QMessageBox.Cancel:
                event.ignore()
                return
        self._player.stop()
        event.accept()
