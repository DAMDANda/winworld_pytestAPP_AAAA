import sys
import os
import threading
import time
import queue
import json
import shutil

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QMessageBox, 
    QStackedWidget, QLineEdit, QProgressBar, QSpinBox, QFormLayout, QFileDialog, QScrollArea, QListWidget, QStyleFactory
)
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect, QPoint, QParallelAnimationGroup
from PyQt5.QtGui import QFont, QColor

# 添加主目录到路径，以便导入p2p_race模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import p2p_race

class AnimatedStackedWidget(QStackedWidget):
    """支持平滑切换动画的堆叠窗口"""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.animation_duration = 600  # 优化的动画持续时间
        self.animation = None
    
    def setCurrentWidget(self, widget):
        """重写setCurrentWidget方法，添加从右边快速划入并减速的动画"""
        if widget == self.currentWidget():
            return
        
        # 停止当前正在运行的动画
        if self.animation and self.animation.state() == QPropertyAnimation.Running:
            self.animation.stop()
        
        # 获取当前和下一个widget的索引
        current_index = self.currentIndex()
        next_index = self.indexOf(widget)
        
        # 确保widget存在
        if next_index == -1:
            super().setCurrentWidget(widget)
            return
        
        # 获取widget实例
        current_widget = self.widget(current_index)
        next_widget = self.widget(next_index)
        
        # 调用父类方法切换widget
        super().setCurrentWidget(next_widget)
        
        # 创建并启动动画
        self.animateWidget(next_widget)
    
    def animateWidget(self, widget):
        """为指定widget创建并启动滑入动画"""
        # 确保widget存在
        if not widget:
            return
        
        # 确保widget大小正确，使用resize而不是setGeometry
        widget.resize(self.width(), self.height())
        
        # 设置widget初始位置：右侧屏幕外
        widget.move(self.width(), 0)
        
        # 创建动画，使用pos属性而不是geometry
        self.animation = QPropertyAnimation(widget, b"pos")
        self.animation.setDuration(self.animation_duration)
        
        # 设置动画参数
        start_pos = QPoint(self.width(), 0)
        end_pos = QPoint(0, 0)
        
        self.animation.setStartValue(start_pos)
        self.animation.setEndValue(end_pos)
        
        # 优化的缓动曲线：OutQuart - 更自然的减速效果
        self.animation.setEasingCurve(QEasingCurve.OutQuart)
        
        # 启动动画
        self.animation.start()
    
    def resizeEvent(self, event):
        """重写resizeEvent，确保所有widget都调整大小"""
        super().resizeEvent(event)
        for i in range(self.count()):
            widget = self.widget(i)
            widget.resize(event.size())

class WordQuizSubmodule(QMainWindow):
    def __init__(self):
        super().__init__()
        self.loadWrongWords()  # 先加载错题
        self.wrong_words = []  # 存储当前会话的错题
        self.is_quiz_running = False  # 标记当前是否有正在进行的默写
        
        # 初始化P2P竞速系统
        self.p2p_gui_queue = queue.Queue(maxsize=100)
        self.online_nodes = []
        self.race_room_users = []
        self.is_race_running = False
        self.is_connected = False
        
        # 范围选择相关属性
        self.selected_wordbook = ''  # 默认不选择单词本，后续从目录读取
        self.selected_range = 'all'  # 默认全部单词
        self.selected_difficulty = 'all'  # 默认全部难度
        
        # 从目录中读取第一个可用的单词本
        self.loadFirstAvailableWordbook()
        
        # 启动P2P系统
        self.init_p2p_system()
        
        self.initUI()  # 最后初始化UI
        
    def initUI(self):
        # 设置窗口标题
        self.setWindowTitle('单词默写子模块')
        
        # 获取屏幕分辨率
        screen = QApplication.desktop().screenGeometry()
        screen_width = screen.width()
        screen_height = screen.height()
        
        # 设置窗口大小为屏幕的80%，并保持4:3比例
        target_width = int(screen_width * 0.8)
        target_height = int(target_width * 0.75)  # 4:3比例
        
        # 确保高度不超过屏幕高度的80%
        if target_height > screen_height * 0.8:
            target_height = int(screen_height * 0.8)
            target_width = int(target_height * 1.333)  # 保持4:3比例
        
        # 设置窗口大小和位置
        self.resize(target_width, target_height)
        self.move((screen_width - target_width) // 2, (screen_height - target_height) // 2)
        
        # 设置全局字体
        self.setFont(QFont('Microsoft YaHei', 12))
        
        # 创建堆叠窗口，用于切换不同界面
        self.stacked_widget = AnimatedStackedWidget()
        self.setCentralWidget(self.stacked_widget)
        
        # 允许窗口大小调整
        self.setMinimumSize(640, 480)  # 设置最小尺寸，确保可用性
        
        # 创建各个界面
        self.createMainMenu()
        self.createDailyQuiz()
        self.createSettings()
        
        # 初始显示主菜单
        self.stacked_widget.setCurrentWidget(self.main_menu)
        
    def createMainMenu(self):
        # 主菜单界面
        self.main_menu = QWidget()
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 创建内容容器
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setAlignment(Qt.AlignCenter)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 标题
        title = QLabel('单词默写子模块')
        title.setFont(QFont('Microsoft YaHei', 24, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        layout.addSpacing(50)
        layout.addWidget(title)
        layout.addSpacing(30)
        
        # 按钮容器
        button_layout = QVBoxLayout()
        button_layout.setSpacing(20)
        button_layout.setAlignment(Qt.AlignCenter)
        
        # 开始日常默写按钮
        self.daily_quiz_btn = QPushButton('📝 开始日常默写')
        self.daily_quiz_btn.setFixedSize(300, 60)
        self.daily_quiz_btn.setFont(QFont('Microsoft YaHei', 14))
        self.daily_quiz_btn.clicked.connect(self.showDailyQuiz)
        button_layout.addWidget(self.daily_quiz_btn, alignment=Qt.AlignCenter)
        
        # 设置按钮
        self.settings_btn = QPushButton('⚙️ 设置')
        self.settings_btn.setFixedSize(300, 60)
        self.settings_btn.setFont(QFont('Microsoft YaHei', 14))
        self.settings_btn.clicked.connect(self.showSettings)
        button_layout.addWidget(self.settings_btn, alignment=Qt.AlignCenter)
        
        layout.addLayout(button_layout)
        layout.addStretch()
        
        # 将内容容器添加到滚动区域
        scroll_area.setWidget(content_widget)
        
        # 创建主布局并添加滚动区域
        main_layout = QVBoxLayout(self.main_menu)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll_area)
        
        self.stacked_widget.addWidget(self.main_menu)
        
    def createDailyQuiz(self):
        # 日常默写界面
        self.daily_quiz = QWidget()
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 创建内容容器
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(20, 20, 20, 20)
        
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        title = QLabel('日常默写')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        layout.addWidget(title)
        
        # 进度显示
        self.progress_label = QLabel('进度: 0/0')
        self.progress_label.setFont(QFont('Microsoft YaHei', 14))
        self.progress_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.progress_label)
        
        # 得分显示
        self.score_label = QLabel('得分: 0')
        self.score_label.setFont(QFont('Microsoft YaHei', 14))
        self.score_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.score_label)
        
        # 计时器显示
        self.time_label = QLabel('用时: 00:00:00')
        self.time_label.setFont(QFont('Microsoft YaHei', 14))
        self.time_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.time_label)
        
        # 初始化计时器
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.updateTimer)
        self.timer.setInterval(10)  # 更新间隔改为10毫秒，提高精度
        self.start_time = None
        self.elapsed_time_ms = 0  # 使用毫秒计时
        
        # 添加进度条
        self.progress_bar = QProgressBar()
        self.progress_bar.setMaximumWidth(600)  # 使用最大宽度，而非固定宽度
        self.progress_bar.setAlignment(Qt.AlignCenter)
        self.progress_bar.setTextVisible(True)
        layout.addWidget(self.progress_bar, alignment=Qt.AlignCenter)
        
        layout.addSpacing(30)
        
        # 单词释义显示
        self.meaning_label = QLabel('')
        self.meaning_label.setFont(QFont('Microsoft YaHei', 18))
        self.meaning_label.setAlignment(Qt.AlignCenter)
        self.meaning_label.setWordWrap(True)
        self.meaning_label.setMinimumHeight(100)
        layout.addWidget(self.meaning_label)
        
        layout.addSpacing(20)
        
        # 用户输入框
        self.answer_input = QLineEdit()
        self.answer_input.setFont(QFont('Microsoft YaHei', 16))
        self.answer_input.setPlaceholderText('请输入单词...')
        self.answer_input.setMaximumWidth(500)  # 使用最大宽度，而非固定宽度
        self.answer_input.returnPressed.connect(self.checkAnswer)
        
        # 使用兼容的方式禁用输入法支持
        self.answer_input.setInputMethodHints(
            Qt.ImhNoPredictiveText | 
            Qt.ImhPreferLowercase | 
            Qt.ImhNoAutoUppercase | 
            Qt.ImhNoEditMenu |
            Qt.ImhLatinOnly  # 只允许拉丁字母输入
        )
        
        layout.addWidget(self.answer_input, alignment=Qt.AlignCenter)
        
        layout.addSpacing(20)
        
        # 按钮布局
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)
        btn_layout.setAlignment(Qt.AlignCenter)
        
        # 检查答案按钮
        self.check_btn = QPushButton('✅ 检查答案')
        self.check_btn.setFont(QFont('Microsoft YaHei', 14))
        self.check_btn.setFixedSize(120, 40)
        self.check_btn.clicked.connect(self.checkAnswer)
        btn_layout.addWidget(self.check_btn)
        
        # 下一题按钮
        self.next_btn = QPushButton('➡️ 下一题')
        self.next_btn.setFont(QFont('Microsoft YaHei', 14))
        self.next_btn.setFixedSize(120, 40)
        self.next_btn.clicked.connect(self.nextWord)
        self.next_btn.setEnabled(False)
        btn_layout.addWidget(self.next_btn)
        
        # 交卷按钮
        self.submit_btn = QPushButton('📤 交卷')
        self.submit_btn.setFont(QFont('Microsoft YaHei', 14))
        self.submit_btn.setFixedSize(120, 40)
        self.submit_btn.clicked.connect(self.submitQuiz)  # 提前交卷，不记录
        btn_layout.addWidget(self.submit_btn)
        
        layout.addLayout(btn_layout)
        
        layout.addSpacing(30)
        
        # 结果反馈
        self.feedback_label = QLabel('')
        self.feedback_label.setFont(QFont('Microsoft YaHei', 14))
        self.feedback_label.setAlignment(Qt.AlignCenter)
        self.feedback_label.setWordWrap(True)
        layout.addWidget(self.feedback_label)
        
        # 正确率显示标签（初始隐藏）
        self.accuracy_label = QLabel('')
        self.accuracy_label.setFont(QFont('Microsoft YaHei', 14))
        self.accuracy_label.setAlignment(Qt.AlignCenter)
        self.accuracy_label.hide()
        layout.addWidget(self.accuracy_label)
        
        # 高亮显示区域（初始隐藏）
        self.highlight_widget = QWidget()
        self.highlight_layout = QHBoxLayout()
        self.highlight_layout.setAlignment(Qt.AlignCenter)
        self.highlight_label = QLabel('')
        self.highlight_label.setFont(QFont('Microsoft YaHei', 16))
        self.highlight_label.setWordWrap(True)
        self.highlight_layout.addWidget(self.highlight_label)
        self.highlight_widget.setLayout(self.highlight_layout)
        self.highlight_widget.hide()
        layout.addWidget(self.highlight_widget)
        
        # 正确答案显示
        self.correct_label = QLabel('')
        self.correct_label.setFont(QFont('Microsoft YaHei', 14))
        self.correct_label.setAlignment(Qt.AlignCenter)
        self.correct_label.setWordWrap(True)
        self.correct_label.hide()
        layout.addWidget(self.correct_label)
        
        # 添加弹性空间，确保内容居中显示
        layout.addStretch()
        
        # 将内容容器添加到滚动区域
        scroll_area.setWidget(content_widget)
        
        # 创建主布局并添加滚动区域
        main_layout = QVBoxLayout(self.daily_quiz)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll_area)
        
        self.stacked_widget.addWidget(self.daily_quiz)
        
    def createSettings(self):
        # 设置界面
        self.settings = QWidget()
        layout = QVBoxLayout()
        
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        title = QLabel('设置')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # 设置内容区域
        settings_group = QWidget()
        settings_layout = QVBoxLayout()
        settings_group.setLayout(settings_layout)
        layout.addWidget(settings_group)
        
        # 一次默写数量设置
        form_layout = QFormLayout()
        settings_layout.addLayout(form_layout)
        
        # 默写数量标签和输入框
        self.quiz_count_spin = QSpinBox()
        self.quiz_count_spin.setRange(5, 100)  # 限制范围5-100个单词
        self.quiz_count_spin.setValue(getattr(self, 'quiz_count', 20))  # 默认20个
        
        # 设置标签
        quiz_count_label = QLabel('一次默写单词数量:')
        quiz_count_label.setFont(QFont('Microsoft YaHei', 14))
        self.quiz_count_spin.setFont(QFont('Microsoft YaHei', 14))
        
        form_layout.addRow(quiz_count_label, self.quiz_count_spin)
        
        # 保存设置按钮
        save_btn = QPushButton('💾 保存设置')
        save_btn.setFont(QFont('Microsoft YaHei', 14))
        save_btn.setFixedSize(120, 40)
        save_btn.clicked.connect(self.saveSettings)
        settings_layout.addWidget(save_btn, alignment=Qt.AlignCenter)
        
        # 单词本导入功能
        settings_layout.addSpacing(20)
        wordbook_label = QLabel('📚 单词本管理')
        wordbook_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        settings_layout.addWidget(wordbook_label)
        
        import_btn = QPushButton('📥 导入单词本')
        import_btn.setFont(QFont('Microsoft YaHei', 14))
        import_btn.setFixedSize(120, 40)
        import_btn.clicked.connect(self.importWordbook)
        settings_layout.addWidget(import_btn, alignment=Qt.AlignCenter)
        
        # 显示当前可用单词本列表
        self.available_wordbooks = QListWidget()
        self.available_wordbooks.setFixedHeight(100)
        settings_layout.addWidget(self.available_wordbooks)
        
        # 刷新可用单词本列表
        self.refreshAvailableWordbooks()
        
        layout.addStretch()
        self.settings.setLayout(layout)
        self.stacked_widget.addWidget(self.settings)
        
    def startQuiz(self):
        # 检查是否有正在进行的默写
        if self.is_quiz_running:
            reply = QMessageBox.question(self, '确认', '当前有未完成的默写，开始新默写将结束上一次默写，是否继续？',
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            
            if reply == QMessageBox.No:
                return
            
            # 结束上一次默写
            self.timer.stop()
            
        # 开始新默写，初始化变量
        self.current_word_index = 0
        self.score = 0
        self.answered_count = 0
        
        # 使用所有单词
        filtered_words = self.words.copy()
        
        # 加载设置的默写数量
        quiz_count = getattr(self, 'quiz_count', 20)  # 默认20个
        
        # 如果筛选后的单词数量不足，使用所有筛选后的单词
        if len(filtered_words) < quiz_count:
            self.quiz_words = filtered_words.copy()
        else:
            # 随机选择指定数量的单词
            import random
            self.quiz_words = random.sample(filtered_words, quiz_count)
        
        # 隐藏之前的分析结果
        self.hideAnalysisResults()
        
        # 启动计时器
        from PyQt5.QtCore import QDateTime
        self.start_time = QDateTime.currentDateTime()
        self.elapsed_time_ms = 0
        self.timer.start(10)  # 每10毫秒更新一次
        
        # 初始化进度条
        self.progress_bar.setValue(0)
        total_words = len(self.quiz_words)
        self.progress_bar.setFormat(f"0% (0/{total_words})")
        
        # 标记为正在进行默写
        self.is_quiz_running = True
        
        self.updateQuizDisplay()
    
    def hideAnalysisResults(self):
        """隐藏所有分析结果相关的控件"""
        self.accuracy_label.hide()
        self.highlight_widget.hide()
        self.correct_label.hide()
            
    def checkAnswer(self):
        # 检查用户答案
        if self.current_word_index >= len(self.quiz_words):
            return
        
        user_answer = self.answer_input.text().strip().lower()
        current_word = self.quiz_words[self.current_word_index]
        correct_word = current_word['word'].lower()
        
        if user_answer == correct_word:
            self.feedback_label.setText('🎉 回答正确！')
            self.feedback_label.setStyleSheet('color: green;')
            self.score += 1
            self.correct_label.setText(f"✅ 正确答案: {current_word['word']}")
            
            # 计算正确率
            accuracy = 100.0
            self.displayAccuracy(accuracy, user_answer, correct_word)
        else:
            self.feedback_label.setText('❌ 回答错误！')
            self.feedback_label.setStyleSheet('color: red;')
            
            # 计算正确率和高亮错误
            accuracy = self.calculateAccuracy(user_answer, correct_word)
            self.displayAccuracy(accuracy, user_answer, correct_word)
            
            # 记录错题
            wrong_info = {
                'word': current_word['word'],
                'pos': current_word['pos'],
                'meaning': current_word['meaning'],
                'user_answer': user_answer,
                'timestamp': self.getCurrentTimestamp()
            }
            self.wrong_words.append(wrong_info)
            self.saveWrongWords()
        
        self.answered_count += 1
        self.score_label.setText(f"得分: {self.score}")
        
        # 禁用输入和检查按钮，启用下一题按钮
        self.answer_input.setEnabled(False)
        self.check_btn.setEnabled(False)
        self.next_btn.setEnabled(True)
        
        # 延迟1秒后自动进入下一题
        QTimer.singleShot(1000, self.nextWord)
    
    def getCurrentTimestamp(self):
        """获取当前时间戳"""
        from datetime import datetime
        return datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    
    def loadFirstAvailableWordbook(self):
        """从目录中读取第一个可用的单词本"""
        wordbook_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'world')
        try:
            # 确保data/world目录存在
            os.makedirs(wordbook_dir, exist_ok=True)
            
            # 获取所有可用的单词本
            available_wordbooks = []
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    available_wordbooks.append(filename)
            
            if available_wordbooks:
                # 使用第一个可用的单词本
                self.selected_wordbook = available_wordbooks[0]
                # 加载第一个可用的单词本
                self.loadWords(self.selected_wordbook)
                print(f'成功加载 {len(self.words)} 个单词（单词本：{self.selected_wordbook}）')
            else:
                # 如果没有可用的单词本，显示警告
                print('未找到任何单词本文件，请先导入单词本')
                self.words = []
        except Exception as e:
            print(f'加载单词本失败: {str(e)}')
            self.words = []
    
    def loadWords(self, wordbook_name=None):
        """从文件加载单词"""
        # 如果没有指定单词本，使用当前选中的单词本
        if wordbook_name is None:
            wordbook_name = self.selected_wordbook
        
        self.words = []
        
        try:
            # 检查单词本名称是否为空
            if not wordbook_name:
                raise Exception('未选择单词本')
            
            # 从data目录加载指定单词表
            wordbook_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'world', wordbook_name)
            
            # 检查文件是否存在
            if not os.path.exists(wordbook_path):
                raise Exception(f'单词本文件不存在: {wordbook_name}')
            
            # 使用兼容性读取方式，尝试多种编码
            encodings = ['utf-8', 'gbk', 'gb2312', 'cp936']
            lines = []
            
            for encoding in encodings:
                try:
                    with open(wordbook_path, 'r', encoding=encoding) as f:
                        lines = f.readlines()
                    break
                except UnicodeDecodeError:
                    continue
            
            if not lines:
                raise Exception('无法读取文件，尝试多种编码均失败')
            
            for line in lines:
                line = line.strip()
                if line:
                    # 兼容处理：移除可能的BOM标记
                    if line.startswith('\ufeff'):
                        line = line[1:]
                    
                    word_info = line
                    
                    # 解析每行数据，支持三种格式：
                    # 1. 序号→单词 词性 释义
                    # 2. 序号 单词 词性 释义
                    # 3. 单词 词性 释义（无序号）
                    # 4. 词组 词性 释义（如：make a proposal n 提出建议）
                    
                    # 第一步：处理包含→的格式
                    if '→' in line:
                        # 格式1：序号→单词 词性 释义
                        parts = line.split('→', 1)
                        if len(parts) == 2:
                            word_info = parts[1].strip()
                    
                    # 第二步：移除可能的序号前缀（数字+空格）
                    import re
                    word_info = re.sub(r'^\d+\s+', '', word_info)
                    
                    # 第三步：提取单词/词组
                    # 对于包含词性的情况，我们需要先识别词性
                    # 支持复合词性，如adj/n, v/n, n/adj等
                    pos_pattern = r'\s+(n|v|adj|adv|prep|conj|pron|num|art|interj|aux|modal|(?:n|v|adj|adv|prep|conj|pron|num|art|interj|aux|modal)/(?:n|v|adj|adv|prep|conj|pron|num|art|interj|aux|modal))\s+'
                    pos_match = re.search(pos_pattern, word_info, re.IGNORECASE)
                    
                    if pos_match:
                        # 包含词性
                        pos = pos_match.group(1).lower()
                        # 分离单词和释义
                        before_pos = word_info[:pos_match.start()].strip()
                        after_pos = word_info[pos_match.end():].strip()
                        
                        word = before_pos
                        meaning = after_pos
                    else:
                        # 不包含词性，使用空格分隔
                        # 对于单词：单词 释义
                        # 对于词组：词组（含空格） 释义
                        # 尝试以最后一个空格为分隔点
                        parts = word_info.rsplit(' ', 1)
                        if len(parts) == 2:
                            word = parts[0].strip()
                            meaning = parts[1].strip()
                            pos = ''
                        else:
                            # 格式不规范，跳过
                            continue
                    
                    # 确保单词不为空
                    if word:
                        self.words.append({
                            'word': word,
                            'meaning': meaning,
                            'pos': pos,
                            'proficiency': 0  # 默认熟练度为0
                        })
        except Exception as e:
            print(f'加载单词失败: {str(e)}')
            self.words = []
    
    def loadWrongWords(self):
        """从文件加载错题"""
        wrong_words_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'wrong_words.json')
        self.all_wrong_words = []
        
        try:
            if os.path.exists(wrong_words_file):
                # 检查文件大小，避免读取过大文件
                if os.path.getsize(wrong_words_file) > 1024 * 1024:  # 限制为1MB
                    print('错题文件过大，将清空')
                    self.all_wrong_words = []
                    return
                
                with open(wrong_words_file, 'r', encoding='utf-8') as f:
                    data = f.read()
                    if data.strip():
                        self.all_wrong_words = json.loads(data)
                    else:
                        self.all_wrong_words = []
                
                # 确保是列表类型
                if not isinstance(self.all_wrong_words, list):
                    self.all_wrong_words = []
                    print('错题数据格式错误，将清空')
                else:
                    print(f'成功加载 {len(self.all_wrong_words)} 个错题')
            else:
                print('错题文件不存在，将创建新文件')
        except json.JSONDecodeError as e:
            print(f'JSON解析错误: {str(e)}')
            self.all_wrong_words = []
        except Exception as e:
            print(f'加载错题失败: {str(e)}')
            self.all_wrong_words = []
    
    def saveWrongWords(self):
        """保存错题到文件"""
        wrong_words_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'wrong_words.json')
        
        try:
            # 合并当前会话的错题到总错题列表，去重
            for wrong_word in self.wrong_words:
                # 检查是否已存在相同的错题
                exists = False
                for existing in self.all_wrong_words:
                    if existing['word'] == wrong_word['word']:
                        exists = True
                        break
                if not exists:
                    self.all_wrong_words.append(wrong_word)
            
            # 保存到文件
            with open(wrong_words_file, 'w', encoding='utf-8') as f:
                json.dump(self.all_wrong_words, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f'保存错题失败: {str(e)}')
    
    def calculateAccuracy(self, user_word, correct_word):
        """计算用户输入与正确答案的正确率，最少需要匹配正确答案1/3的长度"""
        if not user_word and not correct_word:
            return 100.0
        
        # 计算正确答案的1/3长度作为最低要求
        correct_length = len(correct_word)
        min_required_length = max(1, correct_length // 3)  # 确保至少1个字符
        
        # 使用最长公共子串长度计算正确率
        def longest_common_substring(s1, s2):
            m = len(s1)
            n = len(s2)
            # 创建DP表
            dp = [[0] * (n + 1) for _ in range(m + 1)]
            max_length = 0
            
            for i in range(1, m + 1):
                for j in range(1, n + 1):
                    if s1[i-1] == s2[j-1]:
                        dp[i][j] = dp[i-1][j-1] + 1
                        max_length = max(max_length, dp[i][j])
                    else:
                        dp[i][j] = 0
            return max_length
        
        lcs_length = longest_common_substring(user_word, correct_word)
        
        # 如果匹配长度小于最低要求，降低正确率
        if lcs_length < min_required_length:
            # 对于小于最低要求的匹配，给予较低的基础分数
            base_score = 10  # 基础分数
            # 根据匹配长度与最低要求的比例计算额外分数
            extra_score = (lcs_length / min_required_length) * 20  # 最多20分
            accuracy = base_score + extra_score
        else:
            # 对于达到或超过最低要求的匹配，使用正常的正确率计算
            max_length = max(len(user_word), correct_length)
            accuracy = (lcs_length / max_length) * 100
        
        return accuracy
    
    def displayAccuracy(self, accuracy, user_word, correct_word):
        """显示正确率并高亮错误"""
        # 更新正确率标签
        self.accuracy_label.setText(f"🎯 正确率: {accuracy:.1f}%")
        self.accuracy_label.show()
        
        # 更新高亮显示
        highlighted_html = self.generateHighlightedText(user_word, correct_word)
        self.highlight_label.setText(highlighted_html)
        self.highlight_widget.show()
        
        # 更新正确答案标签
        self.correct_label.setText(f"✅ 正确答案: {correct_word}")
        self.correct_label.show()
    
    def generateHighlightedText(self, user_word, correct_word):
        """生成高亮HTML，红色表示错误，绿色表示正确"""
        # 简单的字符逐个比较，高亮不同的字符
        html = '<div style="font-family: Microsoft YaHei; font-size: 16px;">'
        
        # 创建比较网格
        max_len = max(len(user_word), len(correct_word))
        
        # 使用列表存储每个字符的状态
        user_chars = list(user_word)
        correct_chars = list(correct_word)
        
        # 填充较短的字符串
        while len(user_chars) < max_len:
            user_chars.append('')
        while len(correct_chars) < max_len:
            correct_chars.append('')
        
        # 比较并生成HTML
        html += '<span style="color: blue; font-weight: bold;">用户输入: </span>'
        for i in range(max_len):
            user_char = user_chars[i]
            correct_char = correct_chars[i]
            
            if user_char == correct_char:
                # 相同字符，绿色显示
                html += f'<span style="color: green;">{user_char}</span>'
            else:
                # 不同字符，红色显示
                html += f'<span style="color: red; font-weight: bold;">{user_char}</span>'
        
        html += '<br>'
        html += '<span style="color: blue; font-weight: bold;">正确答案: </span>'
        html += f'<span style="color: green;">{correct_word}</span>'
        
        html += '</div>'
        return html
        
    def nextWord(self):
        # 进入下一题
        self.current_word_index += 1
        self.updateQuizDisplay()
        
    def submitQuiz(self, normal_finish=False):
        # 停止计时器
        self.timer.stop()
        
        # 标记默写结束
        self.is_quiz_running = False
        
        # 交卷，显示结果
        total_words = len(self.quiz_words)
        correct_rate = (self.score / total_words) * 100 if total_words > 0 else 0
        
        # 格式化总用时，精确到毫秒
        total_seconds = self.elapsed_time_ms // 1000
        milliseconds = self.elapsed_time_ms % 1000
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        total_time = f"{hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}"
        
        if normal_finish:
            # 正常完成所有单词，显示完整结果
            result_text = f"""
            默写完成！
            总题数: {total_words}
            正确题数: {self.score}
            正确率: {correct_rate:.1f}%
            总用时: {total_time}
            """
            QMessageBox.information(self, '默写结果', result_text)
        else:
            # 提前交卷，不记录成绩，只显示当前进度
            answered_count = self.answered_count
            result_text = f"""
            已提前交卷！
            总题数: {total_words}
            已答: {answered_count}
            正确: {self.score}
            当前正确率: {correct_rate:.1f}%
            用时: {total_time}
            本次成绩不记录
            """
            QMessageBox.information(self, '提前交卷', result_text)
        
        # 重置界面，返回主菜单
        self.stacked_widget.setCurrentWidget(self.main_menu)
        
    def updateTimer(self):
        """更新计时器显示，精确到毫秒"""
        from PyQt5.QtCore import QDateTime
        if self.start_time:
            # 计算毫秒级时间差
            self.elapsed_time_ms = self.start_time.msecsTo(QDateTime.currentDateTime())
        else:
            self.elapsed_time_ms += 10  # 每次增加10毫秒（与timer间隔一致）
        
        # 格式化时间为 HH:MM:SS.ms
        total_seconds = self.elapsed_time_ms // 1000
        milliseconds = self.elapsed_time_ms % 1000
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        seconds = total_seconds % 60
        
        # 显示格式：HH:MM:SS.ms
        self.time_label.setText(f'用时: {hours:02d}:{minutes:02d}:{seconds:02d}.{milliseconds:03d}')
        
    def updateQuizDisplay(self):
        # 更新默写界面显示
        if self.current_word_index < len(self.quiz_words):
            current_word = self.quiz_words[self.current_word_index]
            
            # 判断是单词还是词组
            word_type = "词组" if " " in current_word['word'] else "单词"
            
            # 显示单词释义，添加类型标签（黄色背景，橙色文字）
            type_tag = f"<span style='background-color: yellow; color: orange; padding: 2px 8px; border-radius: 4px; font-weight: bold;'>{word_type}</span>"
            meaning_text = f"{type_tag} 释义: {current_word['meaning']}"
            if current_word['pos']:
                meaning_text += f" ({current_word['pos']})"
            self.meaning_label.setText(meaning_text)
            self.meaning_label.setTextFormat(Qt.RichText)
            
            # 清空输入和反馈
            self.answer_input.clear()
            self.feedback_label.setText('')
            
            # 更新进度
            current = self.current_word_index + 1
            total = len(self.quiz_words)
            self.progress_label.setText(f"进度: {current}/{total}")
            self.score_label.setText(f"得分: {self.score}")
            
            # 更新进度条
            progress_percent = int((current / total) * 100)
            self.progress_bar.setValue(progress_percent)
            self.progress_bar.setFormat(f"{progress_percent}% ({current}/{total})")
            
            # 启用输入和检查按钮，禁用下一题按钮
            self.answer_input.setEnabled(True)
            self.check_btn.setEnabled(True)
            self.next_btn.setEnabled(False)
            
            # 聚焦输入框
            self.answer_input.setFocus()
        else:
            # 正常完成所有单词，记录成绩
            self.submitQuiz(normal_finish=True)  # 添加参数区分正常完成和提前交卷
    
    def init_p2p_system(self):
        """初始化P2P系统"""
        # 启动P2P线程
        self.p2p_thread = threading.Thread(
            target=p2p_race.init_p2p_system,
            args=(self.p2p_gui_queue,),
            daemon=True
        )
        self.p2p_thread.start()
        
        # 启动GUI队列处理定时器
        self.p2p_timer = QTimer(self)
        self.p2p_timer.timeout.connect(self.process_p2p_queue)
        self.p2p_timer.start(100)  # 每100ms处理一次队列
    
    def process_p2p_queue(self):
        """处理P2P队列中的消息"""
        try:
            while True:
                task = self.p2p_gui_queue.get_nowait()
                # 处理P2P消息（简化版，仅保留必要功能）
                pass
        except queue.Empty:
            pass
    
    def saveSettings(self):
        """保存设置"""
        # 保存默写数量设置
        self.quiz_count = self.quiz_count_spin.value()
        
        QMessageBox.information(self, '成功', '设置已保存')
    
    def refreshAvailableWordbooks(self):
        """刷新可用单词本列表"""
        self.available_wordbooks.clear()
        
        try:
            # 获取data/world目录下的所有txt文件
            wordbook_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'world')
            if not os.path.exists(wordbook_dir):
                os.makedirs(wordbook_dir)
            
            available_wordbooks = []
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    available_wordbooks.append(filename)
            
            # 添加到列表
            for wordbook in available_wordbooks:
                self.available_wordbooks.addItem(wordbook)
            
        except Exception as e:
            QMessageBox.critical(self, '错误', f'刷新单词本列表失败: {str(e)}')
    
    def importWordbook(self):
        """导入单词本"""
        # 打开文件选择对话框
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "选择单词本文件",
            "",
            "文本文件 (*.txt);;所有文件 (*.*)"
        )
        
        if not file_path:
            return  # 用户取消选择
        
        try:
            # 获取文件名
            file_name = os.path.basename(file_path)
            
            # 目标保存目录
            wordbook_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'data', 'world')
            
            # 复制文件到目标目录
            shutil.copy2(file_path, os.path.join(wordbook_dir, file_name))
            
            # 刷新可用单词本列表
            self.refreshAvailableWordbooks()
            
            QMessageBox.information(self, '成功', f'单词本 {file_name} 导入成功')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'导入单词本失败: {str(e)}')
    
    def showDailyQuiz(self):
        """显示日常默写界面"""
        self.stacked_widget.setCurrentWidget(self.daily_quiz)
        # 开始默写
        self.startQuiz()
    
    def showSettings(self):
        """显示设置界面"""
        self.stacked_widget.setCurrentWidget(self.settings)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create('Fusion'))
    window = WordQuizSubmodule()
    window.show()
    sys.exit(app.exec_())
