#!/usr/bin/env python3
"""音频标注工具入口"""
import sys
import os

# 确保 audio_annotation 目录在 Python 路径中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from ui.main_window import MainWindow


def main():
    # 高 DPI 支持
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough
    )
    app = QApplication(sys.argv)
    app.setApplicationName("音频标注工具")
    app.setStyle("Fusion")

    window = MainWindow()
    window.show()

    # 如果命令行传入目录，直接加载
    if len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):
        window._file_panel.load_directory(sys.argv[1])

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
