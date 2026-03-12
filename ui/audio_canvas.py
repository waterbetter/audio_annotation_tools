"""波形图 + 时频图 + 可拖拽标注 region"""
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, Signal, QPointF, QRectF
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QWidget, QVBoxLayout, QSplitter, QScrollBar
from typing import List, Optional, Callable

from core.stamp_model import StampModel, Stamp

# 标注颜色（按 type 循环使用，alpha 较低以保证透明度）
REGION_COLORS = [
    (100, 180, 255, 80),
    (255, 180, 80,  80),
    (100, 255, 150, 80),
    (255, 100, 150, 80),
    (200, 150, 255, 80),
]


class AnnotationRegion(pg.LinearRegionItem):
    """带索引的可拖拽标注区间"""
    clicked = Signal(object)

    def __init__(self, stamp_index: int, values, color, movable=True):
        super().__init__(values=values, movable=movable)
        self.stamp_index = stamp_index
        self.setZValue(10)
        brush = pg.mkBrush(*color)
        self.setBrush(brush)
        hover_color = list(color)
        hover_color[3] = min(220, color[3] + 60)
        self.setHoverBrush(pg.mkBrush(*hover_color))
        # 对 movable=False 的镜像 region 也启用 hover 事件
        self.setAcceptHoverEvents(True)
        # 加粗边界线，方便拖拽点中
        border_pen = pg.mkPen(color[:3], width=2)
        for line in self.lines:
            line.setPen(border_pen)
            line.setHoverPen(pg.mkPen((255, 255, 100), width=3))

    def hoverEvent(self, event):
        self.setMouseHover(not event.isExit())

    def mouseClickEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self)
            event.accept()
        else:
            super().mouseClickEvent(event)


class AudioCanvas(QWidget):
    # 信号：标注区间被拖动修改 (index, start, end)
    regionChanged = Signal(int, float, float)
    # 信号：双击空白区域创建新标注 (start, end)
    regionCreated = Signal(float, float)
    # 信号：点击时间轴跳转 (time_sec)
    seekRequested = Signal(float)
    # 信号：选中标注 (index)
    regionSelected = Signal(int)
    # 信号：拖拽选区变化 (start, end)
    selectionChanged = Signal(float, float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._stamp_model: Optional[StampModel] = None
        self._regions: List[AnnotationRegion] = []
        self._spec_regions: List[AnnotationRegion] = []
        self._syncing: bool = False          # 防止波形图↔时频图双向同步时无限循环
        self._cursor_line_wave: Optional[pg.InfiniteLine] = None
        self._cursor_line_spec: Optional[pg.InfiniteLine] = None
        self._drag_start: Optional[float] = None
        self._selected_index: int = -1
        self._audio_duration: float = 0.0
        # 拖拽选区状态
        self._sel_region: Optional[pg.LinearRegionItem] = None
        self._sel_spec_region: Optional[pg.LinearRegionItem] = None
        self._sel_start_x: Optional[float] = None
        self._sel_dragging: bool = False
        self._scrollbar: Optional[QScrollBar] = None
        self._scroll_updating: bool = False
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        pg.setConfigOptions(antialias=False, background="#1e1e2e", foreground="#cdd6f4")

        splitter = QSplitter(Qt.Vertical)

        # 波形图
        self._wave_plot = pg.PlotWidget()
        self._wave_plot.setLabel("left", "振幅")
        self._wave_plot.showGrid(x=True, y=False, alpha=0.3)
        self._wave_plot.setMinimumHeight(120)
        self._wave_curve = self._wave_plot.plot(pen=pg.mkPen("#89b4fa", width=1))
        # 禁用 ViewBox 鼠标交互，避免拦截 LinearRegionItem 的左键拖拽
        # 滚轮缩放由自定义 wheelEvent 处理
        wave_vb = self._wave_plot.getViewBox()
        wave_vb.setMouseEnabled(x=False, y=False)
        wave_vb.setLimits(xMin=0)

        # 时频图
        self._spec_plot = pg.PlotWidget()
        self._spec_plot.setLabel("left", "频率 (Hz)")
        self._spec_plot.setLabel("bottom", "时间 (s)")
        self._spec_plot.setMinimumHeight(160)
        self._spec_image = pg.ImageItem()
        self._spec_plot.addItem(self._spec_image)
        spec_vb = self._spec_plot.getViewBox()
        spec_vb.setMouseEnabled(x=False, y=False)
        spec_vb.setLimits(xMin=0)

        # 颜色条
        colormap = pg.colormap.get("inferno")
        lut = colormap.getLookupTable(0.0, 1.0, 256)
        self._spec_image.setLookupTable(lut)

        # 共享 X 轴
        self._spec_plot.setXLink(self._wave_plot)

        # 游标线
        cursor_pen = pg.mkPen("#f38ba8", width=1.5, style=Qt.DashLine)
        self._cursor_line_wave = pg.InfiniteLine(angle=90, movable=False, pen=cursor_pen)
        self._cursor_line_spec = pg.InfiniteLine(angle=90, movable=False, pen=cursor_pen)
        self._wave_plot.addItem(self._cursor_line_wave)
        self._spec_plot.addItem(self._cursor_line_spec)

        # 鼠标事件（点击波形创建/跳转）
        self._wave_plot.scene().sigMouseClicked.connect(self._on_wave_clicked)
        # 滚轮缩放（波形图和时频图都支持）
        self._wave_plot.wheelEvent = self._on_wheel
        self._spec_plot.wheelEvent = self._on_wheel

        splitter.addWidget(self._wave_plot)
        splitter.addWidget(self._spec_plot)
        splitter.setSizes([200, 240])
        layout.addWidget(splitter)

        # 保存原始鼠标事件方法，供选区拖拽逻辑调用
        self._wave_orig_press   = self._wave_plot.mousePressEvent
        self._wave_orig_move    = self._wave_plot.mouseMoveEvent
        self._wave_orig_release = self._wave_plot.mouseReleaseEvent
        self._wave_plot.mousePressEvent   = self._on_wave_mouse_press
        self._wave_plot.mouseMoveEvent    = self._on_wave_mouse_move
        self._wave_plot.mouseReleaseEvent = self._on_wave_mouse_release

        # 共享横向滑杆（波形图+时频图）
        self._scrollbar = QScrollBar(Qt.Horizontal)
        self._scrollbar.setMinimum(0)
        self._scrollbar.setMaximum(0)
        self._scrollbar.setEnabled(False)
        layout.addWidget(self._scrollbar)
        self._wave_plot.getViewBox().sigXRangeChanged.connect(self._on_x_range_changed)
        self._scrollbar.valueChanged.connect(self._on_scrollbar_value_changed)

    def load_audio(self, audio_data):
        """加载波形和频谱图"""
        from core.audio_loader import AudioData
        ad: AudioData = audio_data

        # 波形（最多显示 50000 点，降采样）
        samples = ad.samples
        max_pts = 50000
        if len(samples) > max_pts:
            step = len(samples) // max_pts
            samples_ds = samples[::step]
            times_ds = np.linspace(0, ad.duration, len(samples_ds))
        else:
            samples_ds = samples
            times_ds = ad.time_axis
        self._wave_curve.setData(times_ds, samples_ds)
        self._wave_plot.setXRange(0, ad.duration, padding=0)
        self._wave_plot.setYRange(-1, 1, padding=0.05)

        # 时频图（audio_loader 已完成百分位数归一化，直接使用）
        spec = ad.spectrogram  # (n_mels, T)，已归一化到 [0,1]
        # ImageItem 需要 (T, n_mels) 格式
        self._spec_image.setImage(spec.T, autoLevels=False, levels=(0, 1))
        # 精确映射像素坐标到时间/频率坐标
        freq_max = ad.spec_freqs[-1]
        self._spec_image.setRect(QRectF(0, 0, ad.duration, freq_max))
        self._spec_plot.setYRange(0, freq_max, padding=0)

        self._audio_duration = ad.duration
        self._cursor_line_wave.setValue(0)
        self._cursor_line_spec.setValue(0)
        # 初始化滑杆
        self._scrollbar.setEnabled(True)
        self._scrollbar.setMaximum(int(ad.duration * 1000))
        self._scrollbar.setPageStep(int(ad.duration * 1000))
        self._scrollbar.setValue(0)

    def load_stamps(self, stamp_model: StampModel):
        """加载标注区间"""
        self._stamp_model = stamp_model
        self._clear_regions()
        for i, stamp in enumerate(stamp_model.stamps):
            self._add_region(i, stamp)

    def _add_region(self, index: int, stamp: Stamp):
        type_idx = self._stamp_model.type_list.index(stamp.type) if stamp.type in self._stamp_model.type_list else 0
        color = REGION_COLORS[type_idx % len(REGION_COLORS)]
        region = AnnotationRegion(index, [stamp.start, stamp.end], color)
        # sigRegionChanged：拖拽时实时同步表格和时频图镜像
        region.sigRegionChanged.connect(self._on_region_changed_realtime)
        # sigRegionChangeFinished：拖拽结束后写入数据模型并触发 unsaved
        region.sigRegionChangeFinished.connect(self._on_region_changed)
        region.clicked.connect(self._on_region_clicked)
        self._wave_plot.addItem(region)
        pg.InfLineLabel(region.lines[0], text=str(index + 1), position=0.95,
                        angle=0, movable=False, color=(220, 220, 220))
        # 在时频图上也显示（可拖拽，与波形图双向同步）
        region2 = AnnotationRegion(index, [stamp.start, stamp.end], color, movable=True)
        region2.sigRegionChanged.connect(self._on_spec_region_changed_realtime)
        region2.sigRegionChangeFinished.connect(self._on_region_changed)
        region2.clicked.connect(self._on_region_clicked)
        self._spec_plot.addItem(region2)
        pg.InfLineLabel(region2.lines[0], text=str(index + 1), position=0.95,
                        angle=0, movable=False, color=(220, 220, 220))
        self._regions.append(region)
        self._spec_regions.append(region2)

    def _clear_regions(self):
        for item in list(self._wave_plot.items()):
            if isinstance(item, AnnotationRegion):
                self._wave_plot.removeItem(item)
        for item in list(self._spec_plot.items()):
            if isinstance(item, AnnotationRegion):
                self._spec_plot.removeItem(item)
        self._regions.clear()
        self._spec_regions.clear()

    def refresh_regions(self):
        """重新渲染所有 region（增删后调用）"""
        if self._stamp_model:
            self.load_stamps(self._stamp_model)

    def update_cursor(self, time_sec: float):
        self._cursor_line_wave.setValue(time_sec)
        self._cursor_line_spec.setValue(time_sec)

    def _color_for_index(self, stamp_index: int) -> tuple:
        """按 stamp type 返回对应颜色"""
        if self._stamp_model and stamp_index < len(self._stamp_model.stamps):
            type_ = self._stamp_model.stamps[stamp_index].type
            type_idx = self._stamp_model.type_list.index(type_) if type_ in self._stamp_model.type_list else 0
        else:
            type_idx = stamp_index
        return REGION_COLORS[type_idx % len(REGION_COLORS)]

    def select_region(self, index: int):
        self._selected_index = index

    def _on_region_changed_realtime(self, region: AnnotationRegion):
        """波形图拖拽过程中：实时同步时频图和表格（不写入 model，不触发 unsaved）"""
        if self._syncing:
            return
        self._syncing = True
        r = region.getRegion()
        start, end = min(r), max(r)
        # 同步时频图
        for item in self._spec_regions:
            if item.stamp_index == region.stamp_index:
                item.setRegion([start, end])
        self.regionChanged.emit(region.stamp_index, start, end)
        self._syncing = False

    def _on_spec_region_changed_realtime(self, region: AnnotationRegion):
        """时频图拖拽过程中：实时同步波形图和表格（不写入 model，不触发 unsaved）"""
        if self._syncing:
            return
        self._syncing = True
        r = region.getRegion()
        start, end = min(r), max(r)
        # 同步波形图
        for item in self._regions:
            if item.stamp_index == region.stamp_index:
                item.setRegion([start, end])
        self.regionChanged.emit(region.stamp_index, start, end)
        self._syncing = False

    def _on_region_changed(self, region: AnnotationRegion):
        """拖拽结束：写入数据模型"""
        r = region.getRegion()
        start, end = min(r), max(r)
        if self._stamp_model:
            self._stamp_model.update_stamp(region.stamp_index, start=start, end=end)
        self.regionChanged.emit(region.stamp_index, start, end)

    def _on_region_clicked(self, region: AnnotationRegion):
        self.select_region(region.stamp_index)
        self.regionSelected.emit(region.stamp_index)

    def _on_wave_clicked(self, event):
        if event.button() != Qt.LeftButton:
            return
        # 转换为数据坐标
        pos = self._wave_plot.plotItem.vb.mapSceneToView(event.scenePos())
        t = pos.x()
        if event.modifiers() & Qt.ControlModifier:
            # Ctrl+Click：新建标注区间
            self.regionCreated.emit(t, t + 0.5)
            return
        # 点击在某个 region 内时，不触发 seek（交给 region 自己处理）
        for region in self._regions:
            r = region.getRegion()
            if r[0] <= t <= r[1]:
                return
        self.seekRequested.emit(max(0, t))

    def _on_wheel(self, event):
        """滚轮缩放时间轴（上滚放大，下滚缩小）"""
        vb = self._wave_plot.getViewBox()
        xmin, xmax = vb.viewRange()[0]
        factor = 0.8 if event.angleDelta().y() > 0 else 1.25
        center = (xmin + xmax) / 2
        half = (xmax - xmin) / 2 * factor
        new_min = max(0.0, center - half)
        new_max = center + half
        if self._audio_duration > 0:
            new_max = min(new_max, self._audio_duration)
        vb.setXRange(new_min, new_max, padding=0)
        event.accept()

    # ───────── 拖拽选区 ─────────

    def _on_wave_mouse_press(self, event):
        self._wave_orig_press(event)      # 先让 LinearRegionItem 边界线接收事件
        if event.button() == Qt.LeftButton:
            scene_pos = self._wave_plot.mapToScene(event.pos())
            # 若在 region 边界线 8px 内，不启动选区
            for region in self._regions:
                for line in region.lines:
                    lx = self._wave_plot.plotItem.vb.mapViewToScene(
                        QPointF(line.value(), 0)).x()
                    if abs(scene_pos.x() - lx) < 8:
                        self._sel_start_x = None
                        return
            pos = self._wave_plot.plotItem.vb.mapSceneToView(scene_pos)
            self._sel_start_x = pos.x()
            self._sel_dragging = False

    def _on_wave_mouse_move(self, event):
        self._wave_orig_move(event)
        if self._sel_start_x is not None and event.buttons() & Qt.LeftButton:
            scene_pos = self._wave_plot.mapToScene(event.pos())
            pos = self._wave_plot.plotItem.vb.mapSceneToView(scene_pos)
            t = pos.x()
            if abs(t - self._sel_start_x) > 0.02:
                self._sel_dragging = True
                s, e = min(self._sel_start_x, t), max(self._sel_start_x, t)
                self._update_selection_region(s, e)
                self.selectionChanged.emit(s, e)

    def _on_wave_mouse_release(self, event):
        self._wave_orig_release(event)
        if event.button() == Qt.LeftButton:
            if not self._sel_dragging:
                self.clear_selection()
            self._sel_start_x = None
            self._sel_dragging = False

    def _update_selection_region(self, start: float, end: float):
        brush = pg.mkBrush(120, 200, 255, 70)
        pen   = pg.mkPen((120, 200, 255), width=1)
        if self._sel_region is None:
            self._sel_region = pg.LinearRegionItem(
                values=[start, end], movable=False, brush=brush, pen=pen)
            self._sel_region.setZValue(5)
            self._wave_plot.addItem(self._sel_region)
            self._sel_spec_region = pg.LinearRegionItem(
                values=[start, end], movable=False, brush=brush, pen=pen)
            self._sel_spec_region.setZValue(5)
            self._spec_plot.addItem(self._sel_spec_region)
        else:
            self._sel_region.setRegion([start, end])
            self._sel_spec_region.setRegion([start, end])

    def clear_selection(self):
        if self._sel_region is not None:
            self._wave_plot.removeItem(self._sel_region)
            self._spec_plot.removeItem(self._sel_spec_region)
            self._sel_region = None
            self._sel_spec_region = None

    def get_selection(self) -> Optional[tuple]:
        if self._sel_region is None:
            return None
        r = self._sel_region.getRegion()
        return (min(r), max(r))

    def auto_scroll(self, time_sec: float):
        """播放时，游标接近右边缘则自动平移视图"""
        vb = self._wave_plot.getViewBox()
        xmin, xmax = vb.viewRange()[0]
        view_width = xmax - xmin
        if time_sec >= xmax - view_width * 0.15:
            new_min = time_sec - view_width * 0.1
            new_max = new_min + view_width
            if self._audio_duration > 0 and new_max > self._audio_duration:
                new_max = self._audio_duration
                new_min = max(0.0, new_max - view_width)
            vb.setXRange(new_min, new_max, padding=0)

    def _on_x_range_changed(self, vb, xrange):
        if self._scroll_updating:
            return
        self._scroll_updating = True
        xmin, xmax = xrange
        view_w = xmax - xmin
        self._scrollbar.setPageStep(max(1, int(view_w * 1000)))
        self._scrollbar.setValue(max(0, int(xmin * 1000)))
        self._scroll_updating = False

    def _on_scrollbar_value_changed(self, value):
        if self._scroll_updating:
            return
        self._scroll_updating = True
        vb = self._wave_plot.getViewBox()
        xmin, xmax = vb.viewRange()[0]
        view_w = xmax - xmin
        new_min = value / 1000.0
        new_max = new_min + view_w
        if self._audio_duration > 0:
            new_max = min(new_max, self._audio_duration)
            new_min = max(0.0, new_max - view_w)
        vb.setXRange(new_min, new_max, padding=0)
        self._scroll_updating = False

    def zoom_to_region(self, index: int, context_ratio: float = 0.5):
        """缩放视图到指定标注区间，两侧保留上下文"""
        if not self._stamp_model or index >= len(self._stamp_model.stamps):
            return
        stamp = self._stamp_model.stamps[index]
        pad = max(0.3, (stamp.end - stamp.start) * context_ratio)
        x_min = max(0, stamp.start - pad)
        x_max = stamp.end + pad
        # 波形图设置 X 范围，时频图共享 X 轴自动同步
        self._wave_plot.setXRange(x_min, x_max, padding=0)

    def scroll_to_time(self, time_sec: float):
        """将视图水平中心定位到指定时间点，保持当前缩放级别"""
        vb = self._wave_plot.getViewBox()
        xmin, xmax = vb.viewRange()[0]
        view_w = xmax - xmin
        new_min = time_sec - view_w / 2
        if self._audio_duration > 0:
            new_max = min(new_min + view_w, self._audio_duration)
            new_min = max(0.0, new_max - view_w)
        else:
            new_min = max(0.0, new_min)
            new_max = new_min + view_w
        self._wave_plot.setXRange(new_min, new_max, padding=0)

    def get_selected_index(self) -> int:
        return self._selected_index
