"""操作说明对话框"""
from PySide6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton, QHBoxLayout
from PySide6.QtCore import Qt
from PySide6.QtGui import QPalette, QColor

HELP_HTML = """
<html>
<head>
<style>
  body { font-family: "PingFang SC", "Microsoft YaHei", sans-serif; font-size: 13px; color: #222; margin: 12px; }
  h2 { color: #1a5fa8; border-bottom: 1px solid #ccc; padding-bottom: 4px; margin-top: 18px; }
  h3 { color: #2d7a2d; margin-top: 12px; margin-bottom: 4px; }
  table { border-collapse: collapse; width: 100%; margin: 6px 0; }
  th { background: #e8f0fe; text-align: left; padding: 5px 8px; border: 1px solid #ccc; }
  td { padding: 4px 8px; border: 1px solid #ddd; }
  tr:nth-child(even) { background: #f8f8f8; }
  code { background: #f0f0f0; padding: 1px 4px; border-radius: 3px; font-family: monospace; }
  .tip { background: #fffbe6; border-left: 3px solid #f0a500; padding: 6px 10px; margin: 6px 0; }
</style>
</head>
<body>

<h2>界面布局</h2>
<table>
  <tr><th>区域</th><th>说明</th></tr>
  <tr><td><b>左侧文件列表</b></td><td>按用户 / 会话两级展示，已保存标注的条目显示 ★；某用户下全部会话均已标注时，用户节点也显示 ★</td></tr>
  <tr><td><b>中间波形图</b></td><td>音频波形，支持缩放、单击跳转、拖拽创建选区；各标注区间左上角显示序号</td></tr>
  <tr><td><b>中间频谱图</b></td><td>短时傅里叶变换频谱图，与波形图共享时间轴，支持与波形图相同的标注交互</td></tr>
  <tr><td><b>横向滑杆</b></td><td>位于频谱图下方，拖动可平移时间轴；缩放后页宽自动同步</td></tr>
  <tr><td><b>中间标注表格</b></td><td>按起始时间升序列出所有时间段标注，可直接编辑；拖动上方分隔线可调整其高度</td></tr>
  <tr><td><b>右侧属性面板</b></td><td>编辑当前会话的元数据字段（价值等级、背景类型等）</td></tr>
</table>

<h2>打开文件</h2>
<ol>
  <li>点击工具栏 <b>打开目录</b>（<code>Ctrl+O</code>），选择数据根目录</li>
  <li>目录结构应为 <code>根目录 / 用户ID / 会话名 / source.wav</code>，列表按自然数顺序排列</li>
  <li>单击列表中的会话名称，自动加载音频和标注文件</li>
</ol>
<div class="tip">每个会话文件夹需包含：<code>source.wav</code>（音频）、<code>stamp.txt</code>（原始标注，只读）。
保存后生成 <code>stamp_manual.txt</code>（手动标注）和 <code>description.txt</code>（属性字段）。</div>

<h2>播放控制</h2>
<table>
  <tr><th>操作</th><th>说明</th></tr>
  <tr><td><b>▶ 播放</b> / <code>Space</code></td><td>从当前位置播放 / 暂停</td></tr>
  <tr><td><b>■ 停止</b></td><td>停止播放，游标归零</td></tr>
  <tr><td><b>▶ 选区</b> / <code>Shift+Space</code></td><td>播放蓝色拖拽选区；若无选区则播放当前选中的标注区间</td></tr>
  <tr><td><b>⊙ 定位</b> / <code>L</code></td><td>将视图立即滚动到当前播放游标位置（保持当前缩放级别）</td></tr>
</table>
<p>播放时波形图和频谱图会自动跟随游标横向滚动。若滑杆已滑离播放位置，可按 <code>L</code> 键一键定位。</p>

<h2>波形图 / 频谱图交互</h2>
<table>
  <tr><th>操作</th><th>效果</th></tr>
  <tr><td>滚轮上下滚动</td><td>时间轴缩放（放大/缩小），两图同步</td></tr>
  <tr><td>单击波形/频谱空白区域</td><td>跳转播放游标到点击时刻</td></tr>
  <tr><td>左键拖拽（空白区域）</td><td>创建蓝色时间选区（两图同步）</td></tr>
  <tr><td>单击标注色块</td><td>选中该标注，视图自动缩放定位到该区间，游标跳转到起点</td></tr>
  <tr><td>拖拽标注色块边界线</td><td>调整标注起止时间（波形图与频谱图双向同步）</td></tr>
  <tr><td>拖动横向滑杆</td><td>平移时间轴视图</td></tr>
</table>
<div class="tip">每个标注色块左上角显示序号（1、2、3…），与标注表格中的行号对应。<br>
鼠标靠近色块边界线（8px 内）时优先触发边界拖拽，其余位置触发选中。</div>

<h2>时间段标注操作</h2>
<h3>创建标注</h3>
<ul>
  <li>在波形图上拖拽选区后，点击表格下方 <b>+ 新增</b> → 以选区范围新建标注</li>
  <li>未拖拽选区时点击 <b>+ 新增</b> → 以当前播放位置为起点，创建 0.5 秒标注</li>
  <li>新标注会按起始时间自动插入到正确位置</li>
</ul>

<h3>删除标注</h3>
<ul>
  <li>在表格中选中某行，点击 <b>− 删除</b></li>
  <li>在波形图/频谱图中选中某标注色块，按 <code>Delete</code> 键</li>
</ul>

<h3>合并标注</h3>
<ul>
  <li>在表格中按住 <code>Ctrl</code> 或 <code>Shift</code> 多选若干行，点击 <b>⊞ 合并</b></li>
  <li>合并后取选中段的最早起点和最晚终点，类型继承第一个选中段</li>
</ul>

<h3>编辑标注</h3>
<ul>
  <li>双击表格中的 <b>开始(s)</b> 或 <b>结束(s)</b> 单元格 → 直接输入时间值（秒），修改后自动重新排序</li>
  <li>点击 <b>类型</b> 列的下拉框 → 选择标注类型（同一类型的色块颜色相同）</li>
  <li>点击 <b>⚙ 添加类型</b> → 自定义新的标注类型</li>
  <li>在波形图/频谱图中拖拽标注边界线 → 实时同步到表格</li>
</ul>

<h3>选中标注</h3>
<ul>
  <li>点击表格中的行 → 视图自动缩放定位到该区间，游标跳转到起点</li>
  <li>点击波形图/频谱图中的标注色块 → 表格对应行高亮，视图自动定位</li>
</ul>

<h2>属性字段（右侧面板）</h2>
<ul>
  <li>下拉框选择各字段的值（价值等级、背景类型、场景等）</li>
  <li>点击 <b>管理字段</b> → 添加/删除/重命名字段及其选项</li>
  <li>字段配置全局保存在 <code>~/.audio_annotation/fields_config.json</code></li>
</ul>
<div class="tip">若在 <code>fields_config.json</code> 中手动新增了字段，需删除该文件后重启，或通过"管理字段"界面添加，GUI 才会显示新字段。</div>

<h2>保存</h2>
<ul>
  <li>点击 <b>💾 保存</b> 或按 <code>Ctrl+S</code></li>
  <li>标注保存到 <code>stamp_manual.txt</code>（不覆盖原始 <code>stamp.txt</code>）</li>
  <li>属性字段保存到 <code>description.txt</code></li>
  <li>左侧文件列表中该会话显示 ★；该用户下所有会话均保存后，用户节点也显示 ★</li>
  <li>重新打开工具后，★ 标记会根据磁盘上 <code>stamp_manual.txt</code> 的存在情况自动恢复</li>
</ul>
<div class="tip">切换会话或退出时，若有未保存修改，工具会自动提示是否保存。</div>

<h2>快捷键汇总</h2>
<table>
  <tr><th>快捷键</th><th>功能</th></tr>
  <tr><td><code>Ctrl+O</code></td><td>打开目录</td></tr>
  <tr><td><code>Space</code></td><td>播放 / 暂停</td></tr>
  <tr><td><code>Shift+Space</code></td><td>播放选区 / 选中标注区间</td></tr>
  <tr><td><code>L</code></td><td>定位视图到当前播放游标</td></tr>
  <tr><td><code>Ctrl+S</code></td><td>保存</td></tr>
  <tr><td><code>Delete</code></td><td>删除当前选中的标注区间</td></tr>
  <tr><td><code>F1</code></td><td>打开本帮助文档</td></tr>
  <tr><td>滚轮</td><td>波形/频谱图时间轴缩放</td></tr>
  <tr><td><code>Ctrl+点击</code> / <code>Shift+点击</code></td><td>在标注表格中多选行（用于合并操作）</td></tr>
</table>

</body>
</html>
"""


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("操作说明")
        self.resize(700, 600)
        self.setWindowFlags(self.windowFlags() & ~Qt.WindowContextHelpButtonHint)
        # 对话框整体浅色背景
        self.setStyleSheet("QDialog { background: #f5f5f5; } QPushButton { color: #222; }")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        browser = QTextBrowser()
        browser.setOpenExternalLinks(False)
        # 强制浅色背景，不受主窗口深色主题影响
        palette = QPalette()
        palette.setColor(QPalette.Base, QColor("#ffffff"))
        palette.setColor(QPalette.Text, QColor("#222222"))
        palette.setColor(QPalette.Window, QColor("#f5f5f5"))
        palette.setColor(QPalette.WindowText, QColor("#222222"))
        browser.setPalette(palette)
        browser.setHtml(HELP_HTML)
        layout.addWidget(browser)

        btn_layout = QHBoxLayout()
        btn_layout.addStretch()
        btn_close = QPushButton("关闭")
        btn_close.setFixedWidth(80)
        btn_close.clicked.connect(self.accept)
        btn_layout.addWidget(btn_close)
        layout.addLayout(btn_layout)
