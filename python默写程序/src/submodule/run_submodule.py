#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单词默写子模块启动脚本
"""

import sys
import os

# 添加当前目录到Python路径
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from word_quiz_submodule import WordQuizSubmodule
from PyQt5.QtWidgets import QApplication
from PyQt5.QtWidgets import QStyleFactory

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create('Fusion'))
    
    # 创建并显示主窗口
    window = WordQuizSubmodule()
    window.show()
    
    # 运行应用程序
    sys.exit(app.exec_())
