import sys
import os
import threading
import time
import queue
import json
import shutil

from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton, QLabel, QMessageBox, 
    QStackedWidget, QStyleFactory, QLineEdit, QListWidget, QTextEdit, QListWidgetItem, 
    QProgressBar, QGridLayout, QSpinBox, QFormLayout, QFileDialog, QTableWidgetItem, 
    QScrollArea, QTableWidget, QHeaderView, QComboBox, QSizePolicy, QGroupBox
)
from PyQt5.QtCore import Qt, QTimer, QPropertyAnimation, QEasingCurve, QRect, QPoint, QParallelAnimationGroup
from PyQt5.QtGui import QFont, QColor, QTextCharFormat

# 导入P2P竞速模块
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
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

class WordQuizApp(QMainWindow):
    def __init__(self):
        super().__init__()
        self.loadSettings()  # 加载应用设置（包括首次启动检测）
        self.loadWrongWords()  # 先加载错题
        self.loadWordProficiency()  # 加载单词熟练度数据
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
        self.saved_ranges = self.loadSavedRanges()  # 加载保存的范围设置
        
        # 从目录中读取第一个可用的单词本
        self.loadFirstAvailableWordbook()
        
        # 启动P2P系统
        self.init_p2p_system()
        
        # 初始化主题系统
        self.initThemeSystem()
        
        self.initUI()  # 初始化UI
        
        # 检查是否需要显示首次启动引导
        self.is_first_launch = not self.app_settings.get('onboarding_completed', False)
        self.onboarding_overlay = None
        
    def initUI(self):
        # 设置窗口标题
        self.setWindowTitle('单词默写程序')
        
        # 获取屏幕分辨率
        screen = QApplication.desktop().screenGeometry()
        screen_width = screen.width()
        screen_height = screen.height()
        
        # 设置窗口大小为屏幕的80%，并保持16:9比例
        target_width = int(screen_width * 0.8)
        target_height = int(target_width * 9 / 16)  # 16:9比例
        
        # 确保高度不超过屏幕高度的80%
        if target_height > screen_height * 0.8:
            target_height = int(screen_height * 0.8)
            target_width = int(target_height * 16 / 9)  # 保持16:9比例
        
        # 设置窗口大小和位置
        self.resize(target_width, target_height)
        self.move((screen_width - target_width) // 2, (screen_height - target_height) // 2)
        
        # 设置全局字体
        self.setFont(QFont('Microsoft YaHei', 12))
        
        # 创建堆叠窗口，用于切换不同界面
        self.stacked_widget = AnimatedStackedWidget()
        self.setCentralWidget(self.stacked_widget)
        
        # 允许窗口大小调整，但保持16:9比例
        self.setMinimumSize(1024, 576)  # 设置16:9的最小尺寸，确保可用性
        
        # 创建各个界面
        self.createMainMenu()
        self.createDailyQuiz()
        self.createOnlineRace()
        self.createRanking()
        self.createSettings()
        self.createWrongWords()
        self.createRecords()
        self.createRangeSelection()
        self.createWordPreview()
        self.createWordProficiency()  # 创建单词熟练度界面
        
        # 初始显示主菜单
        self.stacked_widget.setCurrentWidget(self.main_menu)
        
    def createMainMenu(self):
        # 创建自定义笔刷按钮类
        from PyQt5.QtWidgets import QPushButton, QWidget
        from PyQt5.QtGui import QPainter, QBrush, QPen, QLinearGradient, QFont, QColor
        from PyQt5.QtCore import Qt, QTimer, QRect, QPoint
        
        class BrushButton(QPushButton):
            def __init__(self, text, color=None, parent=None, theme=None, interface_type='main_menu'):
                super().__init__(text, parent)
                self.setFixedSize(400, 60)  # 固定大小
                self.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
                
                # 动画属性
                self.animation_progress = 0.0  # 0-1之间的进度值
                self.is_entering = True  # 是否正在进入（鼠标悬停）
                self.animation_running = False
                self.brush_width = 20  # 笔刷宽度
                
                # 设置按钮颜色，默认蓝色
                if color is None:
                    self.brush_color = QColor(33, 150, 243)
                else:
                    self.brush_color = color
                
                # 使用主题颜色，确保文字和边框可见
                if theme:
                    # 根据界面类型选择相应的颜色变量
                    if interface_type == 'main_menu':
                        text_color = theme['main_menu_btn_text']
                        border_color = theme['main_menu_btn_border']
                        card_color = theme['main_menu_btn_bg']
                    elif interface_type == 'quiz':
                        text_color = theme['quiz_btn_text']
                        border_color = theme['border_color']
                        card_color = theme['quiz_btn_bg']
                    elif interface_type == 'wrong_words':
                        text_color = theme['wrong_words_text']
                        border_color = theme['border_color']
                        card_color = theme['wrong_words_card']
                    elif interface_type == 'settings':
                        text_color = theme['settings_text']
                        border_color = theme['border_color']
                        card_color = theme['settings_card']
                    else:
                        # 默认使用主题基础颜色
                        text_color = theme['text_color']
                        border_color = theme['border_color']
                        card_color = theme['card_color']
                else:
                    # 默认颜色，确保可见
                    text_color = '#333333'
                    border_color = '#e0e0e0'
                    card_color = '#ffffff'
                
                # 设置按钮样式，确保边框可见，文字颜色正确
                self.setStyleSheet(f"""
                    QPushButton {{
                        background-color: {card_color};
                        color: {text_color};
                        border: 2px solid {border_color};
                        border-radius: 8px;
                        padding: 0 20px;
                        font-weight: bold;
                    }}
                """)
                
                # 创建定时器用于动画
                self.timer = QTimer(self)
                self.timer.timeout.connect(self.updateAnimation)
                self.timer.setInterval(20)  # 50fps，流畅的动画帧率
                
                # 添加阴影效果
                from PyQt5.QtWidgets import QGraphicsDropShadowEffect
                self.shadow = QGraphicsDropShadowEffect(self)
                self.shadow.setColor(QColor(0, 0, 0, 30))
                self.shadow.setBlurRadius(10)
                self.shadow.setOffset(0, 2)
                self.setGraphicsEffect(self.shadow) 
            
            def enterEvent(self, event):
                super().enterEvent(event)
                # 鼠标进入时，开始从左到右的动画
                self.is_entering = True
                self.animation_running = True
                self.timer.start()
                
                # 增强阴影效果
                shadow_animation = QPropertyAnimation(self.shadow, b"blurRadius")
                shadow_animation.setDuration(200)
                shadow_animation.setStartValue(10)
                shadow_animation.setEndValue(15)
                shadow_animation.setEasingCurve(QEasingCurve.OutQuad)
                shadow_animation.start()
                
                # 调整阴影偏移
                offset_animation = QPropertyAnimation(self.shadow, b"offset")
                offset_animation.setDuration(200)
                offset_animation.setStartValue(QPoint(0, 2))
                offset_animation.setEndValue(QPoint(0, 4))
                offset_animation.setEasingCurve(QEasingCurve.OutQuad)
                offset_animation.start()
                
                # 调整阴影颜色
                # 使用QTimer实现颜色渐变，因为QPropertyAnimation不支持QColor直接动画
                self.color_step = 0
                self.color_timer = QTimer(self)
                self.color_timer.timeout.connect(self.updateShadowColor)
                self.color_timer.setInterval(16)  # 60fps
                self.color_timer.start()
            
            def updateShadowColor(self):
                """更新阴影颜色，从初始色渐变到主题色"""
                self.color_step += 1
                max_steps = 12  # 12 steps * 16ms = ~200ms
                
                if self.color_step <= max_steps:
                    # 计算当前颜色
                    alpha = 30 + int(20 * (self.color_step / max_steps))  # 30 -> 50
                    r = 0 + int(33 * (self.color_step / max_steps))  # 0 -> 33
                    g = 0 + int(150 * (self.color_step / max_steps))  # 0 -> 150
                    b = 0 + int(243 * (self.color_step / max_steps))  # 0 -> 243
                    
                    self.shadow.setColor(QColor(r, g, b, alpha))
                else:
                    self.color_timer.stop()
            
            def leaveEvent(self, event):
                super().leaveEvent(event)
                # 鼠标离开时，开始从右到左的动画
                self.is_entering = False
                self.animation_running = True
                self.timer.start()
                
                # 恢复阴影效果
                shadow_animation = QPropertyAnimation(self.shadow, b"blurRadius")
                shadow_animation.setDuration(200)
                shadow_animation.setStartValue(15)
                shadow_animation.setEndValue(10)
                shadow_animation.setEasingCurve(QEasingCurve.OutQuad)
                shadow_animation.start()
                
                # 调整阴影偏移
                offset_animation = QPropertyAnimation(self.shadow, b"offset")
                offset_animation.setDuration(200)
                offset_animation.setStartValue(QPoint(0, 4))
                offset_animation.setEndValue(QPoint(0, 2))
                offset_animation.setEasingCurve(QEasingCurve.OutQuad)
                offset_animation.start()
                
                # 调整阴影颜色回到初始值
                if hasattr(self, 'color_timer'):
                    self.color_timer.stop()
                
                self.shadow.setColor(QColor(0, 0, 0, 30))
            
            def updateAnimation(self):
                # 更新动画进度
                if self.is_entering:
                    # 进入动画：从左到右（进度从0到1）
                    self.animation_progress += 0.05
                    if self.animation_progress >= 1.0:
                        self.animation_progress = 1.0
                        self.animation_running = False
                        self.timer.stop()
                else:
                    # 离开动画：从右到左（进度从1到0）
                    self.animation_progress -= 0.05
                    if self.animation_progress <= 0.0:
                        self.animation_progress = 0.0
                        self.animation_running = False
                        self.timer.stop()
                # 重绘按钮
                self.update()
            
            def paintEvent(self, event):
                # 调用父类绘制，确保按钮基础样式正确
                super().paintEvent(event)
                
                # 创建画家
                painter = QPainter(self)
                painter.setRenderHint(QPainter.Antialiasing)
                
                # 获取按钮尺寸
                btn_rect = self.rect()
                width = btn_rect.width()
                height = btn_rect.height()
                radius = 8  # 圆角半径
                
                # 笔刷厚度 - 增大厚度使效果更明显
                brush_thickness = 20
                
                # 计算当前进度对应的位置（从左到右）
                current_pos = int(self.animation_progress * width)
                
                # 创建自定义颜色画笔，用于绘制包裹按钮的边框
                pen = QPen(self.brush_color, brush_thickness)
                pen.setJoinStyle(Qt.RoundJoin)
                pen.setCapStyle(Qt.RoundCap)
                
                painter.setPen(pen)
                painter.setBrush(Qt.transparent)
                
                # 绘制完整的边框路径，但只显示到当前进度的位置
                # 创建边框路径
                border_rect = btn_rect.adjusted(-brush_thickness, -brush_thickness, brush_thickness, brush_thickness)
                
                # 根据当前进度创建裁剪区域
                clip_rect = QRect(0, 0, current_pos + brush_thickness, height + 2 * brush_thickness)
                clip_rect.moveTopLeft(border_rect.topLeft())
                
                # 设置裁剪区域
                painter.setClipRect(clip_rect)
                
                # 绘制完整的包裹边框
                painter.drawRoundedRect(border_rect, radius + brush_thickness, radius + brush_thickness)
                
                # 重置裁剪区域
                painter.setClipping(False)
                
                # 绘制内部高亮效果 - 增强高亮效果
                highlight_opacity = self.animation_progress
                highlight_brush = QBrush(QColor(self.brush_color.red(), self.brush_color.green(), self.brush_color.blue(), int(120 * highlight_opacity)))
                
                painter.setBrush(highlight_brush)
                painter.setPen(Qt.transparent)
                
                # 绘制内部高亮
                painter.drawRoundedRect(btn_rect, radius, radius)
                
                # 绘制动态笔刷效果
                if self.animation_running:
                    # 笔刷宽度 - 增大宽度使效果更明显
                    dynamic_brush_width = 100
                    
                    # 计算笔刷位置
                    brush_left = current_pos - dynamic_brush_width
                    brush_right = current_pos
                    
                    # 确保笔刷在按钮范围内
                    brush_left = max(0, brush_left)
                    brush_right = min(width, brush_right)
                    
                    # 创建渐变笔刷效果 - 增强透明度和颜色对比度
                    brush_gradient = QLinearGradient(brush_left, 0, brush_right, 0)
                    brush_gradient.setColorAt(0, Qt.transparent)
                    brush_gradient.setColorAt(0.3, QColor(self.brush_color.red(), self.brush_color.green(), self.brush_color.blue(), 200))
                    brush_gradient.setColorAt(0.5, QColor(self.brush_color.red(), self.brush_color.green(), self.brush_color.blue(), 255))
                    brush_gradient.setColorAt(0.7, QColor(self.brush_color.red(), self.brush_color.green(), self.brush_color.blue(), 200))
                    brush_gradient.setColorAt(1, Qt.transparent)
                    
                    # 绘制笔刷效果
                    painter.setBrush(QBrush(brush_gradient))
                    painter.setPen(Qt.transparent)
                    
                    # 绘制笔刷痕迹，覆盖整个按钮高度
                    brush_rect = QRect(brush_left, 0, brush_right - brush_left, height)
                    painter.drawRoundedRect(brush_rect, radius, radius)
        
        # 主菜单界面
        self.main_menu = QWidget()
        
        # 创建主布局
        main_layout = QVBoxLayout(self.main_menu)
        main_layout.setContentsMargins(0, 0, 0, 0)
        
        # 创建背景标签，用于显示背景图片
        from PyQt5.QtCore import Qt
        from PyQt5.QtGui import QPixmap
        import os
        
        # 创建背景标签，不添加到布局中，而是作为绝对定位的子组件
        background_label = QLabel(self.main_menu)
        background_label.setObjectName("background_label")
        background_label.setAlignment(Qt.AlignCenter)
        background_label.setGeometry(self.main_menu.rect())  # 设置初始几何形状
        background_label.setAutoFillBackground(True)
        
        # 尝试加载背景图片，使用程序所在目录的bg.jpg
        current_dir = os.path.dirname(os.path.abspath(__file__))
        bg_path = os.path.join(current_dir, 'bg.jpg')
        
        # 如果图片存在则设置为背景，否则使用默认背景色
        if os.path.exists(bg_path):
            pixmap = QPixmap(bg_path)
            background_label.setPixmap(pixmap.scaled(self.main_menu.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
            # 图片存在时，确保background_label背景透明
            background_label.setStyleSheet("background-color: transparent;")
        else:
            # 设置默认背景色，使用主题颜色
            background_color = self.theme['main_menu_bg']
            # 同时设置main_menu和background_label的背景色
            self.main_menu.setStyleSheet(f"background-color: {background_color};")
            background_label.setStyleSheet(f"background-color: {background_color};")
        
        # 创建滚动区域，让背景图片完全可见
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        # 设置滚动区域背景为完全透明，让背景图片完全显示
        scroll_area.setStyleSheet("background-color: transparent;")
        scroll_area.setAlignment(Qt.AlignCenter)  # 设置滚动区域内容居中对齐
        
        # 创建内容容器
        content_widget = QWidget()
        content_widget.setStyleSheet("background-color: transparent;")
        layout = QVBoxLayout(content_widget)
        layout.setAlignment(Qt.AlignCenter)  # 改为居中对齐
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 自定义渐变文字标签类
        class GradientLabel(QLabel):
            def __init__(self, text, parent=None):
                super().__init__(text, parent)
                self.gradient_colors = [QColor(255, 215, 0), QColor(147, 112, 219)]  # 黄紫色渐变
            
            def paintEvent(self, event):
                painter = QPainter(self)
                painter.setRenderHint(QPainter.Antialiasing)
                painter.setRenderHint(QPainter.TextAntialiasing)
                
                # 获取文字矩形
                rect = self.rect()
                
                # 创建线性渐变
                gradient = QLinearGradient(rect.left(), 0, rect.right(), 0)
                gradient.setColorAt(0, self.gradient_colors[0])
                gradient.setColorAt(1, self.gradient_colors[1])
                
                # 设置渐变笔刷
                painter.setPen(QPen(gradient, 0))
                
                # 设置字体
                painter.setFont(self.font())
                
                # 绘制文字
                painter.drawText(rect, self.alignment() | Qt.TextWordWrap, self.text())
        
        # 标题
        title = GradientLabel('千练win world')
        title.setFont(QFont('Microsoft YaHei', 48, QFont.Bold))  # 放大字体到48
        title.setAlignment(Qt.AlignCenter)  # 标题居中对齐
        title.setWordWrap(True)
        layout.addSpacing(50)
        layout.addWidget(title)
        layout.addSpacing(30)
        
        # 按钮容器
        button_layout = QVBoxLayout()
        button_layout.setSpacing(20)
        button_layout.setAlignment(Qt.AlignCenter)  # 按钮容器居中对齐
        
        # 获取窗口宽度，动态计算按钮大小（16:9优化）
        window_width = self.width()
        # 按钮宽度设置为窗口宽度的40%，最大不超过400px，最小300px
        btn_width = min(max(int(window_width * 0.4), 300), 400)
        btn_height = 60  # 保持固定高度
        
        # 开始日常默写按钮
        self.daily_quiz_btn = BrushButton('📝 开始日常默写', theme=self.theme, interface_type='main_menu')
        self.daily_quiz_btn.setFixedSize(btn_width, btn_height)
        self.daily_quiz_btn.clicked.connect(self.showDailyQuiz)
        button_layout.addWidget(self.daily_quiz_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 联机竞速按钮
        self.online_race_btn = BrushButton('🏁 联机竞速', theme=self.theme, interface_type='main_menu')
        self.online_race_btn.setFixedSize(btn_width, btn_height)
        self.online_race_btn.clicked.connect(self.showOnlineRace)
        button_layout.addWidget(self.online_race_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 排行榜按钮
        self.ranking_btn = BrushButton('🏆 排行榜（本地）', theme=self.theme, interface_type='main_menu')
        self.ranking_btn.setFixedSize(btn_width, btn_height)
        self.ranking_btn.clicked.connect(self.showRanking)
        button_layout.addWidget(self.ranking_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 错题本按钮
        self.wrong_words_btn = BrushButton('📚 错题本', theme=self.theme, interface_type='main_menu')
        self.wrong_words_btn.setFixedSize(btn_width, btn_height)
        self.wrong_words_btn.clicked.connect(self.showWrongWords)
        button_layout.addWidget(self.wrong_words_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 默写记录按钮
        self.record_btn = BrushButton('📊 默写记录', theme=self.theme, interface_type='main_menu')
        self.record_btn.setFixedSize(btn_width, btn_height)
        self.record_btn.clicked.connect(self.showRecords)
        button_layout.addWidget(self.record_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 设置按钮
        self.settings_btn = BrushButton('⚙️ 设置', theme=self.theme, interface_type='main_menu')
        self.settings_btn.setFixedSize(btn_width, btn_height)
        self.settings_btn.clicked.connect(self.showSettings)
        button_layout.addWidget(self.settings_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 单词预览按钮
        self.word_preview_btn = BrushButton('👁️ 单词预览', theme=self.theme, interface_type='main_menu')
        self.word_preview_btn.setFixedSize(btn_width, btn_height)
        self.word_preview_btn.clicked.connect(self.showWordPreview)
        button_layout.addWidget(self.word_preview_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        # 单词熟练度按钮
        self.proficiency_btn = BrushButton('📊 单词熟练度', theme=self.theme, interface_type='main_menu')
        self.proficiency_btn.setFixedSize(btn_width, btn_height)
        self.proficiency_btn.clicked.connect(self.showWordProficiency)
        button_layout.addWidget(self.proficiency_btn, alignment=Qt.AlignCenter)  # 改为居中对齐
        
        layout.addLayout(button_layout)
        layout.addStretch()
        
        # 设置内容容器的最大宽度，确保按钮组固定宽度
        content_widget.setMaximumWidth(500)  # 设置最大宽度，确保按钮组不会过于分散
        
        # 将内容容器添加到滚动区域
        scroll_area.setWidget(content_widget)
        
        # 将滚动区域添加到主布局
        main_layout.addWidget(scroll_area)
        
        # 设置背景标签为底层，确保它不会覆盖其他组件
        background_label.stackUnder(scroll_area)
        
        # 添加窗口大小变化事件处理，确保背景图片始终填满窗口
        self.main_menu.resizeEvent = lambda event: self.updateMainMenuBackground(event, background_label, bg_path)
        
        self.stacked_widget.addWidget(self.main_menu)
        
        # 创建错题本界面
        self.createWrongWords()
    
    def initThemeSystem(self):
        """初始化主题系统，定义预设主题和当前主题"""
        # 定义现代预设主题，基于2025年设计趋势
        self.themes = {
            'modern_light': {
                # 基础颜色 - 高饱和、强对比配色
                'primary_color': '#6366f1',  # 靛蓝
                'secondary_color': '#ec4899',  # 粉色
                'accent_color': '#f59e0b',     # 橙色
                'danger_color': '#ef4444',     # 红色
                
                # 文本颜色
                'text_color': '#1f2937',       # 深灰
                'text_secondary': '#6b7280',    # 中灰
                
                # 背景颜色
                'background_color': '#f9fafb',  # 浅灰
                'card_color': 'rgba(255, 255, 255, 0.8)',  # 玻璃拟态效果
                'border_color': 'rgba(229, 231, 235, 0.8)',
                
                # 主菜单专用颜色
                'main_menu_text': '#1f2937',       # 主菜单文本颜色
                'main_menu_bg': '#f9fafb',          # 主菜单背景颜色
                'main_menu_btn_text': '#ffffff',    # 主菜单按钮文本颜色
                'main_menu_btn_border': '#6366f1',  # 主菜单按钮边框颜色
                'main_menu_btn_bg': '#6366f1',      # 主菜单按钮背景颜色
                
                # 默写界面专用颜色
                'quiz_text': '#1f2937',             # 默写文本颜色
                'quiz_bg': '#f9fafb',               # 默写背景颜色
                'quiz_input_text': '#1f2937',       # 默写输入文本颜色
                'quiz_input_bg': '#ffffff',         # 默写输入背景颜色
                'quiz_card': 'rgba(255, 255, 255, 0.9)',  # 默写卡片颜色
                'quiz_btn_bg': '#6366f1',           # 默写按钮背景颜色
                
                # 错题本专用颜色
                'wrong_words_text': '#1f2937',      # 错题本文本颜色
                'wrong_words_bg': '#f9fafb',        # 错题本背景颜色
                'wrong_words_card': 'rgba(255, 255, 255, 0.9)',  # 错题本卡片颜色
                
                # 设置界面专用颜色
                'settings_text': '#1f2937',         # 设置文本颜色
                'settings_card': 'rgba(255, 255, 255, 0.9)',  # 设置卡片颜色
                
                # 界面专用颜色
                'sidebar_color': 'rgba(255, 255, 255, 0.7)',
                'scroll_area_bg': 'rgba(255, 255, 255, 0.5)',
                'settings_group_bg': 'rgba(255, 255, 255, 0.7)',
                
                # 状态颜色
                'success_color': '#10b981',     # 绿色
                'error_color': '#ef4444',       # 红色
                'warning_color': '#f59e0b',     # 橙色
                
                # 交互颜色
                'hover_color': '#4f46e5',       # 深靛蓝
                'active_color': '#3b82f6',      # 蓝色
                
                # 玻璃拟态效果颜色
                'glass_bg': 'rgba(255, 255, 255, 0.3)',
                'glass_border': 'rgba(255, 255, 255, 0.5)',
                'glass_shadow': 'rgba(0, 0, 0, 0.1)'
            },
            'modern_dark': {
                # 基础颜色 - 深色模式
                'primary_color': '#818cf8',     # 亮靛蓝
                'secondary_color': '#f472b6',   # 亮粉色
                'accent_color': '#fbbf24',      # 亮橙色
                'danger_color': '#f87171',      # 亮红色
                
                # 文本颜色
                'text_color': '#f9fafb',        # 浅灰
                'text_secondary': '#d1d5db',    # 中灰
                
                # 背景颜色
                'background_color': '#111827',  # 深蓝黑
                'card_color': 'rgba(31, 41, 55, 0.8)',  # 玻璃拟态效果
                'border_color': 'rgba(55, 65, 81, 0.8)',
                
                # 主菜单专用颜色
                'main_menu_text': '#f9fafb',       # 主菜单文本颜色
                'main_menu_bg': '#111827',          # 主菜单背景颜色
                'main_menu_btn_text': '#ffffff',    # 主菜单按钮文本颜色
                'main_menu_btn_border': '#818cf8',  # 主菜单按钮边框颜色
                'main_menu_btn_bg': '#818cf8',      # 主菜单按钮背景颜色
                
                # 默写界面专用颜色
                'quiz_text': '#f9fafb',             # 默写文本颜色
                'quiz_bg': '#111827',               # 默写背景颜色
                'quiz_input_text': '#f9fafb',       # 默写输入文本颜色
                'quiz_input_bg': '#374151',         # 默写输入背景颜色
                'quiz_card': 'rgba(31, 41, 55, 0.9)',  # 默写卡片颜色
                'quiz_btn_bg': '#818cf8',           # 默写按钮背景颜色
                
                # 错题本专用颜色
                'wrong_words_text': '#f9fafb',      # 错题本文本颜色
                'wrong_words_bg': '#111827',        # 错题本背景颜色
                'wrong_words_card': 'rgba(31, 41, 55, 0.9)',  # 错题本卡片颜色
                
                # 设置界面专用颜色
                'settings_text': '#f9fafb',         # 设置文本颜色
                'settings_card': 'rgba(31, 41, 55, 0.9)',  # 设置卡片颜色
                
                # 界面专用颜色
                'sidebar_color': 'rgba(31, 41, 55, 0.7)',
                'scroll_area_bg': 'rgba(31, 41, 55, 0.5)',
                'settings_group_bg': 'rgba(31, 41, 55, 0.7)',
                
                # 状态颜色
                'success_color': '#34d399',     # 亮绿色
                'error_color': '#f87171',       # 亮红色
                'warning_color': '#fbbf24',     # 亮橙色
                
                # 交互颜色
                'hover_color': '#6366f1',       # 靛蓝
                'active_color': '#60a5fa',      # 亮蓝色
                
                # 玻璃拟态效果颜色
                'glass_bg': 'rgba(31, 41, 55, 0.3)',
                'glass_border': 'rgba(55, 65, 81, 0.5)',
                'glass_shadow': 'rgba(0, 0, 0, 0.3)'
            },
            'gradient_light': {
                # 基础颜色 - 渐变主题
                'primary_color': '#4facfe',     # 渐变蓝
                'secondary_color': '#00f2fe',   # 渐变青
                'accent_color': '#43e97b',      # 渐变绿
                'danger_color': '#fa709a',      # 渐变粉
                
                # 文本颜色
                'text_color': '#2d3748',        # 深灰
                'text_secondary': '#718096',    # 中灰
                
                # 背景颜色 - 使用渐变
                'background_color': '#f0f9ff',  # 浅蓝
                'card_color': 'rgba(255, 255, 255, 0.85)',
                'border_color': 'rgba(209, 213, 219, 0.8)',
                
                # 主菜单专用颜色
                'main_menu_text': '#2d3748',       # 主菜单文本颜色
                'main_menu_bg': '#f0f9ff',          # 主菜单背景颜色
                'main_menu_btn_text': '#ffffff',    # 主菜单按钮文本颜色
                'main_menu_btn_border': '#4facfe',  # 主菜单按钮边框颜色
                'main_menu_btn_bg': '#4facfe',      # 主菜单按钮背景颜色
                
                # 默写界面专用颜色
                'quiz_text': '#2d3748',             # 默写文本颜色
                'quiz_bg': '#f0f9ff',               # 默写背景颜色
                'quiz_input_text': '#2d3748',       # 默写输入文本颜色
                'quiz_input_bg': '#ffffff',         # 默写输入背景颜色
                'quiz_card': 'rgba(255, 255, 255, 0.9)',  # 默写卡片颜色
                'quiz_btn_bg': '#4facfe',           # 默写按钮背景颜色
                
                # 错题本专用颜色
                'wrong_words_text': '#2d3748',      # 错题本文本颜色
                'wrong_words_bg': '#f0f9ff',        # 错题本背景颜色
                'wrong_words_card': 'rgba(255, 255, 255, 0.9)',  # 错题本卡片颜色
                
                # 设置界面专用颜色
                'settings_text': '#2d3748',         # 设置文本颜色
                'settings_card': 'rgba(255, 255, 255, 0.9)',  # 设置卡片颜色
                
                # 界面专用颜色
                'sidebar_color': 'rgba(255, 255, 255, 0.75)',
                'scroll_area_bg': 'rgba(255, 255, 255, 0.6)',
                'settings_group_bg': 'rgba(255, 255, 255, 0.75)',
                
                # 状态颜色
                'success_color': '#38bdf8',     # 亮蓝
                'error_color': '#fb7185',       # 亮粉
                'warning_color': '#fbbf24',     # 亮橙
                
                # 交互颜色
                'hover_color': '#0ea5e9',       # 深天蓝
                'active_color': '#0284c7',      # 深蓝
                
                # 玻璃拟态效果颜色
                'glass_bg': 'rgba(255, 255, 255, 0.4)',
                'glass_border': 'rgba(255, 255, 255, 0.6)',
                'glass_shadow': 'rgba(0, 0, 0, 0.15)'
            }
        }
        
        # 当前主题，默认为现代深色主题
        self.current_theme = 'modern_dark'
        self.theme = self.themes[self.current_theme]
        self.applyTheme(self.current_theme)
    
    def applyTheme(self, theme_name):
        """应用指定主题到所有UI组件
        
        Args:
            theme_name: 主题名称，必须是themes字典中的键
        """
        if theme_name not in self.themes:
            theme_name = 'modern_dark'  # 使用默认主题modern_dark，而不是不存在的'default'
        
        self.current_theme = theme_name
        self.theme = self.themes[theme_name]
        
        # 应用全局样式
        app = QApplication.instance()
        if app:
            app.setStyle(QStyleFactory.create('Fusion'))
            
            # 生成全局样式表
            global_stylesheet = self.generateGlobalStylesheet()
            # 先重置所有样式
            app.setStyleSheet('')
            # 应用新的全局样式表
            app.setStyleSheet(global_stylesheet)
        
        # 更新所有已创建的UI组件
        self.updateAllThemes()
    
    def updateAllThemes(self):
        """更新所有界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'main_menu'):
            self.updateMainMenuTheme()
        if hasattr(self, 'daily_quiz'):
            self.updateDailyQuizTheme()
        if hasattr(self, 'online_race'):
            self.updateOnlineRaceTheme()
        if hasattr(self, 'settings'):
            self.updateSettingsTheme()
        if hasattr(self, 'word_preview'):
            self.updateWordPreviewTheme()
        if hasattr(self, 'wrong_words_view'):
            self.updateWrongWordsTheme()
        if hasattr(self, 'range_selection'):
            self.updateRangeSelectionTheme()
    
    def updateMainMenuTheme(self):
        """更新主菜单的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'main_menu'):
            # 主菜单背景由全局样式表管理
            pass
    
    def updateDailyQuizTheme(self):
        """更新日常默写界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'daily_quiz'):
            # 日常默写界面由全局样式表管理
            pass
    
    def updateOnlineRaceTheme(self):
        """更新联机竞速界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'online_race'):
            # 联机竞速界面由全局样式表管理
            pass
    
    def updateSettingsTheme(self):
        """更新设置界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'settings'):
            # 设置界面由全局样式表管理
            pass
    
    def updateWordPreviewTheme(self):
        """更新单词预览界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'word_preview'):
            # 单词预览界面由全局样式表管理
            pass
    
    def updateWrongWordsTheme(self):
        """更新错题本界面的主题样式
        
        只更新特殊组件，普通组件依赖全局样式表
        """
        if hasattr(self, 'wrong_words_view'):
            # 错题本界面由全局样式表管理
            pass
    
    def generateGlobalStylesheet(self):
        """生成全局样式表，基于2025年现代设计趋势
        
        Returns:
            str: 生成的全局样式表
        """
        # 简化的现代样式表，减少复杂度，注意转义大括号
        return f"""
        /* 全局样式 - 现代设计趋势 */
        QMainWindow, QWidget, QDialog {{
            background-color: {self.theme['background_color']};
            color: {self.theme['text_color']};
            font-family: 'Microsoft YaHei', 'Segoe UI', Arial, sans-serif;
        }}
        
        /* 标题样式 */
        QLabel {{
            color: {self.theme['text_color']};
            font-weight: 500;
        }}
        
        /* 按钮样式 - 现代圆角设计 */
        QPushButton {{
            background-color: {self.theme['primary_color']};
            color: white;
            border: none;
            border-radius: 12px;
            padding: 10px 20px;
            font-weight: 600;
            font-size: 14px;
        }}
        
        QPushButton:hover {{
            background-color: {self.theme['hover_color']};
        }}
        
        QPushButton:pressed {{
            background-color: {self.theme['active_color']};
        }}
        
        /* 输入框样式 */
        QLineEdit, QSpinBox, QComboBox, QTextEdit, QListWidget {{
            background-color: {self.theme['card_color']};
            color: {self.theme['text_color']};
            border: 2px solid {self.theme['border_color']};
            border-radius: 12px;
            padding: 12px 16px;
            font-size: 14px;
        }}
        
        QLineEdit:focus, QSpinBox:focus, QComboBox:focus, QTextEdit:focus {{
            border-color: {self.theme['primary_color']};
        }}
        
        /* 滚动区域样式 */
        QScrollArea {{
            background-color: transparent;
            border: none;
        }}
        
        /* 侧边栏样式 */
        QWidget#sidebar {{
            background-color: {self.theme['sidebar_color']};
            border-radius: 16px;
            padding: 24px;
            border: 1px solid {self.theme['border_color']};
        }}
        
        /* 内容区域样式 */
        QWidget#content_section {{
            background-color: {self.theme['card_color']};
            border: 1px solid {self.theme['border_color']};
            border-radius: 20px;
            padding: 48px;
        }}
        
        /* 进度条样式 */
        QProgressBar {{
            border: none;
            border-radius: 20px;
            background-color: rgba(0, 0, 0, 0.08);
            height: 12px;
            color: transparent;
        }}
        
        QProgressBar::chunk {{
            background-color: {self.theme['primary_color']};
            border-radius: 20px;
        }}
        
        /* 表格样式 */
        QTableWidget {{
            background-color: {self.theme['card_color']};
            color: {self.theme['text_color']};
            border: 1px solid {self.theme['border_color']};
            border-radius: 12px;
            selection-background-color: {self.theme['primary_color']};
            selection-color: white;
            alternate-background-color: rgba(0, 0, 0, 0.02);
        }}
        
        QTableWidget::item {{
            padding: 12px 16px;
            border-bottom: 1px solid rgba(0, 0, 0, 0.05);
            color: {self.theme['text_color']}; /* 明确设置文字颜色，确保与背景色对比清晰 */
            background-color: transparent;
        }}
        
        QTableWidget::item:alternate {{
            background-color: rgba(0, 0, 0, 0.02); /* 为交替行设置透明背景，确保文字清晰 */
        }}
        
        QTableWidget::item:selected {{
            color: white; /* 选中状态下的文字颜色 */
        }}
        
        QHeaderView::section {{
            background-color: rgba(0, 0, 0, 0.03);
            color: {self.theme['text_secondary']};
            padding: 12px;
            border: none;
            border-bottom: 2px solid {self.theme['border_color']};
            font-weight: 600;
        }}
        
        /* 滚动条样式 */
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
        }}
        
        QScrollBar::handle:vertical {{
            background: rgba(0, 0, 0, 0.2);
            border-radius: 4px;
        }}
        
        QScrollBar:horizontal {{
            background: transparent;
            height: 8px;
        }}
        
        QScrollBar::handle:horizontal {{
            background: rgba(0, 0, 0, 0.2);
            border-radius: 4px;
        }}
        
        /* 选项卡样式 */
        QTabWidget::pane {{
            border: 1px solid {self.theme['border_color']};
            border-radius: 16px;
            background-color: {self.theme['card_color']};
        }}
        
        QTabBar::tab {{
            background-color: transparent;
            color: {self.theme['text_color']};
            padding: 12px 24px;
            border: none;
            border-top-left-radius: 12px;
            border-top-right-radius: 12px;
            font-weight: 600;
            font-size: 14px;
        }}
        
        QTabBar::tab:selected {{
            background-color: {self.theme['card_color']};
            color: {self.theme['primary_color']};
        }}
        
        /* 复选框样式 */
        QCheckBox {{
            color: {self.theme['text_color']};
            font-weight: 500;
            font-size: 14px;
        }}
        
        QCheckBox::indicator {{
            width: 20px;
            height: 20px;
            border: 2px solid {self.theme['border_color']};
            border-radius: 6px;
            background-color: {self.theme['card_color']};
        }}
        
        QCheckBox::indicator:checked {{
            background-color: {self.theme['primary_color']};
            border-color: {self.theme['primary_color']};
        }}
        
        /* 分组框样式 */
        QGroupBox {{
            color: {self.theme['text_color']};
            border: 1px solid {self.theme['border_color']};
            border-radius: 16px;
            padding: 24px;
            font-weight: 600;
            font-size: 16px;
        }}
        
        QGroupBox::title {{
            subcontrol-origin: margin;
            subcontrol-position: top left;
            left: 20px;
            top: 12px;
            color: {self.theme['text_color']};
        }}
        """
    
    def updateMainMenuTheme(self):
        """更新主菜单的主题样式"""
        if hasattr(self, 'main_menu'):
            # 更新主菜单背景，使用主菜单专用背景色
            self.main_menu.setStyleSheet(f"background-color: {self.theme['main_menu_bg']};")
            
            # 更新背景标签
            background_label = self.main_menu.findChild(QLabel, "background_label")
            if background_label:
                background_label.setStyleSheet(f"background-color: {self.theme['main_menu_bg']};")
            
            # 更新标题颜色
            for label in self.main_menu.findChildren(QLabel):
                if label.text() == '单词默写程序':
                    label.setStyleSheet(f"color: {self.theme['main_menu_text']};")
            
            # 更新滚动区域背景
            for scroll_area in self.main_menu.findChildren(QScrollArea):
                scroll_area.setStyleSheet(f"background-color: {self.theme['scroll_area_bg']};")
    
    def updateDailyQuizTheme(self):
        """更新日常默写界面的主题样式"""
        if hasattr(self, 'daily_quiz'):
            # 更新所有子组件
            for child in self.daily_quiz.findChildren(QWidget):
                self.updateWidgetTheme(child)
    
    def updateOnlineRaceTheme(self):
        """更新联机竞速界面的主题样式"""
        if hasattr(self, 'online_race'):
            # 更新所有子组件
            for child in self.online_race.findChildren(QWidget):
                self.updateWidgetTheme(child)
    
    def updateSettingsTheme(self):
        """更新设置界面的主题样式"""
        if hasattr(self, 'settings'):
            # 更新所有子组件
            for child in self.settings.findChildren(QWidget):
                self.updateWidgetTheme(child)
    
    def updateWordPreviewTheme(self):
        """更新单词预览界面的主题样式"""
        if hasattr(self, 'word_preview'):
            # 更新所有子组件
            for child in self.word_preview.findChildren(QWidget):
                self.updateWidgetTheme(child)
    
    def updateWrongWordsTheme(self):
        """更新错题本界面的主题样式"""
        if hasattr(self, 'wrong_words_view'):
            # 更新所有子组件
            for child in self.wrong_words_view.findChildren(QWidget):
                self.updateWidgetTheme(child)
    
    def updateRangeSelectionTheme(self):
        """更新范围选择界面的主题样式，特别是智能推荐框"""
        if hasattr(self, 'range_selection'):
            # 重新生成智能推荐卡片，确保它们使用当前主题的颜色
            self.updateRangeSelectionUI()
    
    def updateWidgetTheme(self, widget):
        """更新单个组件的主题样式
        
        Args:
            widget: 要更新的组件
        """
        # 跳过堆叠窗口、动画组件和自定义按钮，避免影响其他界面和自定义样式
        if isinstance(widget, (QStackedWidget, AnimatedStackedWidget)):
            return
        
        # 对于自定义BrushButton，不重置样式表，因为它有自己的主题处理逻辑
        if hasattr(widget, 'brush_color'):  # BrushButton特有的属性
            return
        
        # 移除普通组件的本地样式表，让它们完全依赖全局样式表
        # 这样可以避免样式冲突，确保主题切换时所有组件的样式都能正确更新
        widget.setStyleSheet("")
    
    def onThemeChanged(self, index):
        """主题选择下拉框变化事件处理"""
        theme_name = self.theme_combo.itemData(index)
        if theme_name:
            self.applyTheme(theme_name)
            # 自动保存主题设置
            self.app_settings['theme'] = self.current_theme
            self.saveSettings()
            # 显示主题切换成功提示
            theme_display_name = self.theme_combo.currentText()
            QMessageBox.information(self, '主题切换成功', f'已切换至{theme_display_name}，主题设置已自动保存')
    
    def updateAllThemes(self):
        """更新所有界面的主题样式"""
        if hasattr(self, 'main_menu'):
            self.updateMainMenuTheme()
        if hasattr(self, 'daily_quiz'):
            self.updateDailyQuizTheme()
        if hasattr(self, 'online_race'):
            self.updateOnlineRaceTheme()
        if hasattr(self, 'settings'):
            self.updateSettingsTheme()
        if hasattr(self, 'word_preview'):
            self.updateWordPreviewTheme()
        if hasattr(self, 'wrong_words_view'):
            self.updateWrongWordsTheme()
    
    def updateMainMenuBackground(self, event, background_label, bg_path):
        """更新主菜单背景图片，确保在窗口大小变化时仍然填满窗口
        
        Args:
            event: 窗口大小变化事件
            background_label: 背景标签
            bg_path: 背景图片路径
        """
        from PyQt5.QtGui import QPixmap
        from PyQt5.QtCore import Qt
        import os
        
        # 更新背景标签的几何形状，确保它覆盖整个主菜单
        background_label.setGeometry(self.main_menu.rect())
        
        if os.path.exists(bg_path):
            pixmap = QPixmap(bg_path)
            # 使用主菜单的大小来缩放图片，确保图片填满整个窗口
            background_label.setPixmap(pixmap.scaled(self.main_menu.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
            # 图片存在时，确保background_label背景透明
            background_label.setStyleSheet("background-color: transparent;")
        else:
            # 没有背景图片时，确保background_label保持主题背景色
            background_color = self.theme['main_menu_bg']
            background_label.setStyleSheet(f"background-color: {background_color};")
        
        # 确保背景标签始终在底层
        background_label.lower()
        
    def createDailyQuiz(self):
        # 日常默写界面
        self.daily_quiz = QWidget()
        
        # 使用网格布局实现三栏式设计
        main_layout = QGridLayout(self.daily_quiz)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)
        
        # 创建左侧边栏 - 宽度固定，显示统计和辅助信息
        left_sidebar = QWidget()
        left_sidebar.setObjectName("sidebar")
        left_sidebar.setStyleSheet(f"QWidget#sidebar {{ background-color: {self.theme['sidebar_color']}; border-radius: 10px; padding: 20px; min-width: 200px; max-width: 250px; }}")
        left_layout = QVBoxLayout(left_sidebar)
        left_layout.setAlignment(Qt.AlignTop)
        left_layout.setSpacing(20)
        
        # 左侧边栏标题
        left_title = QLabel('📊 统计信息')
        left_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        left_title.setAlignment(Qt.AlignCenter)
        left_layout.addWidget(left_title)
        
        # 单词本选择区域
        self.wordbook_select_label = QLabel('📚 单词本选择')
        self.wordbook_select_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        self.wordbook_select_label.setAlignment(Qt.AlignCenter)
        left_layout.addWidget(self.wordbook_select_label)
        
        # 单词本下拉选择框
        self.wordbook_combo = QComboBox()
        self.wordbook_combo.setFont(QFont('Microsoft YaHei', 14))
        self.wordbook_combo.setMinimumWidth(180)
        self.wordbook_combo.currentTextChanged.connect(self.onWordbookChangedInQuiz)
        left_layout.addWidget(self.wordbook_combo)
        
        # 刷新单词本列表按钮
        self.refresh_wordbook_btn = QPushButton('🔄 刷新')
        self.refresh_wordbook_btn.setFont(QFont('Microsoft YaHei', 12))
        self.refresh_wordbook_btn.setFixedSize(80, 30)
        self.refresh_wordbook_btn.clicked.connect(self.refreshWordbookListInQuiz)
        left_layout.addWidget(self.refresh_wordbook_btn, alignment=Qt.AlignCenter)
        
        # 进度显示
        self.progress_label = QLabel('进度: 0/0')
        self.progress_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.progress_label)
        
        # 单词本完成情况
        self.wordbook_progress_label = QLabel('单词本进度: 0/0')
        self.wordbook_progress_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.wordbook_progress_label)
        
        # 剩余单词数量
        self.remaining_words_label = QLabel('剩余单词: 0')
        self.remaining_words_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.remaining_words_label)
        
        # 当前单词熟练度显示
        self.current_word_proficiency_label = QLabel('当前单词熟练度: 🔴 生疏')
        self.current_word_proficiency_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.current_word_proficiency_label)
        
        # 得分显示
        self.score_label = QLabel('得分: 0')
        self.score_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.score_label)
        
        # 计时器显示
        self.time_label = QLabel('用时: 00:00:00')
        self.time_label.setFont(QFont('Microsoft YaHei', 14))
        left_layout.addWidget(self.time_label)
        
        # 正确率显示（仅在答题后显示）
        self.accuracy_label = QLabel('正确率: 0.0%')
        self.accuracy_label.setFont(QFont('Microsoft YaHei', 14))
        self.accuracy_label.hide()
        left_layout.addWidget(self.accuracy_label)
        
        # 左侧边栏添加弹性空间
        left_layout.addStretch()
        
        # 交卷按钮放在左侧边栏底部
        self.submit_btn = QPushButton('📤 交卷')
        self.submit_btn.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        self.submit_btn.setFixedSize(160, 50)
        self.submit_btn.setObjectName("danger_btn")
        self.submit_btn.clicked.connect(self.submitQuiz)  # 提前交卷，不记录
        left_layout.addWidget(self.submit_btn, alignment=Qt.AlignCenter)
        
        # 创建右侧边栏 - 宽度固定，显示反馈和历史信息
        right_sidebar = QWidget()
        right_sidebar.setObjectName("sidebar")
        right_sidebar.setStyleSheet(f"QWidget#sidebar {{ background-color: {self.theme['sidebar_color']}; border-radius: 10px; padding: 20px; min-width: 250px; max-width: 300px; }}")
        right_layout = QVBoxLayout(right_sidebar)
        right_layout.setAlignment(Qt.AlignTop)
        right_layout.setSpacing(20)
        
        # 右侧边栏标题
        right_title = QLabel('💡 反馈信息')
        right_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        right_title.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(right_title)
        
        # 结果反馈
        self.feedback_label = QLabel('')
        self.feedback_label.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.feedback_label.setAlignment(Qt.AlignCenter)
        self.feedback_label.setWordWrap(True)
        right_layout.addWidget(self.feedback_label)
        
        # 高亮显示区域
        self.highlight_widget = QWidget()
        self.highlight_layout = QVBoxLayout()
        self.highlight_layout.setAlignment(Qt.AlignCenter)
        self.highlight_label = QLabel('')
        self.highlight_label.setFont(QFont('Microsoft YaHei', 14))
        self.highlight_label.setAlignment(Qt.AlignCenter)
        self.highlight_label.setWordWrap(True)
        self.highlight_label.setTextFormat(Qt.RichText)
        self.highlight_layout.addWidget(self.highlight_label)
        self.highlight_widget.setLayout(self.highlight_layout)
        self.highlight_widget.hide()
        right_layout.addWidget(self.highlight_widget)
        
        # 正确答案显示
        self.correct_label = QLabel('')
        self.correct_label.setFont(QFont('Microsoft YaHei', 14))
        self.correct_label.setAlignment(Qt.AlignCenter)
        self.correct_label.setWordWrap(True)
        self.correct_label.hide()
        right_layout.addWidget(self.correct_label)
        
        # 历史信息标题
        history_title = QLabel('📖 历史记录')
        history_title.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        history_title.setAlignment(Qt.AlignCenter)
        right_layout.addWidget(history_title)
        
        # 历史记录显示（简单版，显示最近5个单词）
        self.history_list = QListWidget()
        self.history_list.setMinimumHeight(180)
        self.history_list.setMaximumHeight(250)
        self.history_list.setFont(QFont('Microsoft YaHei', 12))
        # 设置行高，确保文字能完整显示
        self.history_list.setStyleSheet("QListWidget::item { height: 30px; }")
        right_layout.addWidget(self.history_list)
        
        # 右侧边栏添加弹性空间
        right_layout.addStretch()
        
        # 创建中间核心区域 - 滚动区域
        central_widget = QWidget()
        central_layout = QVBoxLayout(central_widget)
        central_layout.setContentsMargins(0, 0, 0, 0)
        central_layout.setSpacing(20)
        
        # 顶部导航栏
        top_layout = QHBoxLayout()
        top_layout.setAlignment(Qt.AlignLeft)
        
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        top_layout.addWidget(back_btn)
        
        # 标题居中
        title = QLabel('日常默写')
        title.setFont(QFont('Microsoft YaHei', 28, QFont.Bold))  # 增大标题字号
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        top_layout.addWidget(title, 1)  # 占用剩余空间，实现居中
        
        central_layout.addLayout(top_layout)
        
        # 初始化计时器
        from PyQt5.QtCore import QTimer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.updateTimer)
        self.timer.setInterval(10)  # 更新间隔改为10毫秒，提高精度
        self.start_time = None
        self.elapsed_time_ms = 0  # 使用毫秒计时
        
        # 进度条 - 占据中间核心区域的大部分宽度
        window_width = self.width()
        self.progress_bar = QProgressBar()
        # 移除最大宽度限制，让进度条占据容器的大部分宽度
        self.progress_bar.setMinimumWidth(600)  # 设置最小宽度，确保在小窗口下也有足够长度
        self.progress_bar.setMaximumWidth(int(window_width * 0.7))  # 最大宽度为窗口宽度的70%，转换为整数
        self.progress_bar.setFixedHeight(30)  # 增大高度，提升视觉占比
        self.progress_bar.setAlignment(Qt.AlignCenter)
        self.progress_bar.setTextVisible(True)
        # 增强进度条样式，提升视觉效果
        progress_bar_stylesheet = """
            QProgressBar {
                border: 2px solid %s;
                border-radius: 15px;
                background-color: %s;
                text-align: center;
                font-size: 14px;
                font-weight: bold;
                color: %s;
            }
            QProgressBar::chunk {
                background-color: %s;
                border-radius: 13px;
                width: 10px;
                margin: 1px;
            }
        """ % (self.theme['border_color'], self.theme['quiz_bg'], self.theme['primary_color'], self.theme['quiz_text'])
        self.progress_bar.setStyleSheet(progress_bar_stylesheet)
        central_layout.addWidget(self.progress_bar, alignment=Qt.AlignCenter)
        
        # 核心内容区域：单词/释义显示
        content_section = QWidget()
        content_section.setObjectName("content_section")
        content_section.setStyleSheet(f"QWidget#content_section {{ background-color: {self.theme['quiz_card']}; border: 2px solid {self.theme['border_color']}; border-radius: 15px; padding: 40px; }}")
        content_vlayout = QVBoxLayout(content_section)
        content_vlayout.setAlignment(Qt.AlignCenter)
        content_vlayout.setSpacing(30)
        
        # 单词显示区域：包含发音按钮和释义
        word_display_widget = QWidget()
        word_display_layout = QVBoxLayout(word_display_widget)
        word_display_layout.setAlignment(Qt.AlignCenter)
        word_display_layout.setSpacing(15)
        
        # 单词发音按钮
        self.pronounce_btn = QPushButton('🔊 播放发音')
        self.pronounce_btn.setFont(QFont('Microsoft YaHei', 14))
        self.pronounce_btn.setFixedSize(150, 40)
        self.pronounce_btn.clicked.connect(self.pronounceCurrentWord)
        word_display_layout.addWidget(self.pronounce_btn, alignment=Qt.AlignCenter)
        
        # 单词释义显示
        self.meaning_label = QLabel('')
        self.meaning_label.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))  # 调整字号，确保完整显示
        self.meaning_label.setAlignment(Qt.AlignCenter)
        self.meaning_label.setWordWrap(True)
        # 设置行高，确保文字能完整显示
        self.meaning_label.setStyleSheet(f"color: {self.theme['quiz_text']}; line-height: 1.5;")
        # 释义标签最小高度根据窗口高度动态调整
        min_height = max(int(window_width * 0.15), 250)  # 增加最小高度，确保文字完整显示
        self.meaning_label.setMinimumHeight(min_height)
        word_display_layout.addWidget(self.meaning_label)
        
        content_vlayout.addWidget(word_display_widget)
        
        # 用户输入框 - 完全禁用输入法，只接受纯键盘输入
        self.answer_input = QLineEdit()
        self.answer_input.setFont(QFont('Microsoft YaHei', 20))  # 增大输入框字号
        self.answer_input.setPlaceholderText('请输入单词...')
        self.answer_input.setMaximumWidth(600)  # 最大宽度限制
        self.answer_input.setMinimumWidth(400)  # 最小宽度限制
        self.answer_input.setFixedHeight(60)  # 固定高度，提升点击区域
        
        # 完全禁用输入法相关功能 - 只接受纯键盘输入
        # 1. 禁止上下文菜单
        self.answer_input.setContextMenuPolicy(Qt.NoContextMenu)
        # 2. 禁止自动补全
        self.answer_input.setCompleter(None)
        # 3. 禁止拖放
        self.answer_input.setAcceptDrops(False)
        # 4. 只允许拉丁字母输入，完全禁用输入法相关功能
        self.answer_input.setInputMethodHints(
            Qt.ImhNoPredictiveText | 
            Qt.ImhPreferLowercase | 
            Qt.ImhNoAutoUppercase | 
            Qt.ImhNoEditMenu |
            Qt.ImhLatinOnly
        )
        
        # 用户输入框样式
        input_stylesheet = """
            QLineEdit {
                border: 2px solid %s;
                border-radius: 5px;
                padding: 0 20px;
                background-color: %s;
                color: %s;
            }
            QLineEdit:focus {
                border-color: %s;
                outline: none;
            }
        """ % (self.theme['border_color'], self.theme['quiz_input_bg'], self.theme['quiz_input_text'], self.theme['primary_color'])
        self.answer_input.setStyleSheet(input_stylesheet)
        self.answer_input.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)  # 响应式宽度
        self.answer_input.returnPressed.connect(self.checkAnswer)
        
        # 添加事件过滤器，只允许英文字母和退格键输入，采用模拟点击方式逐个字母输入
        self.answer_input.installEventFilter(self)
        
        content_vlayout.addWidget(self.answer_input, alignment=Qt.AlignCenter)
        
        # 按钮布局 - 检查答案和下一题按钮
        btn_layout = QHBoxLayout()
        btn_layout.setAlignment(Qt.AlignCenter)
        btn_layout.setSpacing(30)
        
        # 检查答案按钮
        self.check_btn = QPushButton('✅ 检查答案')
        self.check_btn.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.check_btn.setFixedSize(160, 55)  # 增大尺寸，提升点击区域
        self.check_btn.clicked.connect(self.checkAnswer)
        btn_layout.addWidget(self.check_btn)
        
        # 下一题按钮
        self.next_btn = QPushButton('➡️ 下一题')
        self.next_btn.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))  # 增大字号，更醒目
        self.next_btn.setFixedSize(160, 55)  # 增大尺寸，提升点击区域
        self.next_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #0b7dda;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #666666;
            }
        """)
        self.next_btn.clicked.connect(self.nextWord)
        self.next_btn.setEnabled(False)
        btn_layout.addWidget(self.next_btn)
        
        content_vlayout.addLayout(btn_layout)
        
        # 结果反馈标签（显示"正确"或"错误"）
        self.content_feedback_label = QLabel('')
        self.content_feedback_label.setFont(QFont('Microsoft YaHei', 18, QFont.Bold))
        self.content_feedback_label.setAlignment(Qt.AlignCenter)
        self.content_feedback_label.setWordWrap(True)
        content_vlayout.addWidget(self.content_feedback_label)
        
        central_layout.addWidget(content_section, alignment=Qt.AlignCenter)
        
        # 布局三栏式结构：左侧边栏、中间核心区域、右侧边栏
        main_layout.addWidget(left_sidebar, 0, 0, 1, 1)
        main_layout.addWidget(central_widget, 0, 1, 1, 1)
        main_layout.addWidget(right_sidebar, 0, 2, 1, 1)
        
        # 中间核心区域占主要空间
        main_layout.setColumnStretch(1, 3)
        
        self.stacked_widget.addWidget(self.daily_quiz)
        
    def startQuiz(self):
        # 检查是否有正在进行的默写
        if self.is_quiz_running:
            reply = QMessageBox.question(self, '确认', '当前有未完成的默写，开始新默写将结束上一次默写，是否继续？',
                                         QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            
            if reply == QMessageBox.No:
                return
            
            # 结束上一次默写
            self.timer.stop()
            
        # 加载单词本列表
        self.refreshWordbookListInQuiz()
        
        # 开始新默写，初始化变量
        self.current_word_index = 0
        self.score = 0
        self.answered_count = 0
        self.word_used_pronunciation = {}  # 记录每个单词是否使用了发音功能
        
        # 锁定单词本选择，禁用下拉框和刷新按钮
        self.wordbook_combo.setEnabled(False)
        self.refresh_wordbook_btn.setEnabled(False)
        
        # 更新单词本进度信息
        self.updateWordbookProgress()
        
        # 根据选择的范围和难度筛选单词
        filtered_words = self.filterWordsByRangeAndDifficulty()
        
        # 基于熟练度进行概率过滤，熟练度高的单词被选中概率低
        import random
        
        # 计算每个单词的权重，熟练度0权重36，熟练度5权重1
        weighted_words = []
        for word in filtered_words:
            proficiency = word.get('proficiency', 0)
            # 权重计算公式：(6 - proficiency)^2，确保熟练度5的单词权重为1
            weight = (6 - proficiency) ** 2
            # 添加到加权列表，权重越高，出现次数越多
            weighted_words.extend([word] * weight)
        
        # 加载设置的默写数量
        quiz_count = getattr(self, 'quiz_count', 20)  # 默认20个
        
        # 如果加权后的单词数量不足，使用所有原始筛选单词
        if len(weighted_words) < quiz_count:
            self.quiz_words = filtered_words.copy()
        else:
            # 从加权列表中随机选择，确保不重复
            selected_words = []
            selected_word_set = set()
            
            # 打乱加权列表
            random.shuffle(weighted_words)
            
            # 选择不重复的单词
            for word in weighted_words:
                if word['word'] not in selected_word_set:
                    selected_words.append(word)
                    selected_word_set.add(word['word'])
                    if len(selected_words) >= quiz_count:
                        break
            
            # 如果选择的单词数量不足，补充一些熟练度低的单词
            if len(selected_words) < quiz_count:
                # 按熟练度排序，优先选择熟练度低的单词
                sorted_words = sorted(filtered_words, key=lambda x: x.get('proficiency', 0))
                for word in sorted_words:
                    if word['word'] not in selected_word_set:
                        selected_words.append(word)
                        selected_word_set.add(word['word'])
                        if len(selected_words) >= quiz_count:
                            break
            
            self.quiz_words = selected_words
        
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
        
    def refreshWordbookListInQuiz(self):
        """在默写界面刷新单词本列表"""
        # 断开信号连接，避免设置当前文本时触发切换单词本的信号
        self.wordbook_combo.currentTextChanged.disconnect()
        
        self.wordbook_combo.clear()
        try:
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            available_wordbooks = []
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    available_wordbooks.append(filename)
            
            # 添加到下拉框
            for wordbook in available_wordbooks:
                self.wordbook_combo.addItem(wordbook)
            
            # 设置当前选中的单词本
            if hasattr(self, 'selected_wordbook') and self.selected_wordbook in available_wordbooks:
                self.wordbook_combo.setCurrentText(self.selected_wordbook)
            elif available_wordbooks:
                self.selected_wordbook = available_wordbooks[0]
                self.wordbook_combo.setCurrentText(self.selected_wordbook)
        except Exception as e:
            print(f'刷新单词本列表失败: {str(e)}')
        finally:
            # 重新连接信号
            self.wordbook_combo.currentTextChanged.connect(self.onWordbookChangedInQuiz)
    
    def onWordbookChangedInQuiz(self, wordbook_name):
        """在默写界面切换单词本时的处理"""
        if wordbook_name != self.selected_wordbook:
            reply = QMessageBox.question(self, '确认', f'切换到单词本 {wordbook_name} 将结束当前默写并开始新默写，是否继续？',
                                        QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            
            if reply == QMessageBox.Yes:
                try:
                    self.selected_wordbook = wordbook_name
                    # 重新加载单词
                    self.loadWords(wordbook_name)
                    
                    # 检查是否成功加载单词
                    if not self.words:
                        QMessageBox.warning(self, '警告', f'单词本 {wordbook_name} 中没有可用单词，请检查单词本格式')
                        return
                    
                    # 重新开始默写
                    self.startQuiz()
                except Exception as e:
                    QMessageBox.critical(self, '错误', f'切换单词本失败: {str(e)}')
                    # 恢复之前的单词本选择
                    self.loadWords(self.selected_wordbook)
                    # 刷新单词本下拉框选择
                    self.wordbook_combo.setCurrentText(self.selected_wordbook)
    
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
            self.content_feedback_label.setText('')
            self.content_feedback_label.setText('')
            
            # 更新进度
            current = self.current_word_index + 1
            total = len(self.quiz_words)
            self.progress_label.setText(f"进度: {current}/{total}")
            
            # 更新单词本进度信息
            self.updateWordbookProgress()
            
            # 剩余单词数量
            remaining = total - current
            self.remaining_words_label.setText(f"剩余单词: {remaining}")
            
            # 更新当前单词熟练度
            proficiency = current_word.get('proficiency', 0)
            proficiency_names = ['🔴 生疏', '🟠 初学', '🟡 熟悉', '🟢 熟练', '🔵 精通', '🟣 大师']
            self.current_word_proficiency_label.setText(f"当前单词熟练度: {proficiency_names[proficiency]}")
            
            # 更新得分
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
    
    def updateWordbookProgress(self):
        """更新单词本的整体进度信息"""
        # 计算单词本中所有单词的数量
        total_words_in_book = len(self.words)
        if total_words_in_book == 0:
            self.wordbook_progress_label.setText('单词本进度: 0/0')
            return
        
        # 计算已掌握单词数量（熟练度>=3）
        mastered_words = sum(1 for word in self.words if word.get('proficiency', 0) >= 3)
        
        # 计算完成率
        self.wordbook_progress_label.setText(f'单词本进度: {mastered_words}/{total_words_in_book}')
    
    def filterWordsByRangeAndDifficulty(self):
        """根据选择的范围和难度筛选单词"""
        filtered_words = []
        
        # 1. 根据范围筛选
        if self.selected_range == 'wrong_words':
            # 使用错题本中的单词
            wrong_words_set = set(wrong['word'] for wrong in self.all_wrong_words)
            filtered_words = [word for word in self.words if word['word'] in wrong_words_set]
        else:
            # 其他范围筛选
            total_words = len(self.words)
            
            # 更新自定义范围的最大最小值
            self.custom_start_spin.setMaximum(total_words)
            self.custom_end_spin.setMaximum(total_words)
            if self.custom_end_spin.value() > total_words:
                self.custom_end_spin.setValue(total_words)
            
            if self.selected_range == 'first_half':
                # 前半部分
                filtered_words = self.words[:total_words // 2]
            elif self.selected_range == 'second_half':
                # 后半部分
                filtered_words = self.words[total_words // 2:]
            elif self.selected_range == 'custom':
                # 自定义范围
                start_index = self.custom_start_spin.value() - 1  # 转换为0基索引
                end_index = self.custom_end_spin.value()  # 结束位置是开区间
                
                # 确保索引在有效范围内
                start_index = max(0, min(start_index, total_words))
                end_index = max(0, min(end_index, total_words))
                
                # 截取指定范围的单词
                filtered_words = self.words[start_index:end_index]
            else:
                # 全部单词
                filtered_words = self.words.copy()
        
        # 2. 根据难度筛选
        if self.selected_difficulty == 'easy':
            # 简单：1-2个字母
            filtered_words = [word for word in filtered_words if len(word['word']) <= 2]
        elif self.selected_difficulty == 'medium':
            # 中等：3-5个字母
            filtered_words = [word for word in filtered_words if 3 <= len(word['word']) <= 5]
        elif self.selected_difficulty == 'hard':
            # 困难：6个字母以上
            filtered_words = [word for word in filtered_words if len(word['word']) >= 6]
        # 否则保留所有难度
        
        return filtered_words
    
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
            
            # 记录当前单词的开始时间（毫秒）
            from PyQt5.QtCore import QDateTime
            self.current_word_start_time = QDateTime.currentDateTime().toMSecsSinceEpoch()
            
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
    
    def hideAnalysisResults(self):
        """隐藏所有分析结果相关的控件"""
        self.accuracy_label.hide()
        self.highlight_widget.hide()
        self.correct_label.hide()
            
    def checkAnswer(self):
        # 检查用户答案
        if self.current_word_index >= len(self.quiz_words):
            return
        
        # 计算拼写时间（毫秒）
        from PyQt5.QtCore import QDateTime
        current_time = QDateTime.currentDateTime().toMSecsSinceEpoch()
        spell_time_ms = current_time - getattr(self, 'current_word_start_time', current_time)
        spell_time_sec = spell_time_ms / 1000  # 转换为秒
        
        user_answer = self.answer_input.text().strip().lower()
        current_word = self.quiz_words[self.current_word_index]
        correct_word = current_word['word'].lower()
        
        if user_answer == correct_word:
            # 更新右侧边栏反馈
            self.feedback_label.setText('🎉 回答正确！')
            self.feedback_label.setStyleSheet(f'color: {self.theme["success_color"]};')
            # 更新内容区域反馈
            self.content_feedback_label.setText('🎉 回答正确！')
            self.content_feedback_label.setStyleSheet(f'color: {self.theme["success_color"]};')
            self.score += 1
            self.correct_label.setText(f"✅ 正确答案: {current_word['word']}")
            
            # 计算正确率
            accuracy = 100.0
            self.displayAccuracy(accuracy, user_answer, correct_word)
            
            # 更新单词熟练度：正确，考虑拼写时间
            self.update_word_proficiency(current_word['word'], True, spell_time_sec)
        else:
            # 更新右侧边栏反馈
            self.feedback_label.setText('❌ 回答错误！')
            self.feedback_label.setStyleSheet(f'color: {self.theme["error_color"]};')
            # 更新内容区域反馈
            self.content_feedback_label.setText('❌ 回答错误！')
            self.content_feedback_label.setStyleSheet(f'color: {self.theme["error_color"]};')
            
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
            
            # 更新单词熟练度：错误，考虑拼写时间
            self.update_word_proficiency(current_word['word'], False, spell_time_sec)
        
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
    
    def loadWordProficiency(self):
        """从文件加载单词熟练度数据"""
        # 使用与程序同级的data目录
        proficiency_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'word_proficiency.json')
        self.word_proficiency = {}  # 初始化熟练度字典，格式：{word: proficiency}
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(proficiency_file), exist_ok=True)
            
            if os.path.exists(proficiency_file):
                # 检查文件大小，避免读取过大文件
                if os.path.getsize(proficiency_file) > 1024 * 1024:  # 限制为1MB
                    print('熟练度文件过大，将清空')
                    self.word_proficiency = {}
                    return
                
                import json
                with open(proficiency_file, 'r', encoding='utf-8') as f:
                    data = f.read()
                    if data.strip():
                        self.word_proficiency = json.loads(data)
                    else:
                        self.word_proficiency = {}
                
                # 确保是字典类型
                if not isinstance(self.word_proficiency, dict):
                    self.word_proficiency = {}
                    print('熟练度数据格式错误，将清空')
                else:
                    print(f'成功加载 {len(self.word_proficiency)} 个单词熟练度数据')
            else:
                print('熟练度文件不存在，将创建新文件')
        except json.JSONDecodeError as e:
            print(f'JSON解析错误: {str(e)}')
            self.word_proficiency = {}
        except Exception as e:
            print(f'加载熟练度数据失败: {str(e)}')
            self.word_proficiency = {}
    
    def loadSettings(self):
        """加载应用设置"""
        settings_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'settings.json')
        self.app_settings = {
            'onboarding_completed': False,
            'quiz_count': 20,
            'theme': 'modern_light'
        }
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(settings_file), exist_ok=True)
            
            if os.path.exists(settings_file):
                # 检查文件大小
                if os.path.getsize(settings_file) > 1024 * 1024:  # 限制为1MB
                    print('设置文件过大，使用默认设置')
                    return
                
                import json
                with open(settings_file, 'r', encoding='utf-8') as f:
                    data = f.read()
                    if data.strip():
                        loaded_settings = json.loads(data)
                        # 合并加载的设置到默认设置
                        self.app_settings.update(loaded_settings)
                
                print(f'成功加载设置: {self.app_settings}')
            else:
                print('设置文件不存在，将创建新文件')
                self.saveSettings()
        except json.JSONDecodeError as e:
            print(f'JSON解析错误: {str(e)}')
        except Exception as e:
            print(f'加载设置失败: {str(e)}')
    
    def saveSettings(self):
        """保存应用设置"""
        settings_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'settings.json')
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(settings_file), exist_ok=True)
            
            import json
            with open(settings_file, 'w', encoding='utf-8') as f:
                json.dump(self.app_settings, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f'保存设置失败: {str(e)}')
    
    def loadWrongWords(self):
        """从文件加载错题"""
        # 使用与程序同级的data目录
        wrong_words_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'wrong_words.json')
        self.all_wrong_words = []
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(wrong_words_file), exist_ok=True)
            
            if os.path.exists(wrong_words_file):
                # 检查文件大小，避免读取过大文件
                if os.path.getsize(wrong_words_file) > 1024 * 1024:  # 限制为1MB
                    print('错题文件过大，将清空')
                    self.all_wrong_words = []
                    return
                
                import json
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
        # 使用与程序同级的data目录
        wrong_words_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'wrong_words.json')
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(wrong_words_file), exist_ok=True)
            
            import json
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
    
    def saveWordProficiency(self):
        """保存单词熟练度数据到文件"""
        # 使用与程序同级的data目录
        proficiency_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'word_proficiency.json')
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(proficiency_file), exist_ok=True)
            
            import json
            # 保存到文件
            with open(proficiency_file, 'w', encoding='utf-8') as f:
                json.dump(self.word_proficiency, f, ensure_ascii=False, indent=2)
            print(f'成功保存 {len(self.word_proficiency)} 个单词熟练度数据')
        except Exception as e:
            print(f'保存熟练度数据失败: {str(e)}')
    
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
        # 更新正确率标签（左侧边栏）
        self.accuracy_label.setText(f"正确率: {accuracy:.1f}%")
        self.accuracy_label.show()
        
        # 更新高亮显示（右侧边栏）
        highlighted_html = self.generateHighlightedText(user_word, correct_word)
        self.highlight_label.setText(highlighted_html)
        self.highlight_widget.show()
        
        # 更新正确答案标签（右侧边栏）
        self.correct_label.setText(f"✅ 正确答案: {correct_word}")
        self.correct_label.show()
        
        # 添加到历史记录
        self.addToHistory(user_word, correct_word, accuracy)
    
    def addToHistory(self, user_word, correct_word, accuracy):
        """将当前单词添加到历史记录"""
        # 显示格式：用户输入 → 正确答案 (正确率)
        history_item = f"{user_word} → {correct_word} ({accuracy:.1f}%)"
        
        # 添加到列表顶部
        self.history_list.insertItem(0, history_item)
        
        # 只保留最近10条记录
        if self.history_list.count() > 10:
            self.history_list.takeItem(self.history_list.count() - 1)
    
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
        
        # 解锁单词本选择，启用下拉框和刷新按钮
        self.wordbook_combo.setEnabled(True)
        self.refresh_wordbook_btn.setEnabled(True)
        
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
            
            # 保存记录
            self.saveRecord(total_words, self.score, total_time)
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
        
    def resizeEvent(self, event):
        """窗口大小改变事件，保持16:9比例"""
        # 获取当前窗口大小
        current_width = event.size().width()
        current_height = event.size().height()
        
        # 计算基于当前宽度的理想高度（16:9）
        ideal_height = int(current_width * 9 / 16)
        
        # 如果当前高度与理想高度差异超过5像素，则调整高度
        if abs(current_height - ideal_height) > 5:
            # 禁用事件处理，避免递归调用
            self.resize(current_width, ideal_height)
            return
        
        # 调用父类的resizeEvent
        super().resizeEvent(event)
    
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
                task_type = task.get("type")
                
                if task_type == "log":
                    self.add_race_log(task["message"])
                elif task_type == "update_nodes":
                    self.online_nodes = task["nodes"]
                    self.update_node_list()
                elif task_type == "start_race":
                    # 竞赛开始消息，处理单词本选择和进入默写界面
                    wordbook_name = task.get("wordbook", self.selected_wordbook)
                    word_count = task.get("word_count", 20)
                    
                    # 加载指定单词本
                    self.loadWords(wordbook_name)
                    
                    # 设置竞赛单词数量
                    self.quiz_count = word_count
                    
                    # 启动竞赛
                    self.startQuiz()
                    
                    # 切换到默写界面
                    self.stacked_widget.setCurrentWidget(self.daily_quiz)
                    
                    # 更新状态
                    self.is_race_running = True
                    self.add_race_log(f"🏁 竞赛开始！使用单词本: {wordbook_name}，共 {word_count} 个单词")
        except queue.Empty:
            pass
    
    def createOnlineRace(self):
        # 联机竞速界面
        self.online_race = QWidget()
        layout = QVBoxLayout()
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(20)
        
        # 返回主菜单按钮
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.setFont(QFont('Microsoft YaHei', 14))
        back_btn.setFixedHeight(40)
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        # 标题
        title = QLabel('🏁 联机竞速')
        title.setFont(QFont('Microsoft YaHei', 28, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setStyleSheet(f"color: {self.theme['text_color']};")
        layout.addWidget(title)
        
        # 主要布局：左侧节点列表，右侧竞速区域 - 采用比例布局，符合16:9
        main_layout = QHBoxLayout()
        main_layout.setSpacing(20)
        layout.addLayout(main_layout)
        
        # 左侧：节点列表和日志 - 占比1/3
        left_widget = QWidget()
        left_layout = QVBoxLayout()
        left_widget.setLayout(left_layout)
        left_widget.setMinimumWidth(350)  # 增加最小宽度，确保控件能完整显示
        main_layout.addWidget(left_widget, 1)  # 占1份
        
        # 节点列表区域
        node_section = QWidget()
        # 使用字符串格式化而不是f-string，避免CSS大括号冲突
        node_stylesheet = """
            QWidget {
                background-color: %s;
                border-radius: 12px;
                padding: 20px;
                border: 1px solid %s;
            }
        """ % (self.theme['card_color'], self.theme['border_color'])
        node_section.setStyleSheet(node_stylesheet)
        node_layout = QVBoxLayout()
        node_section.setLayout(node_layout)
        
        node_title = QLabel('🌐 在线节点')
        node_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        node_title.setStyleSheet("color: #333;")
        node_layout.addWidget(node_title)
        
        self.node_list = QListWidget()
        self.node_list.itemClicked.connect(self.on_node_click)
        self.node_list.setStyleSheet("""
            QListWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                background-color: #fafafa;
                min-height: 200px;
            }
            QListWidget::item {
                padding: 12px 16px;
                border-radius: 6px;
                margin-bottom: 8px;
                background-color: white;
                border: 1px solid #f0f0f0;
                font-size: 14px;
            }
            QListWidget::item:hover {
                background-color: #f5f5f5;
            }
            QListWidget::item:selected {
                background-color: #e3f2fd;
                border-color: #2196F3;
            }
        """)
        node_layout.addWidget(self.node_list)
        
        self.connect_btn = QPushButton('🔌 连接到节点')
        self.connect_btn.setFont(QFont('Microsoft YaHei', 14))
        self.connect_btn.setFixedHeight(40)
        self.connect_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
            }
        """)
        self.connect_btn.clicked.connect(self.connect_to_node)
        node_layout.addWidget(self.connect_btn)
        
        left_layout.addWidget(node_section)
        
        # 日志区域
        log_section = QWidget()
        log_section.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        log_layout = QVBoxLayout()
        log_section.setLayout(log_layout)
        
        log_title = QLabel('📋 系统日志')
        log_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        log_title.setStyleSheet("color: #333;")
        log_layout.addWidget(log_title)
        
        self.race_log = QTextEdit()
        self.race_log.setReadOnly(True)
        self.race_log.setStyleSheet("""
            QTextEdit {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                background-color: #fafafa;
                min-height: 200px;
                font-family: 'Consolas', 'Courier New', monospace;
                font-size: 13px;
            }
        """)
        log_layout.addWidget(self.race_log)
        
        left_layout.addWidget(log_section)
        
        # 右侧：竞速房间 - 占比2/3，符合16:9宽屏设计
        right_widget = QWidget()
        right_layout = QVBoxLayout()
        right_widget.setLayout(right_layout)
        main_layout.addWidget(right_widget, 2)  # 占2份
        
        # 房间信息和用户列表
        room_section = QWidget()
        room_section.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        room_layout = QVBoxLayout()
        room_section.setLayout(room_layout)
        
        room_title = QLabel('🏠 竞速房间')
        room_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        room_title.setStyleSheet("color: #333;")
        room_layout.addWidget(room_title)
        
        # 房间用户列表
        self.room_users = QListWidget()
        self.room_users.setStyleSheet("""
            QListWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                background-color: #fafafa;
                min-height: 100px;
            }
            QListWidget::item {
                padding: 12px 16px;
                border-radius: 6px;
                margin-bottom: 8px;
                background-color: white;
                border: 1px solid #f0f0f0;
                font-size: 14px;
            }
        """)
        room_layout.addWidget(self.room_users)
        
        right_layout.addWidget(room_section)
        
        # 单词本选择区域
        wordbook_section = QWidget()
        wordbook_section.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        wordbook_layout = QVBoxLayout()
        wordbook_section.setLayout(wordbook_layout)
        
        wordbook_title = QLabel('📚 选择单词本')
        wordbook_title.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        wordbook_title.setStyleSheet("color: #333;")
        wordbook_layout.addWidget(wordbook_title)
        
        # 单词本列表
        self.wordbook_list = QListWidget()
        self.wordbook_list.setStyleSheet("""
            QListWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                background-color: #fafafa;
                min-height: 150px;
            }
            QListWidget::item {
                padding: 12px 16px;
                border-radius: 6px;
                margin-bottom: 8px;
                background-color: white;
                border: 1px solid #f0f0f0;
                font-size: 14px;
            }
            QListWidget::item:hover {
                background-color: #f5f5f5;
            }
            QListWidget::item:selected {
                background-color: #e3f2fd;
                border-color: #2196F3;
            }
        """)
        # 添加单词本列表点击事件
        self.wordbook_list.itemClicked.connect(self.on_wordbook_item_clicked)
        wordbook_layout.addWidget(self.wordbook_list)
        
        # 添加词典选择功能
        dictionary_layout = QHBoxLayout()
        dictionary_label = QLabel('📖 选择词典:')
        dictionary_label.setFont(QFont('Microsoft YaHei', 14))
        self.dictionary_combo = QComboBox()
        self.dictionary_combo.setFont(QFont('Microsoft YaHei', 14))
        # 词典选择功能尚未实现，暂时注释掉
        # self.loadAvailableDictionaries()
        dictionary_layout.addWidget(dictionary_label)
        dictionary_layout.addWidget(self.dictionary_combo)
        wordbook_layout.addLayout(dictionary_layout)
        
        # 单词本操作按钮
        wordbook_buttons = QHBoxLayout()
        wordbook_buttons.setSpacing(15)
        
        # 优化按钮样式，确保文字能完整显示
        self.select_wordbook_btn = QPushButton('✅ 选择单词本')
        self.select_wordbook_btn.setFont(QFont('Microsoft YaHei', 12))  # 减小字体，确保文字能完整显示
        self.select_wordbook_btn.setFixedHeight(45)  # 增加高度，提升点击区域
        self.select_wordbook_btn.setMinimumWidth(140)  # 调整宽度，确保文字能完整显示
        self.select_wordbook_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 0 10px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
            }
        """)
        self.select_wordbook_btn.clicked.connect(self.select_wordbook)
        wordbook_buttons.addWidget(self.select_wordbook_btn)
        
        self.refresh_wordbook_btn = QPushButton('🔄 刷新')
        self.refresh_wordbook_btn.setFont(QFont('Microsoft YaHei', 12))  # 减小字体，确保文字能完整显示
        self.refresh_wordbook_btn.setFixedHeight(45)  # 增加高度，提升点击区域
        self.refresh_wordbook_btn.setMinimumWidth(90)  # 调整宽度，确保文字能完整显示
        self.refresh_wordbook_btn.setStyleSheet("""
            QPushButton {
                background-color: #2196F3;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 0 10px;
            }
            QPushButton:hover {
                background-color: #1976D2;
            }
        """)
        self.refresh_wordbook_btn.clicked.connect(self.refresh_wordbook_list)
        wordbook_buttons.addWidget(self.refresh_wordbook_btn)
        
        # 移除弹性空间，让按钮紧凑排列
        # wordbook_buttons.addStretch()
        
        wordbook_layout.addLayout(wordbook_buttons)
        
        right_layout.addWidget(wordbook_section)
        
        # 竞速控制区域
        control_section = QWidget()
        control_section.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 20px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        control_layout = QVBoxLayout()
        control_section.setLayout(control_layout)
        
        # 控制按钮
        control_buttons = QHBoxLayout()
        control_buttons.setSpacing(15)
        
        self.start_race_btn = QPushButton('🏁 开始竞速')
        self.start_race_btn.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.start_race_btn.setFixedHeight(50)
        self.start_race_btn.setMinimumWidth(150)
        self.start_race_btn.setStyleSheet("""
            QPushButton {
                background-color: #FF9800;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 0 20px;
            }
            QPushButton:hover {
                background-color: #F57C00;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
            }
        """)
        self.start_race_btn.clicked.connect(self.start_race)
        control_buttons.addWidget(self.start_race_btn)
        
        self.leave_room_btn = QPushButton('🚪 离开房间')
        self.leave_room_btn.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.leave_room_btn.setFixedHeight(50)
        self.leave_room_btn.setMinimumWidth(150)
        self.leave_room_btn.setStyleSheet("""
            QPushButton {
                background-color: #F44336;
                color: white;
                border: none;
                border-radius: 8px;
                padding: 0 20px;
            }
            QPushButton:hover {
                background-color: #D32F2F;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
            }
        """)
        self.leave_room_btn.clicked.connect(self.leave_room)
        control_buttons.addWidget(self.leave_room_btn)
        
        control_layout.addLayout(control_buttons)
        
        # 竞速状态和进度
        status_layout = QVBoxLayout()
        status_layout.setSpacing(10)
        
        self.race_status = QLabel('🎯 当前状态: 等待中')
        self.race_status.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.race_status.setAlignment(Qt.AlignCenter)
        self.race_status.setStyleSheet("color: #666;")
        status_layout.addWidget(self.race_status)
        
        self.race_progress = QProgressBar()
        self.race_progress.setStyleSheet("""
            QProgressBar {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background-color: #fafafa;
                height: 20px;
                text-align: center;
                font-size: 14px;
                font-weight: bold;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 6px;
            }
        """)
        self.race_progress.setAlignment(Qt.AlignCenter)
        status_layout.addWidget(self.race_progress)
        
        control_layout.addLayout(status_layout)
        
        right_layout.addWidget(control_section)
        
        # 初始化状态
        self.selected_node = None
        self.selected_wordbook = None  # 选中的单词本
        self.is_connected = False
        self.add_race_log('P2P系统已启动，正在搜索节点...')
        
        # 初始化单词本列表
        self.refresh_wordbook_list()
        
        self.online_race.setLayout(layout)
        self.stacked_widget.addWidget(self.online_race)
    
    def add_race_log(self, message):
        """添加竞速日志"""
        timestamp = time.strftime('%H:%M:%S')
        self.race_log.append(f"[{timestamp}] {message}")
        self.race_log.verticalScrollBar().setValue(self.race_log.verticalScrollBar().maximum())
    
    def update_node_list(self):
        """更新节点列表"""
        self.node_list.clear()
        for node in self.online_nodes:
            item = QListWidgetItem(f"{node['name']} ({node['ip']}:{node['port']})")
            item.setData(Qt.UserRole, node)
            self.node_list.addItem(item)
        self.add_race_log(f"更新节点列表: {len(self.online_nodes)} 个节点在线")
    
    def on_node_click(self, item):
        """节点点击事件"""
        self.selected_node = item.data(Qt.UserRole)
        self.add_race_log(f"选中节点: {self.selected_node['name']}")
    
    def connect_to_node(self):
        """连接到选中的节点"""
        if not self.selected_node:
            QMessageBox.warning(self, '警告', '请先选择一个在线节点')
            return
        
        try:
            # 发送连接请求
            message = {
                "type": "join_room",
                "user": {
                    "name": p2p_race.NODE_NAME,
                    "ip": p2p_race.LOCAL_IP,
                    "port": p2p_race.RACE_SERVER_PORT
                }
            }
            
            success = p2p_race.send_race_message(
                self.selected_node['ip'],
                self.selected_node['port'],
                message
            )
            
            if success:
                self.is_connected = True
                self.add_race_log(f"已连接到房间: {self.selected_node['name']}")
                self.race_room_users.append({
                    "name": p2p_race.NODE_NAME,
                    "ip": p2p_race.LOCAL_IP
                })
                self.update_room_users()
            else:
                self.add_race_log(f"连接失败: {self.selected_node['name']}")
        except Exception as e:
            self.add_race_log(f"连接错误: {str(e)}")
    
    def update_room_users(self):
        """更新房间用户列表"""
        self.room_users.clear()
        for user in self.race_room_users:
            item = QListWidgetItem(f"{user['name']} ({user['ip']})")
            self.room_users.addItem(item)
    
    def refresh_wordbook_list(self):
        """刷新可用单词本列表"""
        self.wordbook_list.clear()
        
        try:
            # 获取data/world目录下的所有txt文件
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            available_wordbooks = []
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    available_wordbooks.append(filename)
            
            # 添加到列表
            for wordbook in available_wordbooks:
                item = QListWidgetItem(wordbook)
                self.wordbook_list.addItem(item)
            
            self.add_race_log(f"📚 刷新单词本列表成功，共 {len(available_wordbooks)} 个可用单词本")
        except Exception as e:
            self.add_race_log(f"❌ 刷新单词本列表失败: {str(e)}")
    
    def on_wordbook_item_clicked(self, item):
        """单词本列表点击事件处理"""
        self.selected_wordbook = item.text()
        self.add_race_log(f"📚 已选择单词本: {self.selected_wordbook}")
        # 更新选择按钮样式
        self.select_wordbook_btn.setStyleSheet("""            QPushButton {
                background-color: #45a049;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 0 15px;
            }
            QPushButton:hover {
                background-color: #4CAF50;
            }
            QPushButton:disabled {
                background-color: #bdbdbd;
            }
        """)
    
    def select_wordbook(self):
        """选择单词本"""
        selected_items = self.wordbook_list.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, '警告', '请先选择一个单词本')
            return
        
        # 获取选中的单词本
        self.selected_wordbook = selected_items[0].text()
        self.add_race_log(f"✅ 已选择单词本: {self.selected_wordbook}")
        
        # 更新按钮状态
        self.start_race_btn.setEnabled(True)
    
    def start_race(self):
        """开始竞速"""
        if not self.is_connected:
            QMessageBox.warning(self, '警告', '请先连接到节点')
            return
        
        if self.is_race_running:
            QMessageBox.warning(self, '警告', '竞速已在进行中')
            return
        
        # 检查是否选择了单词本
        if not self.selected_wordbook:
            QMessageBox.warning(self, '警告', '请先选择一个单词本')
            return
        
        try:
            # 竞赛流程：使用用户选择的单词本开始竞赛
            selected_wordbook = self.selected_wordbook
            
            self.add_race_log(f"📚 确认使用单词本: {selected_wordbook}")
            
            # 发送开始竞速请求，包含选定的单词本
            message = {
                "type": "start_race",
                "wordbook": selected_wordbook,
                "word_count": getattr(self, 'quiz_count', 20),
                "timestamp": time.time()
            }
            
            success = p2p_race.send_race_message(
                self.selected_node['ip'],
                self.selected_node['port'],
                message
            )
            
            if success:
                self.is_race_running = True
                self.race_status.setText('当前状态: 竞速进行中')
                self.race_progress.setValue(0)
                self.add_race_log(f'🏁 竞速已开始！使用单词本: {selected_wordbook}')
                
                # 本地也开始竞赛
                self.loadWords(selected_wordbook)
                self.quiz_count = getattr(self, 'quiz_count', 20)
                self.startQuiz()
                self.stacked_widget.setCurrentWidget(self.daily_quiz)
            else:
                self.add_race_log('开始竞速失败')
        except Exception as e:
            self.add_race_log(f"竞速错误: {str(e)}")
    
    def leave_room(self):
        """离开房间"""
        if not self.is_connected:
            QMessageBox.warning(self, '警告', '你还没有连接到房间')
            return
        
        try:
            # 发送离开房间请求
            message = {
                "type": "leave_room",
                "user": {
                    "name": p2p_race.NODE_NAME,
                    "ip": p2p_race.LOCAL_IP
                }
            }
            
            p2p_race.send_race_message(
                self.selected_node['ip'],
                self.selected_node['port'],
                message
            )
            
            self.is_connected = False
            self.is_race_running = False
            self.race_room_users = []
            self.selected_node = None
            self.room_users.clear()
            self.race_status.setText('当前状态: 等待中')
            self.race_progress.setValue(0)
            self.add_race_log('已离开房间')
        except Exception as e:
            self.add_race_log(f"离开房间错误: {str(e)}")
        
    def createRanking(self):
        # 排行榜界面
        self.ranking = QWidget()
        layout = QVBoxLayout()
        
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        title = QLabel('本地排行榜')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # 排行榜类型选择
        ranking_type_layout = QHBoxLayout()
        ranking_type_label = QLabel('排行榜类型:')
        ranking_type_label.setFont(QFont('Microsoft YaHei', 14))
        ranking_type_layout.addWidget(ranking_type_label)
        
        self.ranking_type_combo = QComboBox()
        self.ranking_type_combo.setFont(QFont('Microsoft YaHei', 14))
        self.ranking_type_combo.addItems(['单次最高分', '平均得分', '总正确题数'])
        self.ranking_type_combo.currentIndexChanged.connect(self.updateRanking)
        ranking_type_layout.addWidget(self.ranking_type_combo)
        ranking_type_layout.addStretch()
        layout.addLayout(ranking_type_layout)
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("background-color: transparent; border: none;")
        
        # 排行榜表格
        self.ranking_table = QTableWidget()
        self.ranking_table.setColumnCount(6)
        self.ranking_table.setHorizontalHeaderLabels(['排名', '日期', '总题数', '正确题数', '正确率', '用时(秒)'])
        
        # 设置表格样式
        header = self.ranking_table.horizontalHeader()
        header.setFont(QFont('Microsoft YaHei', 12, QFont.Bold))
        header.setSectionResizeMode(QHeaderView.Stretch)
        self.ranking_table.setAlternatingRowColors(True)
        self.ranking_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.ranking_table.setFont(QFont('Microsoft YaHei', 12))
        
        scroll_area.setWidget(self.ranking_table)
        layout.addWidget(scroll_area, stretch=1)
        
        # 更新排行榜数据
        self.updateRanking()
        
        self.ranking.setLayout(layout)
        self.stacked_widget.addWidget(self.ranking)
    
    def updateRanking(self):
        """更新排行榜数据"""
        records = self.loadRecords()
        if not records:
            self.ranking_table.setRowCount(0)
            return
        
        # 根据选择的排行榜类型排序
        ranking_type = self.ranking_type_combo.currentIndex()
        
        if ranking_type == 0:  # 单次最高分（按正确题数降序）
            sorted_records = sorted(records, key=lambda x: x.get('correct_words', 0), reverse=True)
        elif ranking_type == 1:  # 平均得分（按正确率降序）
            sorted_records = sorted(records, key=lambda x: x.get('accuracy', 0), reverse=True)
        else:  # 总正确题数（按总正确题数降序，这里需要重新计算，因为每条记录是单次的）
            # 按日期分组，计算累计正确题数
            date_totals = {}
            for record in records:
                date = record.get('date', '')[:10]  # 只取日期部分
                correct = record.get('correct_words', 0)
                if date in date_totals:
                    date_totals[date] += correct
                else:
                    date_totals[date] = correct
            # 转换为列表并排序
            date_records = []
            for date, total_correct in date_totals.items():
                # 查找该日期的第一条记录，作为完整信息
                first_record = next((r for r in records if r.get('date', '')[:10] == date), None)
                if first_record:
                    date_records.append({
                        'date': date,
                        'total_words': sum(r.get('total_words', 0) for r in records if r.get('date', '')[:10] == date),
                        'correct_words': total_correct,
                        'accuracy': (total_correct / sum(r.get('total_words', 1) for r in records if r.get('date', '')[:10] == date)) * 100,
                        'time': sum(r.get('time', 0) for r in records if r.get('date', '')[:10] == date)
                    })
            sorted_records = sorted(date_records, key=lambda x: x.get('correct_words', 0), reverse=True)
        
        # 显示前20名
        top_records = sorted_records[:20]
        
        # 更新表格
        self.ranking_table.setRowCount(len(top_records))
        for i, record in enumerate(top_records):
            # 排名
            rank_item = QTableWidgetItem(str(i + 1))
            rank_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 0, rank_item)
            
            # 日期
            date_item = QTableWidgetItem(record.get('date', ''))
            date_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 1, date_item)
            
            # 总题数
            total_item = QTableWidgetItem(str(record.get('total_words', 0)))
            total_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 2, total_item)
            
            # 正确题数
            correct_item = QTableWidgetItem(str(record.get('correct_words', 0)))
            correct_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 3, correct_item)
            
            # 正确率
            accuracy = record.get('accuracy', 0)
            accuracy_item = QTableWidgetItem(f"{accuracy:.1f}%")
            accuracy_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 4, accuracy_item)
            
            # 用时
            time_item = QTableWidgetItem(str(record.get('time', 0)))
            time_item.setTextAlignment(Qt.AlignCenter)
            self.ranking_table.setItem(i, 5, time_item)
        
    def selectBackgroundImage(self):
        """选择开始界面背景（支持图片和视频）"""
        # 打开文件对话框选择图片或视频文件
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "选择背景（支持图片和视频）", 
            "", 
            "媒体文件 (*.jpg *.jpeg *.png *.bmp *.gif *.tiff *.svg *.mp4 *.avi *.mov *.wmv *.flv);;图片文件 (*.jpg *.jpeg *.png *.bmp *.gif *.tiff *.svg);;视频文件 (*.mp4 *.avi *.mov *.wmv *.flv);;所有文件 (*.*)"
        )
        
        if file_path:  # 如果用户选择了文件
            try:
                # 获取程序目录
                current_dir = os.path.dirname(os.path.abspath(__file__))
                
                # 获取文件扩展名
                file_ext = os.path.splitext(file_path)[1].lower()
                
                # 复制选择的文件到程序目录，根据类型命名
                if file_ext in ['.mp4', '.avi', '.mov', '.wmv', '.flv']:
                    # 视频文件
                    bg_path = os.path.join(current_dir, 'bg.mp4')
                    is_video = True
                else:
                    # 图片文件
                    bg_path = os.path.join(current_dir, 'bg.jpg')
                    is_video = False
                
                # 复制文件
                shutil.copy(file_path, bg_path)
                
                # 删除另一种类型的背景文件（如果存在）
                if is_video:
                    # 删除可能存在的图片背景
                    img_bg_path = os.path.join(current_dir, 'bg.jpg')
                    if os.path.exists(img_bg_path):
                        os.remove(img_bg_path)
                else:
                    # 删除可能存在的视频背景
                    video_bg_path = os.path.join(current_dir, 'bg.mp4')
                    if os.path.exists(video_bg_path):
                        os.remove(video_bg_path)
                
                # 更新状态标签
                if is_video:
                    self.bg_status_label.setText("当前：使用自定义背景视频")
                else:
                    self.bg_status_label.setText("当前：使用自定义背景图片")
                
                # 立即更新主菜单背景
                self.updateMainMenuBackgroundImage()
                
                # 显示成功提示
                QMessageBox.information(self, "成功", f"背景{'视频' if is_video else '图片'}已设置成功！")
            except Exception as e:
                QMessageBox.critical(self, "错误", f"设置背景失败：{str(e)}")
    
    def resetBackgroundImage(self):
        """重置开始界面背景为默认颜色"""
        try:
            # 获取程序目录
            current_dir = os.path.dirname(os.path.abspath(__file__))
            
            # 背景文件路径
            img_bg_path = os.path.join(current_dir, 'bg.jpg')
            video_bg_path = os.path.join(current_dir, 'bg.mp4')
            
            # 要删除的背景文件列表
            bg_files = [img_bg_path, video_bg_path]
            
            # 删除所有背景文件
            for bg_path in bg_files:
                if os.path.exists(bg_path):
                    # 确保有删除权限
                    if os.access(bg_path, os.W_OK):
                        os.remove(bg_path)
                    else:
                        # 如果没有权限，尝试使用管理员权限（Windows）或跳过
                        try:
                            # 使用不同的删除方式
                            import shutil
                            shutil.rmtree(bg_path) if os.path.isdir(bg_path) else os.remove(bg_path)
                        except:
                            # 如果仍然无法删除，忽略错误，继续执行
                            pass
            
            # 停止视频播放（如果正在播放）
            if hasattr(self, 'media_player'):
                self.media_player.stop()
            
            # 检查状态标签是否存在
            if hasattr(self, 'bg_status_label') and self.bg_status_label:
                self.bg_status_label.setText("当前：使用默认背景颜色")
            
            # 立即更新主菜单背景
            self.updateMainMenuBackgroundImage()
            
            # 显示成功提示
            QMessageBox.information(self, "成功", "背景已重置为默认颜色！")
        except Exception as e:
            # 更详细的错误信息
            error_msg = f"重置背景失败：{str(e)}"
            error_msg += f"\n程序目录：{current_dir}"
            error_msg += f"\n图片背景路径：{img_bg_path}"
            error_msg += f"\n视频背景路径：{video_bg_path}"
            error_msg += f"\n图片是否存在：{os.path.exists(img_bg_path)}"
            error_msg += f"\n视频是否存在：{os.path.exists(video_bg_path)}"
            if os.path.exists(img_bg_path):
                error_msg += f"\n图片是否可写：{os.access(img_bg_path, os.W_OK)}"
            if os.path.exists(video_bg_path):
                error_msg += f"\n视频是否可写：{os.access(video_bg_path, os.W_OK)}"
            QMessageBox.critical(self, "错误", error_msg)
    
    def updateMainMenuBackgroundImage(self):
        """更新主菜单背景（支持图片和视频）"""
        # 获取程序目录
        current_dir = os.path.dirname(os.path.abspath(__file__))
        img_bg_path = os.path.join(current_dir, 'bg.jpg')
        video_bg_path = os.path.join(current_dir, 'bg.mp4')
        
        # 查找主菜单
        if hasattr(self, 'main_menu'):
            # 查找背景标签
            background_label = self.main_menu.findChild(QLabel, "background_label")
            # 查找可能存在的视频播放组件
            video_widget = self.main_menu.findChild(QWidget, "video_widget")
            
            # 检查是否有视频背景
            if os.path.exists(video_bg_path):
                try:
                    # 尝试导入视频播放模块
                    from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
                    from PyQt5.QtMultimediaWidgets import QVideoWidget
                    from PyQt5.QtCore import Qt, QUrl
                    
                    # 如果视频播放组件不存在，创建它
                    if not video_widget:
                        # 如果背景标签存在，隐藏它
                        if background_label:
                            background_label.hide()
                            background_label.setPixmap(QPixmap())  # 清除图片
                        
                        # 创建视频播放组件
                        video_widget = QVideoWidget(self.main_menu)
                        video_widget.setObjectName("video_widget")
                        video_widget.setGeometry(self.main_menu.rect())
                        video_widget.setAutoFillBackground(True)
                        
                        # 创建媒体播放器
                        self.media_player = QMediaPlayer(None, QMediaPlayer.VideoSurface)
                        self.media_player.setVideoOutput(video_widget)
                        
                        # 设置媒体内容
                        media_content = QMediaContent(QUrl.fromLocalFile(video_bg_path))
                        self.media_player.setMedia(media_content)
                        
                        # 设置循环播放
                        self.media_player.stateChanged.connect(self.onMediaStateChanged)
                        
                        # 显示视频组件
                        video_widget.show()
                        
                        # 开始播放
                        self.media_player.play()
                    
                    # 确保视频组件可见并覆盖整个主菜单
                    if video_widget:
                        # 查找滚动区域
                        scroll_area = None
                        for widget in self.main_menu.findChildren(QScrollArea):
                            scroll_area = widget
                            break
                        
                        # 确保视频组件始终在滚动区域的下方
                        if scroll_area:
                            video_widget.stackUnder(scroll_area)
                        else:
                            video_widget.lower()
                        
                        # 设置视频组件的几何形状
                        video_widget.setGeometry(self.main_menu.rect())
                        
                        # 如果背景标签存在，确保它被隐藏
                        if background_label:
                            background_label.hide()
                    
                except ImportError:
                    # 如果缺少视频模块，显示错误并回退到图片模式
                    if background_label:
                        background_label.show()
                        background_label.setPixmap(QPixmap())  # 清除图片
                        background_label.setStyleSheet(f"background-color: {self.theme['main_menu_bg']};")
                except Exception as e:
                    # 其他错误，回退到图片模式
                    print(f"视频背景播放失败：{str(e)}")
                    if background_label:
                        background_label.show()
                        background_label.setPixmap(QPixmap())  # 清除图片
                        background_label.setStyleSheet(f"background-color: {self.theme['main_menu_bg']};")
            else:
                # 没有视频背景，使用图片或默认颜色
                # 如果视频组件存在，隐藏它
                if video_widget:
                    video_widget.hide()
                    # 停止视频播放
                    if hasattr(self, 'media_player'):
                        self.media_player.stop()
                
                # 显示背景标签
                if background_label:
                    background_label.show()
                    
                    # 查找滚动区域
                    scroll_area = None
                    for widget in self.main_menu.findChildren(QScrollArea):
                        scroll_area = widget
                        break
                    
                    # 检查图片是否存在
                    if os.path.exists(img_bg_path):
                        # 加载并设置背景图片
                        from PyQt5.QtGui import QPixmap
                        from PyQt5.QtCore import Qt
                        
                        # 更新背景图片
                        pixmap = QPixmap(img_bg_path)
                        background_label.setPixmap(pixmap.scaled(self.main_menu.size(), Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation))
                        background_label.setStyleSheet("background-color: transparent;")
                    else:
                        # 使用默认背景色
                        background_label.setPixmap(QPixmap())  # 清除图片
                        background_label.setStyleSheet(f"background-color: {self.theme['main_menu_bg']};")
                    
                    # 更新背景标签的几何形状，确保它始终覆盖整个主菜单
                    background_label.setGeometry(self.main_menu.rect())
                    
                    # 确保背景标签始终在滚动区域的下方
                    if scroll_area:
                        background_label.stackUnder(scroll_area)
                    else:
                        background_label.lower()
    
    def onMediaStateChanged(self, state):
        """媒体状态改变时的处理函数，用于实现循环播放"""
        from PyQt5.QtMultimedia import QMediaPlayer
        if hasattr(self, 'media_player') and state == QMediaPlayer.StoppedState:
            # 播放结束，重新开始播放
            self.media_player.play()
    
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
        
        # 创建滚动区域，解决UI显示不完全问题
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setStyleSheet("background-color: transparent; border: none;")
        
        # 滚动区域内容容器
        scroll_content = QWidget()
        scroll_layout = QVBoxLayout(scroll_content)
        scroll_layout.setAlignment(Qt.AlignTop)
        scroll_layout.setSpacing(30)
        
        # 核心设置分组 - 使用QGroupBox增强视觉分隔
        core_settings_group = QGroupBox('核心设置')
        core_settings_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        core_settings_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        core_settings_layout = QVBoxLayout()
        core_settings_layout.setSpacing(15)
        
        # 一次默写数量设置
        form_layout = QFormLayout()
        form_layout.setSpacing(15)
        
        # 默写数量标签和输入框
        self.quiz_count_spin = QSpinBox()
        self.quiz_count_spin.setRange(5, 100)  # 限制范围5-100个单词
        self.quiz_count_spin.setValue(getattr(self, 'quiz_count', 20))  # 默认20个
        
        # 设置标签
        quiz_count_label = QLabel('一次默写单词数量:')
        quiz_count_label.setFont(QFont('Microsoft YaHei', 14))
        self.quiz_count_spin.setFont(QFont('Microsoft YaHei', 14))
        
        form_layout.addRow(quiz_count_label, self.quiz_count_spin)
        core_settings_layout.addLayout(form_layout)
        
        # 主题选择
        core_settings_layout.addSpacing(20)
        theme_label = QLabel('🎨 主题设置')
        theme_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        core_settings_layout.addWidget(theme_label)
        
        # 主题选择下拉框
        theme_form_layout = QFormLayout()
        
        self.theme_combo = QComboBox()
        self.theme_combo.setFont(QFont('Microsoft YaHei', 14))
        # 更新主题列表，使用实际定义的主题
        self.theme_combo.clear()
        theme_mapping = {
            'modern_light': '现代浅色主题',
            'modern_dark': '现代深色主题',
            'gradient_light': '渐变浅色主题'
        }
        for theme_id, theme_name in theme_mapping.items():
            self.theme_combo.addItem(theme_name, theme_id)
        # 设置当前主题
        current_theme_index = self.theme_combo.findData(self.current_theme)
        if current_theme_index >= 0:
            self.theme_combo.setCurrentIndex(current_theme_index)
        # 添加主题切换信号连接
        self.theme_combo.currentIndexChanged.connect(self.onThemeChanged)
        
        theme_select_label = QLabel('选择主题:')
        theme_select_label.setFont(QFont('Microsoft YaHei', 14))
        theme_form_layout.addRow(theme_select_label, self.theme_combo)
        core_settings_layout.addLayout(theme_form_layout)
        
        # 保存设置按钮
        save_btn = QPushButton('💾 保存设置')
        save_btn.setFont(QFont('Microsoft YaHei', 14))
        save_btn.setFixedSize(120, 40)
        save_btn.clicked.connect(self.saveSettingsUI)
        core_settings_layout.addWidget(save_btn, alignment=Qt.AlignCenter)
        
        core_settings_group.setLayout(core_settings_layout)
        scroll_layout.addWidget(core_settings_group)
        
        # 界面外观分组 - 添加背景图片设置
        appearance_settings_group = QGroupBox('界面外观')
        appearance_settings_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        appearance_settings_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        appearance_settings_layout = QVBoxLayout()
        appearance_settings_layout.setSpacing(15)
        
        # 背景图片设置
        bg_label = QLabel('🖼️ 开始界面背景图片')
        bg_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        appearance_settings_layout.addWidget(bg_label)
        
        # 背景图片选择按钮
        bg_btn_layout = QHBoxLayout()
        bg_btn_layout.setSpacing(10)
        
        self.select_bg_btn = QPushButton('📁 选择背景图片')
        self.select_bg_btn.setFont(QFont('Microsoft YaHei', 14))
        self.select_bg_btn.setFixedSize(180, 40)
        self.select_bg_btn.clicked.connect(self.selectBackgroundImage)
        bg_btn_layout.addWidget(self.select_bg_btn)
        
        self.reset_bg_btn = QPushButton('🔄 重置背景图片')
        self.reset_bg_btn.setFont(QFont('Microsoft YaHei', 14))
        self.reset_bg_btn.setFixedSize(180, 40)
        self.reset_bg_btn.clicked.connect(self.resetBackgroundImage)
        bg_btn_layout.addWidget(self.reset_bg_btn)
        
        appearance_settings_layout.addLayout(bg_btn_layout)
        
        # 背景图片状态显示
        # 检查当前是否有背景图片
        current_dir = os.path.dirname(os.path.abspath(__file__))
        bg_path = os.path.join(current_dir, 'bg.jpg')
        if os.path.exists(bg_path):
            self.bg_status_label = QLabel(f"当前：使用自定义背景图片")
        else:
            self.bg_status_label = QLabel("当前：使用默认背景颜色")
        self.bg_status_label.setFont(QFont('Microsoft YaHei', 12))
        self.bg_status_label.setStyleSheet(f"color: {self.theme['text_secondary']};")
        appearance_settings_layout.addWidget(self.bg_status_label)
        
        appearance_settings_group.setLayout(appearance_settings_layout)
        scroll_layout.addWidget(appearance_settings_group)
        
        # 开发者选项分组
        dev_settings_group = QGroupBox('开发者选项')
        dev_settings_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        dev_settings_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        dev_settings_layout = QVBoxLayout()
        dev_settings_layout.setSpacing(15)
        
        # 开发者编辑UI模式开关
        from PyQt5.QtWidgets import QCheckBox
        self.dev_ui_mode_check = QCheckBox('启用开发者编辑UI模式')
        self.dev_ui_mode_check.setFont(QFont('Microsoft YaHei', 14))
        self.dev_ui_mode_check.stateChanged.connect(self.toggleDevUIMode)
        dev_settings_layout.addWidget(self.dev_ui_mode_check, alignment=Qt.AlignCenter)
        
        # 开发者通道开关 - 开启后可使用上方向键拼写正确单词
        self.dev_channel_check = QCheckBox('启用开发者通道')
        self.dev_channel_check.setFont(QFont('Microsoft YaHei', 14))
        dev_settings_layout.addWidget(self.dev_channel_check, alignment=Qt.AlignCenter)
        
        # UI编辑器控制区域
        self.ui_editor_widget = QWidget()
        self.ui_editor_layout = QVBoxLayout()
        self.ui_editor_layout.setSpacing(15)
        
        # UI布局保存按钮
        self.save_ui_layout_btn = QPushButton('💾 保存当前UI布局')
        self.save_ui_layout_btn.setFont(QFont('Microsoft YaHei', 14))
        self.save_ui_layout_btn.setFixedSize(180, 40)
        self.save_ui_layout_btn.clicked.connect(self.saveUILayout)
        self.ui_editor_layout.addWidget(self.save_ui_layout_btn, alignment=Qt.AlignCenter)
        
        # UI布局重置按钮
        self.reset_ui_layout_btn = QPushButton('🔄 重置UI布局')
        self.reset_ui_layout_btn.setFont(QFont('Microsoft YaHei', 14))
        self.reset_ui_layout_btn.setFixedSize(180, 40)
        self.reset_ui_layout_btn.clicked.connect(self.resetUILayout)
        self.ui_editor_layout.addWidget(self.reset_ui_layout_btn, alignment=Qt.AlignCenter)
        
        # UI元素边界显示开关
        self.show_borders_check = QCheckBox('显示UI元素边界')
        self.show_borders_check.setFont(QFont('Microsoft YaHei', 14))
        self.show_borders_check.stateChanged.connect(self.toggleUIBorders)
        self.ui_editor_layout.addWidget(self.show_borders_check, alignment=Qt.AlignCenter)
        
        self.ui_editor_widget.setLayout(self.ui_editor_layout)
        self.ui_editor_widget.hide()  # 默认隐藏
        dev_settings_layout.addWidget(self.ui_editor_widget)
        
        dev_settings_group.setLayout(dev_settings_layout)
        scroll_layout.addWidget(dev_settings_group)
        
        # 加载开发者通道设置
        self.dev_channel_check.setChecked(self.app_settings.get('dev_channel', False))
        
        # 单词本管理分组
        wordbook_group = QGroupBox('单词本管理')
        wordbook_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        wordbook_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        wordbook_layout = QVBoxLayout()
        wordbook_layout.setSpacing(15)
        
        # 单词本管理按钮布局
        wordbook_btn_layout = QHBoxLayout()
        wordbook_btn_layout.setSpacing(20)
        wordbook_btn_layout.setAlignment(Qt.AlignCenter)
        
        import_btn = QPushButton('📥 导入单词本')
        import_btn.setFont(QFont('Microsoft YaHei', 14))
        import_btn.setFixedSize(120, 40)
        import_btn.clicked.connect(self.importWordbook)
        wordbook_btn_layout.addWidget(import_btn)
        
        remove_btn = QPushButton('🗑️ 移除单词本')
        remove_btn.setFont(QFont('Microsoft YaHei', 14))
        remove_btn.setFixedSize(120, 40)
        remove_btn.clicked.connect(self.removeWordbook)
        wordbook_btn_layout.addWidget(remove_btn)
        
        wordbook_layout.addLayout(wordbook_btn_layout)
        
        # 显示当前可用单词本列表
        self.available_wordbooks = QListWidget()
        self.available_wordbooks.setFixedHeight(150)
        wordbook_layout.addWidget(self.available_wordbooks)
        
        wordbook_group.setLayout(wordbook_layout)
        scroll_layout.addWidget(wordbook_group)
        
        # 单词表格式说明分组
        format_group = QGroupBox('单词表格式说明')
        format_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        format_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        format_layout = QVBoxLayout()
        
        format_info = QLabel('支持格式：\n1. 单词 /ˈ音标/ 词性 释义\n2. 词组 词性 释义\n例如：\nheritage /ˈherɪtɪdʒ/ n 遗产（指国家或社会长期形成的历史、传统和特色）\ntake part in v 参与（某事）；参加（某活动）')
        format_info.setFont(QFont('Microsoft YaHei', 12))
        format_info.setWordWrap(True)
        format_info.setAlignment(Qt.AlignLeft)
        format_info.setStyleSheet(f"background-color: {self.theme['card_color']}; padding: 15px; border-radius: 5px; color: {self.theme['text_color']};")
        format_layout.addWidget(format_info)
        
        format_group.setLayout(format_layout)
        scroll_layout.addWidget(format_group)
        
        # 恢复出厂设置分组
        factory_reset_group = QGroupBox('恢复出厂设置')
        factory_reset_group.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        factory_reset_group.setStyleSheet(f"QGroupBox {{ background-color: {self.theme['settings_group_bg']}; color: {self.theme['text_color']}; border: 2px solid {self.theme['border_color']}; border-radius: 12px; padding: 20px; margin: 10px 0; }} QGroupBox::title {{ subcontrol-origin: margin; left: 20px; top: 10px; font-weight: bold; font-size: 16px; }}")
        factory_reset_layout = QVBoxLayout()
        factory_reset_layout.setSpacing(15)
        
        # 恢复出厂设置按钮 - 修复字体消失问题，使用主题颜色
        reset_btn = QPushButton('⚠️ 恢复出厂设置')
        reset_btn.setFont(QFont('Microsoft YaHei', 14))
        reset_btn.setFixedSize(150, 40)
        reset_btn.setStyleSheet(f"background-color: {self.theme['danger_color']}; color: white; border: none; border-radius: 5px;")
        reset_btn.clicked.connect(self.resetToFactorySettings)
        factory_reset_layout.addWidget(reset_btn, alignment=Qt.AlignCenter)
        
        factory_reset_group.setLayout(factory_reset_layout)
        scroll_layout.addWidget(factory_reset_group)
        
        # 刷新可用单词本列表
        self.refreshAvailableWordbooks()
        
        # 设置滚动区域内容
        scroll_area.setWidget(scroll_content)
        layout.addWidget(scroll_area)
        
        self.settings.setLayout(layout)
        self.stacked_widget.addWidget(self.settings)
        
        # 初始化UI编辑相关变量
        self.is_dev_ui_mode = False
        self.ui_layout_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ui_layout.json')
        self.ui_elements = []
        self.loadUILayout()
    
    def saveSettingsUI(self):
        """保存设置界面中的设置"""
        # 保存默写数量设置
        self.app_settings['quiz_count'] = self.quiz_count_spin.value()
        self.app_settings['theme'] = self.current_theme
        # 保存开发者通道状态
        self.app_settings['dev_channel'] = self.dev_channel_check.isChecked()
        self.saveSettings()
        
        QMessageBox.information(self, '成功', '设置已保存')
        
    def toggleDevUIMode(self, state):
        """切换开发者UI模式"""
        self.is_dev_ui_mode = state == Qt.Checked
        self.ui_editor_widget.setVisible(self.is_dev_ui_mode)
        
        if self.is_dev_ui_mode:
            self.activateUIMode()
            # 添加堆叠窗口切换事件监听
            self.stacked_widget.currentChanged.connect(self.onStackedWidgetChanged)
            QMessageBox.information(self, '开发者模式', '已进入开发者编辑UI模式！\n\n功能说明：\n1. 按住Ctrl键点击UI元素可选中并拖动\n2. 拖动UI元素可改变位置\n3. 切换界面后仍保持开发者模式\n4. 保存布局可持久化设置\n5. 显示边界可帮助调试\n\n注意：请谨慎调整，不当操作可能导致界面异常！')
        else:
            # 移除堆叠窗口切换事件监听
            try:
                self.stacked_widget.currentChanged.disconnect(self.onStackedWidgetChanged)
            except:
                pass
            self.deactivateUIMode()
            QMessageBox.information(self, '开发者模式', '已退出开发者编辑UI模式！\n\n提示：所有UI修改已保存，下次启动将保持当前布局！')
    
    def activateUIMode(self):
        """激活UI编辑模式"""
        try:
            # 收集当前界面的UI元素，而不是所有界面
            self.ui_elements = []
            self.protected_buttons = []  # 保护的按钮列表，如返回按钮
            
            # 递归收集所有子部件
            def collect_widgets(widget):
                if widget is None:
                    return
                
                # 跳过一些不需要调整的部件
                from PyQt5.QtWidgets import QScrollArea, QPushButton, QLabel, QLineEdit, QListWidget, QTextEdit, QProgressBar
                
                widget_types_to_adjust = [QPushButton, QLabel, QLineEdit, QListWidget, QTextEdit, QProgressBar]
                
                is_adjustable = False
                for widget_type in widget_types_to_adjust:
                    if isinstance(widget, widget_type):
                        is_adjustable = True
                        break
                
                if is_adjustable:
                    # 检查是否是返回按钮，需要保护
                    if isinstance(widget, QPushButton):
                        btn_text = widget.text()
                        if '返回' in btn_text or 'Back' in btn_text or 'back' in btn_text:
                            self.protected_buttons.append(widget)
                            # 继续递归处理其子部件
                        else:
                            # 检查是否是其他功能按钮，如开始默写等
                            # 如果是功能按钮，添加到保护列表，不允许拖动
                            if any(keyword in btn_text for keyword in ['开始', '保存', '取消', '确定', '提交', 'Import', 'Export']):
                                self.protected_buttons.append(widget)
                            else:
                                self.ui_elements.append(widget)
                
                # 无论当前widget是否可调整，都要递归处理其子部件
                for child in widget.children():
                    if hasattr(child, 'children'):
                        collect_widgets(child)
            
            # 只收集当前显示界面的UI元素
            current_widget = self.stacked_widget.currentWidget()
            if current_widget:
                collect_widgets(current_widget)
            
            # 为UI元素添加事件处理
            for widget in self.ui_elements:
                # 保存原始样式
                widget.setProperty('original_style', widget.styleSheet())
                
                # 保存原始事件处理
                widget.setProperty('original_mousePressEvent', widget.mousePressEvent)
                widget.setProperty('original_mouseMoveEvent', widget.mouseMoveEvent)
                widget.setProperty('original_mouseReleaseEvent', widget.mouseReleaseEvent)
                
                # 添加鼠标事件
                widget.mousePressEvent = lambda event, w=widget: self.uiMousePress(event, w)
                widget.mouseMoveEvent = lambda event, w=widget: self.uiMouseMove(event, w)
                widget.mouseReleaseEvent = lambda event, w=widget: self.uiMouseRelease(event, w)
            
        except Exception as e:
            # 记录错误但不阻止界面切换
            print(f'激活UI编辑模式失败: {str(e)}')
            # 不显示错误对话框，避免影响用户体验
    
    def onStackedWidgetChanged(self, index):
        """堆叠窗口切换事件处理"""
        # 当切换界面时重新激活UI模式
        if self.is_dev_ui_mode:
            # 先停用当前界面的UI模式
            self.deactivateUIMode()
            # 延迟激活新界面的UI模式，确保界面已完全加载
            QTimer.singleShot(100, self.activateUIMode)
    
    def deactivateUIMode(self):
        """停用UI编辑模式"""
        try:
            for widget in self.ui_elements:
                # 恢复原始样式
                if widget.property('original_style') is not None:
                    widget.setStyleSheet(widget.property('original_style'))
                
                # 恢复原始事件处理
                if widget.property('original_mousePressEvent') is not None:
                    widget.mousePressEvent = widget.property('original_mousePressEvent')
                else:
                    widget.mousePressEvent = widget.__class__.mousePressEvent
                    
                if widget.property('original_mouseMoveEvent') is not None:
                    widget.mouseMoveEvent = widget.property('original_mouseMoveEvent')
                else:
                    widget.mouseMoveEvent = widget.__class__.mouseMoveEvent
                    
                if widget.property('original_mouseReleaseEvent') is not None:
                    widget.mouseReleaseEvent = widget.property('original_mouseReleaseEvent')
                else:
                    widget.mouseReleaseEvent = widget.__class__.mouseReleaseEvent
            
            self.ui_elements.clear()
            self.protected_buttons.clear()
            self.dragged_widget = None
            self.resize_mode = None
        except Exception as e:
            QMessageBox.critical(self, '错误', f'停用UI编辑模式失败: {str(e)}')
    
    def uiMousePress(self, event, widget):
        """UI元素鼠标按下事件"""
        if not self.is_dev_ui_mode:
            return
        
        # 检查是否是保护按钮（如功能按钮、导航按钮）
        if widget in self.protected_buttons:
            # 调用原始事件处理，确保功能正常
            if widget.property('original_mousePressEvent') is not None:
                widget.property('original_mousePressEvent')(event)
            else:
                widget.__class__.mousePressEvent(widget, event)
            return
        
        # 检查是否按住了Ctrl键
        if not (event.modifiers() & Qt.ControlModifier):
            # 没有按住Ctrl键，调用原始事件处理
            if widget.property('original_mousePressEvent') is not None:
                widget.property('original_mousePressEvent')(event)
            else:
                widget.__class__.mousePressEvent(widget, event)
            return
        
        # 按住了Ctrl键，准备拖动
        self.dragged_widget = widget
        self.drag_start_pos = event.pos()
        self.widget_start_pos = widget.pos()
        
        # 高亮选中的部件
        for w in self.ui_elements:
            if w == widget:
                w.setStyleSheet('border: 2px solid #FF6B6B; background-color: rgba(255, 107, 107, 0.1);')
            else:
                if w.property('original_style') is not None:
                    w.setStyleSheet(w.property('original_style'))
    
    def uiMouseMove(self, event, widget):
        """UI元素鼠标移动事件"""
        if not self.is_dev_ui_mode or not self.dragged_widget:
            return
        
        # 计算移动距离
        delta = event.pos() - self.drag_start_pos
        new_pos = self.widget_start_pos + delta
        
        # 确保部件在父容器内
        parent = widget.parentWidget()
        if parent:
            parent_rect = parent.rect()
            widget_rect = widget.rect()
            widget_rect.moveTo(new_pos)
            
            # 限制在父容器内
            if widget_rect.left() < 0:
                new_pos.setX(0)
            if widget_rect.top() < 0:
                new_pos.setY(0)
            if widget_rect.right() > parent_rect.width():
                new_pos.setX(parent_rect.width() - widget_rect.width())
            if widget_rect.bottom() > parent_rect.height():
                new_pos.setY(parent_rect.height() - widget_rect.height())
        
        # 只在拖动时更新位置，避免颤动
        if abs(delta.x()) > 2 or abs(delta.y()) > 2:
            widget.move(new_pos)
    
    def deactivateUIMode(self):
        """停用UI编辑模式"""
        try:
            for widget in self.ui_elements:
                # 只恢复样式，不恢复位置，保持修改状态
                if widget.property('original_style') is not None:
                    widget.setStyleSheet(widget.property('original_style'))
                
                # 恢复原始事件处理
                if widget.property('original_mousePressEvent') is not None:
                    widget.mousePressEvent = widget.property('original_mousePressEvent')
                else:
                    widget.mousePressEvent = widget.__class__.mousePressEvent
                    
                if widget.property('original_mouseMoveEvent') is not None:
                    widget.mouseMoveEvent = widget.property('original_mouseMoveEvent')
                else:
                    widget.mouseMoveEvent = widget.__class__.mouseMoveEvent
                    
                if widget.property('original_mouseReleaseEvent') is not None:
                    widget.mouseReleaseEvent = widget.property('original_mouseReleaseEvent')
                else:
                    widget.mouseReleaseEvent = widget.__class__.mouseReleaseEvent
            
            self.ui_elements.clear()
            self.protected_buttons.clear()
            self.dragged_widget = None
            self.resize_mode = None
        except Exception as e:
            QMessageBox.critical(self, '错误', f'停用UI编辑模式失败: {str(e)}')
    
    def uiMouseRelease(self, event, widget):
        """UI元素鼠标释放事件"""
        if not self.is_dev_ui_mode:
            return
        
        self.dragged_widget = None
    
    def toggleUIBorders(self, state):
        """切换UI元素边界显示"""
        show_borders = state == Qt.Checked
        
        for widget in self.ui_elements:
            if show_borders:
                widget.setStyleSheet('border: 1px dashed #666;')
            else:
                if widget.property('original_style') is not None:
                    widget.setStyleSheet(widget.property('original_style'))
    
    def saveUILayout(self):
        """保存当前UI布局"""
        try:
            layout_data = []
            
            for widget in self.ui_elements:
                # 获取部件信息
                widget_info = {
                    'widget_type': widget.__class__.__name__,
                    'text': widget.text() if hasattr(widget, 'text') else '',
                    'pos': {
                        'x': widget.x(),
                        'y': widget.y()
                    },
                    'size': {
                        'width': widget.width(),
                        'height': widget.height()
                    }
                }
                layout_data.append(widget_info)
            
            # 保存到文件
            with open(self.ui_layout_file, 'w', encoding='utf-8') as f:
                json.dump(layout_data, f, ensure_ascii=False, indent=2)
            
            QMessageBox.information(self, '成功', f'UI布局已保存到 {self.ui_layout_file}')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'保存UI布局失败: {str(e)}')
    
    def loadUILayout(self):
        """加载UI布局"""
        try:
            if not os.path.exists(self.ui_layout_file):
                return
            
            with open(self.ui_layout_file, 'r', encoding='utf-8') as f:
                layout_data = json.load(f)
            
            # 应用布局到当前UI元素
            self.applyUILayout(layout_data)
            
        except json.JSONDecodeError as e:
            print(f'JSON解析错误: {str(e)}')
            QMessageBox.warning(self, '警告', f'UI布局文件格式错误: {str(e)}')
        except Exception as e:
            print(f'加载UI布局失败: {str(e)}')
            QMessageBox.warning(self, '警告', f'加载UI布局失败: {str(e)}')
    
    def applyUILayout(self, layout_data):
        """应用UI布局到当前界面"""
        try:
            # 收集当前UI元素
            current_elements = []
            
            def collect_current_widgets(widget):
                if widget is None:
                    return
                
                from PyQt5.QtWidgets import QPushButton, QLabel, QLineEdit, QListWidget, QTextEdit, QProgressBar
                
                widget_types = [QPushButton, QLabel, QLineEdit, QListWidget, QTextEdit, QProgressBar]
                
                for widget_type in widget_types:
                    if isinstance(widget, widget_type):
                        current_elements.append(widget)
                        break
                
                for child in widget.children():
                    if hasattr(child, 'children'):
                        collect_current_widgets(child)
            
            # 收集当前界面的UI元素
            current_widget = self.stacked_widget.currentWidget()
            collect_current_widgets(current_widget)
            
            applied_count = 0
            
            # 尝试匹配并应用布局
            for layout_item in layout_data:
                widget_type = layout_item.get('widget_type')
                widget_text = layout_item.get('text', '')
                widget_pos = layout_item.get('pos', {'x': 0, 'y': 0})
                widget_size = layout_item.get('size', {'width': 100, 'height': 30})
                
                # 查找匹配的UI元素
                for widget in current_elements:
                    if widget.__class__.__name__ == widget_type:
                        if hasattr(widget, 'text'):
                            if widget.text() == widget_text or widget_text in widget.text():
                                # 应用布局
                                widget.move(widget_pos['x'], widget_pos['y'])
                                widget.resize(widget_size['width'], widget_size['height'])
                                applied_count += 1
                                break
                        else:
                            # 对于没有text属性的部件，按类型匹配
                            widget.move(widget_pos['x'], widget_pos['y'])
                            widget.resize(widget_size['width'], widget_size['height'])
                            applied_count += 1
                            break
            
            print(f'成功应用 {applied_count} 个UI元素的布局')
            
        except Exception as e:
            print(f'应用UI布局失败: {str(e)}')
            QMessageBox.warning(self, '警告', f'应用UI布局失败: {str(e)}')
    
    def resetUILayout(self):
        """重置UI布局"""
        try:
            if os.path.exists(self.ui_layout_file):
                # 确认重置
                reply = QMessageBox.question(self, '确认', '确定要重置UI布局吗？这将删除所有自定义布局设置！',
                                            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
                
                if reply == QMessageBox.Yes:
                    os.remove(self.ui_layout_file)
                    QMessageBox.information(self, '成功', 'UI布局已重置！请重启应用以应用默认布局。')
            else:
                QMessageBox.information(self, '提示', '当前没有保存的自定义UI布局！')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'重置UI布局失败: {str(e)}')
    
    def refreshAvailableWordbooks(self):
        """刷新可用单词本列表"""
        self.available_wordbooks.clear()
        
        try:
            # 获取data/world目录下的所有txt文件
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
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
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.critical(self, '错误', f'刷新单词本列表失败: {str(e)}')
    
    def removeWordbook(self):
        """移除选中的单词本"""
        selected_items = self.available_wordbooks.selectedItems()
        if not selected_items:
            QMessageBox.warning(self, '警告', '请先选择要移除的单词本')
            return
        
        selected_item = selected_items[0]
        wordbook_name = selected_item.text()
        
        # 确认对话框
        reply = QMessageBox.question(self, '确认', f'确定要移除单词本 {wordbook_name} 吗？此操作不可恢复。',
                                    QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                wordbook_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world', wordbook_name)
                if os.path.exists(wordbook_path):
                    os.remove(wordbook_path)
                    QMessageBox.information(self, '成功', f'已成功移除单词本 {wordbook_name}')
                    # 刷新单词本列表
                    self.refreshAvailableWordbooks()
                    # 如果当前使用的是被移除的单词本，切换到其他单词本
                    if hasattr(self, 'selected_wordbook') and self.selected_wordbook == wordbook_name:
                        # 获取刷新后的单词本列表
                        available_wordbooks = []
                        for i in range(self.available_wordbooks.count()):
                            available_wordbooks.append(self.available_wordbooks.item(i).text())
                        # 切换到第一个可用单词本或清空选择
                        if available_wordbooks:
                            self.selected_wordbook = available_wordbooks[0]
                        else:
                            self.selected_wordbook = None
            except Exception as e:
                QMessageBox.critical(self, '错误', f'移除单词本失败: {str(e)}')
    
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
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            if not os.path.exists(wordbook_dir):
                os.makedirs(wordbook_dir)
            
            # 复制文件到data/world目录
            import shutil
            shutil.copy(file_path, os.path.join(wordbook_dir, file_name))
            
            # 刷新可用单词本列表
            self.refreshAvailableWordbooks()
            
            # 提示成功
            QMessageBox.information(self, '成功', f'单词本 "{file_name}" 导入成功！')
        
        except Exception as e:
            QMessageBox.critical(self, '错误', f'导入单词本失败: {str(e)}')
        
    def showDailyQuiz(self):
        # 显示范围选择界面，而不是直接开始默写
        self.stacked_widget.setCurrentWidget(self.range_selection)
        self.updateRangeSelectionUI()
    
    def loadSavedRanges(self):
        """加载保存的常用范围设置"""
        saved_ranges_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'saved_ranges.json')
        try:
            if os.path.exists(saved_ranges_file):
                with open(saved_ranges_file, 'r', encoding='utf-8') as f:
                    return json.load(f)
        except Exception as e:
            print(f'加载保存的范围设置失败: {str(e)}')
        return []
    
    def saveSavedRanges(self):
        """保存常用范围设置"""
        saved_ranges_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'saved_ranges.json')
        try:
            with open(saved_ranges_file, 'w', encoding='utf-8') as f:
                json.dump(self.saved_ranges, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f'保存常用范围设置失败: {str(e)}')
    
    def getSmartRecommendations(self):
        """基于用户历史数据推荐合适的默写范围"""
        recommendations = []
        
        # 基于错题数量推荐
        if len(self.all_wrong_words) > 5:
            recommendations.append({
                'id': 'wrong_words',
                'name': '错题巩固',
                'description': f'复习最近的 {len(self.all_wrong_words)} 个错题',
                'word_count': len(self.all_wrong_words),
                'color': '#FF6B6B',
                'icon': '📚'
            })
        
        # 基于学习记录推荐
        records = self.loadRecords()
        if len(records) >= 3:
            # 计算平均正确率
            avg_accuracy = sum(record.get('accuracy', 0) for record in records[-3:]) / 3
            if avg_accuracy < 70:
                recommendations.append({
                    'id': 'easy_words',
                    'name': '基础巩固',
                    'description': '推荐简单词汇，巩固基础知识',
                    'word_count': 20,
                    'color': '#4ECDC4',
                    'icon': '🏆'
                })
            else:
                recommendations.append({
                    'id': 'challenge',
                    'name': '挑战提升',
                    'description': '推荐较难词汇，提升学习水平',
                    'word_count': 20,
                    'color': '#FFA07A',
                    'icon': '🔥'
                })
        
        # 默认推荐
        if not recommendations:
            recommendations.append({
                'id': 'random',
                'name': '随机练习',
                'description': '随机选择单词进行练习',
                'word_count': 20,
                'color': '#95E1D3',
                'icon': '🎲'
            })
        
        return recommendations
    
    def createRangeSelection(self):
        """创建单词范围选择界面"""
        # 范围选择选项卡 - 提前导入所需组件
        from PyQt5.QtWidgets import QTabWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QRadioButton, QGroupBox, QButtonGroup
        
        self.range_selection = QWidget()
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 创建内容容器
        content_widget = QWidget()
        layout = QVBoxLayout(content_widget)
        layout.setContentsMargins(20, 20, 20, 20)
        
        # 返回主菜单按钮
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        # 标题
        title = QLabel('📋 选择默写范围')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        layout.addWidget(title)
        layout.addSpacing(20)
        
        # 智能推荐区域
        recommendation_title = QLabel('💡 智能推荐')
        recommendation_title.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        layout.addWidget(recommendation_title)
        
        # 推荐卡片容器 - 使用水平滚动区域
        recommendation_scroll = QScrollArea()
        recommendation_scroll.setWidgetResizable(True)
        recommendation_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        recommendation_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        recommendation_scroll.setFixedHeight(200)
        
        self.recommendation_container = QWidget()
        self.recommendation_layout = QHBoxLayout()
        self.recommendation_layout.setSpacing(15)
        self.recommendation_layout.setAlignment(Qt.AlignLeft)
        self.recommendation_container.setLayout(self.recommendation_layout)
        recommendation_scroll.setWidget(self.recommendation_container)
        layout.addWidget(recommendation_scroll)
        layout.addSpacing(20)
        
        # 选项卡组件
        self.range_tabs = QTabWidget()
        self.range_tabs.setMinimumHeight(300)
        
        # 1. 单词本选择标签页
        wordbook_tab = QWidget()
        wordbook_layout = QVBoxLayout()
        
        # 单词本列表
        wordbook_title = QLabel('📚 选择单词本')
        wordbook_title.setFont(QFont('Microsoft YaHei', 14))
        wordbook_layout.addWidget(wordbook_title)
        
        # 当前选中单词本显示
        self.current_wordbook_label = QLabel('当前选中: 无')
        self.current_wordbook_label.setFont(QFont('Microsoft YaHei', 12))
        self.current_wordbook_label.setStyleSheet('color: #666;')
        wordbook_layout.addWidget(self.current_wordbook_label)
        
        self.wordbook_list = QListWidget()
        self.wordbook_list.setMinimumHeight(150)
        self.wordbook_list.setMaximumHeight(250)
        # 设置选择模式为单选
        self.wordbook_list.setSelectionMode(QListWidget.SingleSelection)
        # 增强选中状态的视觉反馈，使用主题颜色
        wordbook_stylesheet = """
            QListWidget {
                border: 1px solid %s;
                border-radius: 5px;
                background-color: %s;
                color: %s;
            }
            QListWidget::item {
                padding: 10px;
                border-radius: 3px;
                color: %s;
            }
            QListWidget::item:selected {
                background-color: %s;
                color: white;
                font-weight: bold;
            }
            QListWidget::item:hover {
                background-color: %s;
            }
        """ % (self.theme['border_color'], self.theme['card_color'], self.theme['text_color'], self.theme['text_color'], self.theme['primary_color'], self.theme['background_color'])
        self.wordbook_list.setStyleSheet(wordbook_stylesheet)
        # 连接选择变化信号
        self.wordbook_list.itemSelectionChanged.connect(self.updateCurrentWordbookDisplay)
        wordbook_layout.addWidget(self.wordbook_list)
        
        # 刷新单词本按钮
        refresh_wordbook_btn = QPushButton('🔄 刷新单词本')
        refresh_wordbook_btn.clicked.connect(self.refreshWordbookList)
        wordbook_layout.addWidget(refresh_wordbook_btn, alignment=Qt.AlignLeft)
        
        wordbook_tab.setLayout(wordbook_layout)
        
        # 2. 范围选择标签页
        range_tab = QWidget()
        range_layout = QVBoxLayout()
        
        # 范围选项
        range_group = QGroupBox('🎯 选择范围')
        range_group_layout = QVBoxLayout()
        
        self.range_btn_group = QButtonGroup()
        
        # 全部单词
        all_range_btn = QRadioButton('全部单词')
        all_range_btn.setChecked(True)
        self.range_btn_group.addButton(all_range_btn, 0)
        range_group_layout.addWidget(all_range_btn)
        
        # 前半部分
        first_half_btn = QRadioButton('前半部分')
        self.range_btn_group.addButton(first_half_btn, 1)
        range_group_layout.addWidget(first_half_btn)
        
        # 后半部分
        second_half_btn = QRadioButton('后半部分')
        self.range_btn_group.addButton(second_half_btn, 2)
        range_group_layout.addWidget(second_half_btn)
        
        # 自定义范围
        custom_range_btn = QRadioButton('自定义范围')
        self.range_btn_group.addButton(custom_range_btn, 3)
        range_group_layout.addWidget(custom_range_btn)
        
        # 自定义范围输入区域
        self.custom_range_widget = QWidget()
        custom_range_layout = QHBoxLayout()
        custom_range_layout.setAlignment(Qt.AlignCenter)
        custom_range_layout.setSpacing(10)
        
        # 起始位置
        custom_range_layout.addWidget(QLabel('从:'))
        self.custom_start_spin = QSpinBox()
        self.custom_start_spin.setMinimum(1)
        self.custom_start_spin.setMaximum(1000)
        self.custom_start_spin.setValue(1)
        custom_range_layout.addWidget(self.custom_start_spin)
        
        custom_range_layout.addWidget(QLabel('到:'))
        self.custom_end_spin = QSpinBox()
        self.custom_end_spin.setMinimum(1)
        self.custom_end_spin.setMaximum(1000)
        self.custom_end_spin.setValue(20)
        custom_range_layout.addWidget(self.custom_end_spin)
        
        self.custom_range_widget.setLayout(custom_range_layout)
        self.custom_range_widget.hide()  # 默认隐藏
        range_group_layout.addWidget(self.custom_range_widget)
        
        # 连接单选按钮信号，控制自定义范围输入区域的显示/隐藏
        custom_range_btn.toggled.connect(self.custom_range_widget.setVisible)
        
        range_group.setLayout(range_group_layout)
        range_layout.addWidget(range_group)
        
        # 难度选择
        difficulty_group = QGroupBox('⭐ 难度选择')
        difficulty_group_layout = QVBoxLayout()
        
        self.difficulty_btn_group = QButtonGroup()
        
        # 全部难度
        all_diff_btn = QRadioButton('全部难度')
        all_diff_btn.setChecked(True)
        self.difficulty_btn_group.addButton(all_diff_btn, 0)
        difficulty_group_layout.addWidget(all_diff_btn)
        
        # 简单
        easy_btn = QRadioButton('简单 (1-2个字母)')
        self.difficulty_btn_group.addButton(easy_btn, 1)
        difficulty_group_layout.addWidget(easy_btn)
        
        # 中等
        medium_btn = QRadioButton('中等 (3-5个字母)')
        self.difficulty_btn_group.addButton(medium_btn, 2)
        difficulty_group_layout.addWidget(medium_btn)
        
        # 困难
        hard_btn = QRadioButton('困难 (6个字母以上)')
        self.difficulty_btn_group.addButton(hard_btn, 3)
        difficulty_group_layout.addWidget(hard_btn)
        
        difficulty_group.setLayout(difficulty_group_layout)
        range_layout.addWidget(difficulty_group)
        
        range_tab.setLayout(range_layout)
        
        # 3. 常用范围标签页
        saved_tab = QWidget()
        saved_layout = QVBoxLayout()
        
        saved_title = QLabel('💾 常用范围设置')
        saved_title.setFont(QFont('Microsoft YaHei', 14))
        saved_layout.addWidget(saved_title)
        
        self.saved_ranges_list = QListWidget()
        self.saved_ranges_list.setMinimumHeight(150)
        self.saved_ranges_list.setMaximumHeight(250)
        saved_layout.addWidget(self.saved_ranges_list)
        
        # 保存当前设置按钮
        save_range_btn = QPushButton('💾 保存当前设置')
        save_range_btn.clicked.connect(self.saveCurrentRange)
        saved_layout.addWidget(save_range_btn, alignment=Qt.AlignLeft)
        
        saved_tab.setLayout(saved_layout)
        
        # 添加标签页到选项卡
        self.range_tabs.addTab(wordbook_tab, '📚 单词本')
        self.range_tabs.addTab(range_tab, '🎯 范围')
        self.range_tabs.addTab(saved_tab, '💾 常用')
        
        layout.addWidget(self.range_tabs)
        layout.addSpacing(20)
        
        # 范围预览和进度指示
        preview_group = QGroupBox('👀 范围预览')
        preview_layout = QGridLayout()
        preview_layout.setColumnStretch(0, 1)
        preview_layout.setColumnStretch(1, 1)
        
        # 单词数量
        self.word_count_label = QLabel('单词数量: 0')
        self.word_count_label.setFont(QFont('Microsoft YaHei', 12))
        self.word_count_label.setWordWrap(True)
        preview_layout.addWidget(self.word_count_label, 0, 0)
        
        # 难度分布
        self.difficulty_dist_label = QLabel('难度分布: 简单: 0, 中等: 0, 困难: 0')
        self.difficulty_dist_label.setFont(QFont('Microsoft YaHei', 12))
        self.difficulty_dist_label.setWordWrap(True)
        preview_layout.addWidget(self.difficulty_dist_label, 0, 1)
        
        # 预计完成时间
        self.estimate_time_label = QLabel('预计完成时间: 0分钟')
        self.estimate_time_label.setFont(QFont('Microsoft YaHei', 12))
        self.estimate_time_label.setWordWrap(True)
        preview_layout.addWidget(self.estimate_time_label, 1, 0)
        
        # 进度条
        self.range_progress = QProgressBar()
        self.range_progress.setValue(0)
        self.range_progress.setFormat('已掌握: 0%')
        preview_layout.addWidget(self.range_progress, 1, 1)
        
        preview_group.setLayout(preview_layout)
        layout.addWidget(preview_group)
        layout.addSpacing(20)
        
        # 开始默写按钮
        self.start_quiz_btn = QPushButton('🚀 开始默写')
        self.start_quiz_btn.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.start_quiz_btn.setStyleSheet('background-color: #4CAF50; color: white; border-radius: 8px; padding: 10px;')
        self.start_quiz_btn.clicked.connect(self.startQuizFromSelection)
        self.start_quiz_btn.setMinimumHeight(50)
        layout.addWidget(self.start_quiz_btn, alignment=Qt.AlignCenter)
        
        # 添加弹性空间
        layout.addStretch()
        
        # 将内容容器添加到滚动区域
        scroll_area.setWidget(content_widget)
        
        # 创建主布局并添加滚动区域
        main_layout = QVBoxLayout(self.range_selection)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(scroll_area)
        
        self.stacked_widget.addWidget(self.range_selection)
    
    def updateRangeSelectionUI(self):
        """更新范围选择界面UI"""
        # 刷新智能推荐
        self.refreshRecommendations()
        
        # 刷新单词本列表
        self.refreshWordbookList()
        
        # 刷新常用范围列表
        self.refreshSavedRangesList()
        
        # 更新范围预览
        self.updateRangePreview()
    
    def refreshRecommendations(self):
        """刷新智能推荐卡片"""
        # 清空现有推荐
        for i in reversed(range(self.recommendation_layout.count())):
            widget = self.recommendation_layout.itemAt(i).widget()
            if widget is not None:
                widget.deleteLater()
        
        # 添加加载状态
        loading_label = QLabel('📡 正在生成智能推荐...')
        loading_label.setFont(QFont('Microsoft YaHei', 14))
        loading_label.setAlignment(Qt.AlignCenter)
        loading_label.setStyleSheet(f"color: {self.theme['text_color']};")
        self.recommendation_layout.addWidget(loading_label)
        
        # 模拟加载延迟
        QTimer.singleShot(500, lambda: self._loadRecommendations())
    
    def _loadRecommendations(self):
        """实际加载推荐内容"""
        # 清空加载提示
        for i in reversed(range(self.recommendation_layout.count())):
            widget = self.recommendation_layout.itemAt(i).widget()
            if widget is not None:
                widget.deleteLater()
        
        # 获取智能推荐
        recommendations = self.getSmartRecommendations()
        
        if not recommendations:
            # 空状态提示
            empty_label = QLabel('📭 暂无推荐内容，请尝试其他选择方式')
            empty_label.setFont(QFont('Microsoft YaHei', 14))
            empty_label.setAlignment(Qt.AlignCenter)
            empty_label.setStyleSheet(f"color: {self.theme['text_color']};")
            self.recommendation_layout.addWidget(empty_label)
        else:
            # 创建推荐卡片
            for rec in recommendations:
                card = QWidget()
                # 使用主题系统的颜色，确保主题切换时能正确显示
                card.setStyleSheet(f"""
                    background-color: {rec['color']};
                    border-radius: 10px;
                    padding: 15px;
                    color: white;
                    border: 1px solid {self.theme['border_color']};
                """)
                card_layout = QVBoxLayout()
                
                # 标题
                title_label = QLabel(f"{rec['icon']} {rec['name']}")
                title_label.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
                title_label.setAlignment(Qt.AlignCenter)
                card_layout.addWidget(title_label)
                
                # 描述
                desc_label = QLabel(rec['description'])
                desc_label.setFont(QFont('Microsoft YaHei', 10))
                desc_label.setAlignment(Qt.AlignCenter)
                desc_label.setWordWrap(True)
                card_layout.addWidget(desc_label)
                
                # 单词数量
                count_label = QLabel(f"📝 {rec['word_count']}个单词")
                count_label.setFont(QFont('Microsoft YaHei', 12, QFont.Bold))
                count_label.setAlignment(Qt.AlignCenter)
                card_layout.addWidget(count_label)
                
                # 选择按钮 - 使用主题颜色
                select_btn = QPushButton('✅ 选择')
                select_btn.setFont(QFont('Microsoft YaHei', 10))
                select_btn.setStyleSheet(f"""
                    background-color: white;
                    color: {self.theme['text_color']};
                    border-radius: 5px;
                    padding: 5px;
                    border: 1px solid {self.theme['border_color']};
                """)
                select_btn.clicked.connect(lambda checked, r=rec: self.selectRecommendedRange(r))
                card_layout.addWidget(select_btn)
                
                card.setLayout(card_layout)
                card.setFixedWidth(150)
                self.recommendation_layout.addWidget(card)
    
    def refreshWordbookList(self):
        """刷新单词本列表"""
        self.wordbook_list.clear()
        
        # 添加加载提示
        loading_item = QListWidgetItem('📡 正在加载单词本...')
        loading_item.setFlags(Qt.NoItemFlags)  # 禁止选择
        self.wordbook_list.addItem(loading_item)
        
        # 异步加载单词本列表
        QTimer.singleShot(200, self._loadWordbookList)
    
    def updateCurrentWordbookDisplay(self):
        """更新当前选中单词本的显示"""
        selected_items = self.wordbook_list.selectedItems()
        if selected_items:
            self.current_wordbook_label.setText(f'当前选中: {selected_items[0].text()}')
            self.current_wordbook_label.setStyleSheet('color: #4CAF50; font-weight: bold;')
            # 当用户选择不同的单词本时，重新加载单词并更新进度显示
            wordbook_name = selected_items[0].text()
            self.loadWords(wordbook_name)
            self.updateRangePreview()
        else:
            self.current_wordbook_label.setText('当前选中: 无')
            self.current_wordbook_label.setStyleSheet('color: #666;')
    
    def _loadWordbookList(self):
        """实际加载单词本列表"""
        self.wordbook_list.clear()
        
        try:
            # 获取data/world目录下的所有txt文件
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            available_wordbooks = []
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    available_wordbooks.append(filename)
            
            if not available_wordbooks:
                # 空状态提示
                empty_item = QListWidgetItem('📭 暂无可用单词本，请先导入')
                empty_item.setFlags(Qt.NoItemFlags)
                empty_item.setForeground(QColor('#888'))
                self.wordbook_list.addItem(empty_item)
                self.current_wordbook_label.setText('当前选中: 无')
                self.current_wordbook_label.setStyleSheet('color: #666;')
            else:
                # 添加到列表
                for wordbook in available_wordbooks:
                    item = QListWidgetItem(wordbook)
                    if wordbook == self.selected_wordbook:
                        item.setSelected(True)
                    self.wordbook_list.addItem(item)
                # 更新当前选中显示
                self.updateCurrentWordbookDisplay()
        except Exception as e:
            # 错误状态提示
            error_item = QListWidgetItem(f'❌ 加载失败: {str(e)}')
            error_item.setFlags(Qt.NoItemFlags)
            error_item.setForeground(QColor('#FF6B6B'))
            self.wordbook_list.addItem(error_item)
            self.current_wordbook_label.setText('当前选中: 无')
            self.current_wordbook_label.setStyleSheet('color: #666;')
    
    def refreshSavedRangesList(self):
        """刷新常用范围列表"""
        self.saved_ranges_list.clear()
        
        # 添加加载提示
        loading_item = QListWidgetItem('📡 正在加载常用范围...')
        loading_item.setFlags(Qt.NoItemFlags)  # 禁止选择
        self.saved_ranges_list.addItem(loading_item)
        
        # 异步加载常用范围列表
        QTimer.singleShot(200, self._loadSavedRangesList)
    
    def _loadSavedRangesList(self):
        """实际加载常用范围列表"""
        self.saved_ranges_list.clear()
        
        if not self.saved_ranges:
            # 空状态提示
            empty_item = QListWidgetItem('📭 暂无保存的常用范围')
            empty_item.setFlags(Qt.NoItemFlags)
            empty_item.setForeground(QColor('#888'))
            self.saved_ranges_list.addItem(empty_item)
        else:
            # 添加常用范围到列表
            for i, saved_range in enumerate(self.saved_ranges):
                item = QListWidgetItem(f"{saved_range['name']} - {saved_range['wordbook']} - {saved_range['range']}")
                item.setData(Qt.UserRole, saved_range)
                self.saved_ranges_list.addItem(item)
    
    def saveCurrentRange(self):
        """保存当前范围设置"""
        # 获取当前设置
        current_settings = {
            'name': f'范围 {len(self.saved_ranges) + 1}',
            'wordbook': self.selected_wordbook,
            'range': self.selected_range,
            'difficulty': self.selected_difficulty,
            'timestamp': self.getCurrentTimestamp()
        }
        
        # 添加到保存的范围列表
        self.saved_ranges.append(current_settings)
        self.saveSavedRanges()
        
        # 刷新列表
        self.refreshSavedRangesList()
        
        QMessageBox.information(self, '成功', '当前范围设置已保存！')
    
    def selectRecommendedRange(self, recommendation):
        """选择智能推荐的范围"""
        # 根据推荐类型设置不同的范围
        if recommendation['id'] == 'wrong_words':
            # 使用错题本，错题来自当前单词本
            self.selected_range = 'wrong_words'
        else:
            # 其他推荐使用默认设置，保持当前选中的单词本
            self.selected_range = 'all'
        
        # 更新UI
        self.refreshWordbookList()
        self.updateRangePreview()
    
    def createWordProficiency(self):
        """创建单词熟练度界面"""
        self.word_proficiency_view = QWidget()
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 创建内容容器
        content_widget = QWidget()
        main_layout = QVBoxLayout(content_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        main_layout.setSpacing(20)
        
        # 返回主菜单按钮
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.setFont(QFont('Microsoft YaHei', 14))
        back_btn.setFixedHeight(40)
        back_btn.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                border-radius: 5px;
                padding: 0 20px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        main_layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        # 标题
        title = QLabel('📊 单词熟练度')
        title.setFont(QFont('Microsoft YaHei', 28, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        title.setStyleSheet("color: #333;")
        main_layout.addWidget(title)
        
        # 顶部区域：统计概览和筛选
        top_section = QWidget()
        top_section.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 25px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        top_layout = QHBoxLayout(top_section)
        top_layout.setSpacing(20)
        
        # 左侧：统计概览
        overview_widget = QWidget()
        overview_layout = QVBoxLayout(overview_widget)
        overview_layout.setSpacing(15)
        
        overview_title = QLabel('📋 整体概览')
        overview_title.setFont(QFont('Microsoft YaHei', 18, QFont.Bold))
        overview_title.setStyleSheet("color: #333;")
        overview_layout.addWidget(overview_title)
        
        # 统计数据 - 使用网格布局
        stats_grid = QGridLayout()
        stats_grid.setSpacing(15)
        
        # 单词本选择
        stats_grid.addWidget(QLabel('单词本:'), 0, 0)
        self.proficiency_wordbook_combo = QComboBox()
        self.proficiency_wordbook_combo.setFont(QFont('Microsoft YaHei', 14))
        self.proficiency_wordbook_combo.setMinimumWidth(200)
        self.proficiency_wordbook_combo.setStyleSheet("""
            QComboBox {
                border: 1px solid #ddd;
                border-radius: 5px;
                padding: 8px 12px;
            }
        """)
        stats_grid.addWidget(self.proficiency_wordbook_combo, 0, 1)
        
        # 单词总数
        stats_grid.addWidget(QLabel('总单词数:'), 1, 0)
        self.total_words_label = QLabel('0')
        self.total_words_label.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.total_words_label.setStyleSheet("color: #2196F3;")
        stats_grid.addWidget(self.total_words_label, 1, 1)
        
        # 已掌握单词数
        stats_grid.addWidget(QLabel('已掌握:'), 2, 0)
        self.mastered_words_label = QLabel('0')
        self.mastered_words_label.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.mastered_words_label.setStyleSheet("color: #4CAF50;")
        stats_grid.addWidget(self.mastered_words_label, 2, 1)
        
        # 掌握率
        stats_grid.addWidget(QLabel('掌握率:'), 3, 0)
        self.mastery_rate_label = QLabel('0%')
        self.mastery_rate_label.setFont(QFont('Microsoft YaHei', 16, QFont.Bold))
        self.mastery_rate_label.setStyleSheet("color: #FF9800;")
        stats_grid.addWidget(self.mastery_rate_label, 3, 1)
        
        # 刷新单词本列表并连接信号（所有UI元素已创建完成）
        self.refreshProficiencyWordbookList()
        self.proficiency_wordbook_combo.currentTextChanged.connect(self.updateProficiencyOverview)
        
        overview_layout.addLayout(stats_grid)
        top_layout.addWidget(overview_widget, 1)
        
        # 右侧：熟练度分布
        distribution_widget = QWidget()
        distribution_widget.setMinimumWidth(300)
        distribution_layout = QVBoxLayout(distribution_widget)
        distribution_layout.setSpacing(15)
        
        distribution_title = QLabel('📈 熟练度分布')
        distribution_title.setFont(QFont('Microsoft YaHei', 18, QFont.Bold))
        distribution_title.setStyleSheet("color: #333;")
        distribution_layout.addWidget(distribution_title)
        
        # 熟练度分布列表
        self.proficiency_list = QListWidget()
        self.proficiency_list.setMinimumHeight(200)
        self.proficiency_list.setStyleSheet("""
            QListWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                padding: 10px;
                background-color: #fafafa;
            }
            QListWidget::item {
                padding: 12px 16px;
                border-radius: 6px;
                margin-bottom: 8px;
                background-color: white;
                border: 1px solid #f0f0f0;
                font-size: 14px;
            }
            QListWidget::item:hover {
                background-color: #f5f5f5;
            }
        """)
        distribution_layout.addWidget(self.proficiency_list)
        top_layout.addWidget(distribution_widget, 1)
        
        main_layout.addWidget(top_section)
        
        # 单词列表区域 - 充分利用16:9宽屏
        word_list_widget = QWidget()
        word_list_widget.setStyleSheet("""
            QWidget {
                background-color: white;
                border-radius: 12px;
                padding: 25px;
                box-shadow: 0 2px 8px rgba(0, 0, 0, 0.1);
            }
        """)
        word_list_layout = QVBoxLayout(word_list_widget)
        word_list_layout.setSpacing(15)
        
        # 单词列表标题和筛选
        list_header = QHBoxLayout()
        list_header.setAlignment(Qt.AlignLeft)
        
        word_list_title = QLabel('📚 单词详情')
        word_list_title.setFont(QFont('Microsoft YaHei', 18, QFont.Bold))
        word_list_title.setStyleSheet("color: #333;")
        list_header.addWidget(word_list_title)
        
        list_header.addStretch()
        
        # 熟练度筛选
        filter_widget = QWidget()
        filter_layout = QHBoxLayout(filter_widget)
        filter_layout.setSpacing(10)
        
        filter_label = QLabel('筛选熟练度:')
        filter_label.setFont(QFont('Microsoft YaHei', 14))
        filter_layout.addWidget(filter_label)
        
        self.proficiency_filter = QComboBox()
        self.proficiency_filter.setFont(QFont('Microsoft YaHei', 14))
        self.proficiency_filter.setStyleSheet("""
            QComboBox {
                border: 1px solid #ddd;
                border-radius: 5px;
                padding: 8px 12px;
            }
        """)
        self.proficiency_filter.addItems(['全部', '生疏 (0)', '初学 (1)', '熟悉 (2)', '熟练 (3)', '精通 (4)', '大师 (5)'])
        self.proficiency_filter.currentIndexChanged.connect(self.updateProficiencyWordList)
        filter_layout.addWidget(self.proficiency_filter)
        
        list_header.addWidget(filter_widget)
        word_list_layout.addLayout(list_header)
        
        # 单词表格 - 优化样式和清晰度
        self.proficiency_table = QTableWidget()
        self.proficiency_table.setColumnCount(3)
        self.proficiency_table.setHorizontalHeaderLabels(['单词', '释义', '熟练度'])
        
        # 优化表格样式
        header = self.proficiency_table.horizontalHeader()
        header.setFont(QFont('Microsoft YaHei', 14, QFont.Bold))
        header.setStyleSheet("""
            QHeaderView::section {
                background-color: #f0f0f0;
                color: #333;
                padding: 12px;
                border: 1px solid #ddd;
            }
        """)
        header.setSectionResizeMode(QHeaderView.Stretch)
        
        self.proficiency_table.setStyleSheet("""
            QTableWidget {
                border: 2px solid #e0e0e0;
                border-radius: 8px;
                background-color: white;
            }
            QTableWidget::item {
                padding: 12px;
                font-size: 14px;
                border-bottom: 1px solid #f0f0f0;
            }
            QTableWidget::item:selected {
                background-color: #e3f2fd;
            }
            QTableWidget::alternating-row-color {
                background-color: #fafafa;
            }
        """)
        self.proficiency_table.setAlternatingRowColors(True)
        self.proficiency_table.setMinimumHeight(400)
        word_list_layout.addWidget(self.proficiency_table)
        
        main_layout.addWidget(word_list_widget)
        
        scroll_area.setWidget(content_widget)
        
        # 创建主布局并添加滚动区域
        proficiency_layout = QVBoxLayout(self.word_proficiency_view)
        proficiency_layout.setContentsMargins(0, 0, 0, 0)
        proficiency_layout.addWidget(scroll_area)
        
        # 添加到堆叠窗口
        self.stacked_widget.addWidget(self.word_proficiency_view)
        
        # 初始更新数据
        self.updateProficiencyOverview()
    
    def refreshProficiencyWordbookList(self):
        """刷新熟练度界面的单词本列表"""
        self.proficiency_wordbook_combo.clear()
        try:
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    self.proficiency_wordbook_combo.addItem(filename)
            
            # 默认选择第一个单词本
            if self.proficiency_wordbook_combo.count() > 0:
                self.proficiency_wordbook_combo.setCurrentIndex(0)
        except Exception as e:
            print(f'刷新单词本列表失败: {str(e)}')
    
    def updateProficiencyOverview(self):
        """更新熟练度概览信息"""
        # 获取当前选择的单词本
        wordbook_name = self.proficiency_wordbook_combo.currentText()
        
        try:
            # 加载单词（直接更新self.words，不保存原始副本）
            if wordbook_name:
                self.loadWords(wordbook_name)
            else:
                self.words = []
            
            # 统计数据
            total_words = len(self.words)
            mastered_words = sum(1 for word in self.words if word.get('proficiency', 0) >= 3)
            mastery_rate = 0
            if total_words > 0:
                mastery_rate = (mastered_words / total_words) * 100
            
            # 更新标签
            self.total_words_label.setText(f'总单词数: {total_words}')
            self.mastered_words_label.setText(f'已掌握单词数: {mastered_words}')
            self.mastery_rate_label.setText(f'掌握率: {mastery_rate:.1f}%')
            
            # 更新熟练度分布
            self.updateProficiencyDistribution()
            
            # 更新单词列表
            self.updateProficiencyWordList()
        except Exception as e:
            print(f'更新熟练度概览失败: {str(e)}')
            # 重置为安全状态
            self.words = []
            self.total_words_label.setText('总单词数: 0')
            self.mastered_words_label.setText('已掌握单词数: 0')
            self.mastery_rate_label.setText('掌握率: 0.0%')
            self.updateProficiencyDistribution()
            self.updateProficiencyWordList()
    
    def updateProficiencyDistribution(self):
        """更新熟练度分布"""
        self.proficiency_list.clear()
        
        # 统计各熟练度等级的单词数量
        proficiency_counts = {0: 0, 1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for word in self.words:
            proficiency = word.get('proficiency', 0)
            proficiency_counts[proficiency] += 1
        
        # 添加到列表
        proficiency_names = {
            0: '🔴 生疏',
            1: '🟠 初学',
            2: '🟡 熟悉',
            3: '🟢 熟练',
            4: '🔵 精通',
            5: '🟣 大师'
        }
        
        for proficiency, count in proficiency_counts.items():
            item = QListWidgetItem(f'{proficiency_names[proficiency]}: {count} 个单词')
            self.proficiency_list.addItem(item)
    
    def updateProficiencyWordList(self):
        """更新熟练度单词列表"""
        self.proficiency_table.setRowCount(0)
        
        # 获取筛选条件
        filter_index = self.proficiency_filter.currentIndex()
        
        # 过滤单词
        filtered_words = []
        for word in self.words:
            proficiency = word.get('proficiency', 0)
            if filter_index == 0 or proficiency == filter_index - 1:
                filtered_words.append(word)
        
        # 添加到表格
        for i, word in enumerate(filtered_words):
            row = self.proficiency_table.rowCount()
            self.proficiency_table.insertRow(row)
            
            self.proficiency_table.setItem(row, 0, QTableWidgetItem(word['word']))
            self.proficiency_table.setItem(row, 1, QTableWidgetItem(word['meaning']))
            
            proficiency = word.get('proficiency', 0)
            proficiency_names = ['🔴 生疏', '🟠 初学', '🟡 熟悉', '🟢 熟练', '🔵 精通', '🟣 大师']
            self.proficiency_table.setItem(row, 2, QTableWidgetItem(proficiency_names[proficiency]))
    
    def createWordPreview(self):
        """创建单词预览界面"""
        self.word_preview = QWidget()
        
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        
        # 创建内容容器
        content_widget = QWidget()
        main_layout = QVBoxLayout(content_widget)
        main_layout.setContentsMargins(20, 20, 20, 20)
        
        # 返回主菜单按钮
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        main_layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        # 标题
        title = QLabel('👁️ 单词预览')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        main_layout.addWidget(title)
        main_layout.addSpacing(20)
        
        # 筛选和搜索区域
        filter_widget = QWidget()
        filter_layout = QHBoxLayout()
        filter_layout.setSpacing(15)
        filter_layout.setAlignment(Qt.AlignCenter)
        
        # 单词本选择
        filter_layout.addWidget(QLabel('单词本:'))
        self.preview_wordbook_combo = QComboBox()
        self.refreshPreviewWordbookList()
        self.preview_wordbook_combo.currentTextChanged.connect(self.onWordbookChanged)
        filter_layout.addWidget(self.preview_wordbook_combo)
        
        # 搜索框
        filter_layout.addWidget(QLabel('搜索:'))
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText('输入单词或释义搜索...')
        self.search_edit.returnPressed.connect(self.searchWords)
        self.search_edit.textChanged.connect(self.searchWords)  # 实时搜索
        filter_layout.addWidget(self.search_edit)
        
        # 筛选按钮
        self.filter_btn = QPushButton('🔍 筛选')
        self.filter_btn.clicked.connect(self.searchWords)
        filter_layout.addWidget(self.filter_btn)
        
        filter_widget.setLayout(filter_layout)
        main_layout.addWidget(filter_widget)
        main_layout.addSpacing(20)
        
        # 单词列表区域
        self.word_preview_table = QTableWidget()
        self.word_preview_table.setColumnCount(7)
        self.word_preview_table.setHorizontalHeaderLabels(['单词', '词性', '音标', '释义', '示例句子', '熟练度', '操作'])
        
        # 设置表格属性
        header = self.word_preview_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        self.word_preview_table.setAlternatingRowColors(True)
        self.word_preview_table.setSelectionBehavior(QTableWidget.SelectRows)
        self.word_preview_table.setMinimumHeight(400)
        
        # 设置行高，确保文字能完整显示
        self.word_preview_table.verticalHeader().setDefaultSectionSize(60)  # 设置默认行高为60像素
        self.word_preview_table.verticalHeader().setMinimumSectionSize(40)  # 设置最小行高为40像素
        
        main_layout.addWidget(self.word_preview_table)
        main_layout.addSpacing(20)
        
        # 分页控制区域
        pagination_widget = QWidget()
        pagination_layout = QHBoxLayout()
        pagination_layout.setAlignment(Qt.AlignCenter)
        pagination_layout.setSpacing(15)
        
        # 每页显示数量
        pagination_layout.addWidget(QLabel('每页:'))
        self.page_size_combo = QComboBox()
        self.page_size_combo.addItems(['10', '20', '30', '50'])
        self.page_size_combo.setCurrentText('20')
        self.page_size_combo.currentTextChanged.connect(self.onPageSizeChanged)
        pagination_layout.addWidget(self.page_size_combo)
        
        # 页码信息
        self.page_info_label = QLabel('第 0 页，共 0 页')
        pagination_layout.addWidget(self.page_info_label)
        
        # 翻页按钮
        self.prev_page_btn = QPushButton('上一页')
        self.prev_page_btn.clicked.connect(self.prevPage)
        pagination_layout.addWidget(self.prev_page_btn)
        
        self.next_page_btn = QPushButton('下一页')
        self.next_page_btn.clicked.connect(self.nextPage)
        pagination_layout.addWidget(self.next_page_btn)
        
        pagination_widget.setLayout(pagination_layout)
        main_layout.addWidget(pagination_widget)
        main_layout.addSpacing(20)
        
        # 操作按钮区域
        action_widget = QWidget()
        action_layout = QHBoxLayout()
        action_layout.setAlignment(Qt.AlignCenter)
        action_layout.setSpacing(20)
        
        # 全选/取消全选
        self.select_all_btn = QPushButton('全选')
        self.select_all_btn.clicked.connect(self.selectAllWords)
        action_layout.addWidget(self.select_all_btn)
        
        # 标记选中单词
        self.mark_words_btn = QPushButton('⭐ 标记选中单词')
        self.mark_words_btn.clicked.connect(self.markSelectedWords)
        action_layout.addWidget(self.mark_words_btn)
        
        # 清除标记
        self.clear_marks_btn = QPushButton('🗑️ 清除标记')
        self.clear_marks_btn.clicked.connect(self.clearMarkedWords)
        action_layout.addWidget(self.clear_marks_btn)
        
        action_widget.setLayout(action_layout)
        main_layout.addWidget(action_widget)
        
        # 将内容容器添加到滚动区域
        scroll_area.setWidget(content_widget)
        
        # 创建主布局并添加滚动区域
        word_preview_layout = QVBoxLayout(self.word_preview)
        word_preview_layout.setContentsMargins(0, 0, 0, 0)
        word_preview_layout.addWidget(scroll_area)
        
        # 添加到堆叠窗口
        self.stacked_widget.addWidget(self.word_preview)
        
        # 初始化分页变量
        self.current_page = 1
        self.page_size = 20
        self.filtered_words = self.words.copy()
        self.marked_words = set()
        
        # 加载单词列表
        self.loadWordPreviewList()
    
    def update_word_proficiency(self, word, is_correct, spell_time_sec=0):
        """根据用户回答更新单词熟练度
        
        Args:
            word (str): 单词
            is_correct (bool): 是否回答正确
            spell_time_sec (float): 拼写时间（秒）
        """
        # 获取当前熟练度，默认为0
        current_proficiency = self.word_proficiency.get(word, 0)
        
        # 检查该单词是否使用了发音功能
        used_pronunciation = getattr(self, 'word_used_pronunciation', {}).get(word, False)
        
        # 根据拼写时间调整熟练度变化幅度
        # 拼写越快，掌握程度越高，熟练度变化越大
        # 拼写越慢，掌握程度越低，熟练度变化越小
        time_factor = 1.0
        if spell_time_sec > 6:
            # 超过6秒，拼写较慢
            time_factor = 0.5
        elif spell_time_sec > 3:
            # 3-6秒，拼写一般
            time_factor = 0.75
        # 0-3秒，拼写较快，time_factor = 1.0
        
        # 熟练度变化值
        change = 0
        
        if is_correct:
            if used_pronunciation:
                # 使用了发音功能，熟练度增长减半（向下取整，即不增长）
                change = 0
            else:
                # 未使用发音功能，根据拼写时间调整增长
                change = int(1 * time_factor)
        else:
            # 错误情况，根据拼写时间调整下降
            # 拼写越快出错，说明越不熟练，下降越多
            # 拼写越慢出错，下降越少
            if spell_time_sec <= 3:
                # 拼写快但错误，下降更多
                change = -1
            else:
                # 拼写慢且错误，下降较少
                change = -1
        
        # 计算新熟练度，范围保持在0-5
        new_proficiency = max(0, min(current_proficiency + change, 5))
        
        # 更新熟练度字典
        self.word_proficiency[word] = new_proficiency
        
        # 更新单词对象的熟练度属性
        for word_obj in self.words:
            if word_obj['word'] == word:
                word_obj['proficiency'] = new_proficiency
                break
        
        # 保存熟练度数据到文件
        self.saveWordProficiency()
        
        # 更新单词本进度显示
        self.updateWordbookProgress()
    
    def showWordPreview(self):
        """显示单词预览界面"""
        self.stacked_widget.setCurrentWidget(self.word_preview)
        self.loadWordPreviewList()
    
    def showWordProficiency(self):
        """显示单词熟练度界面"""
        self.stacked_widget.setCurrentWidget(self.word_proficiency_view)
        # 刷新单词本列表
        self.refreshProficiencyWordbookList()
        # 确保有默认选择的单词本
        if self.proficiency_wordbook_combo.count() > 0:
            self.proficiency_wordbook_combo.setCurrentIndex(0)
        # 更新熟练度概览数据
        self.updateProficiencyOverview()
    
    def refreshPreviewWordbookList(self):
        """刷新单词本列表"""
        self.preview_wordbook_combo.clear()
        try:
            wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
            for filename in os.listdir(wordbook_dir):
                if filename.endswith('.txt'):
                    self.preview_wordbook_combo.addItem(filename)
        except Exception as e:
            print(f'刷新单词本列表失败: {str(e)}')
    
    def onWordbookChanged(self, wordbook_name):
        """单词本选择变化时的处理"""
        self.loadWords(wordbook_name)
        self.filtered_words = self.words.copy()
        self.current_page = 1
        self.loadWordPreviewList()
    
    def searchWords(self):
        """搜索单词"""
        search_text = self.search_edit.text().lower().strip()
        if not search_text:
            self.filtered_words = self.words.copy()
        else:
            self.filtered_words = [word for word in self.words if 
                                   search_text in word['word'].lower() or 
                                   search_text in word['meaning'].lower() or
                                   search_text in word['pos'].lower()]
        self.current_page = 1
        self.loadWordPreviewList()
    
    def onPageSizeChanged(self, page_size):
        """每页显示数量变化时的处理"""
        self.page_size = int(page_size)
        self.current_page = 1
        self.loadWordPreviewList()
    
    def prevPage(self):
        """上一页"""
        if self.current_page > 1:
            self.current_page -= 1
            self.loadWordPreviewList()
    
    def nextPage(self):
        """下一页"""
        total_pages = (len(self.filtered_words) + self.page_size - 1) // self.page_size
        if self.current_page < total_pages:
            self.current_page += 1
            self.loadWordPreviewList()
    
    def loadWordPreviewList(self):
        """加载单词预览列表"""
        # 清空表格
        self.word_preview_table.setRowCount(0)
        
        if not self.filtered_words:
            self.page_info_label.setText('第 0 页，共 0 页')
            return
        
        # 计算分页信息
        total_words = len(self.filtered_words)
        total_pages = (total_words + self.page_size - 1) // self.page_size
        start_index = (self.current_page - 1) * self.page_size
        end_index = min(start_index + self.page_size, total_words)
        page_words = self.filtered_words[start_index:end_index]
        
        # 更新页码信息
        self.page_info_label.setText(f'第 {self.current_page} 页，共 {total_pages} 页')
        
        # 更新按钮状态
        self.prev_page_btn.setEnabled(self.current_page > 1)
        self.next_page_btn.setEnabled(self.current_page < total_pages)
        
        # 填充表格
        for i, word in enumerate(page_words):
            row = self.word_preview_table.rowCount()
            self.word_preview_table.insertRow(row)
            
            # 单词拼写
            word_item = QTableWidgetItem(word['word'])
            word_item.setData(Qt.UserRole, word)
            if word['word'] in self.marked_words:
                word_item.setForeground(QColor('#FFA500'))  # 黄色标记
            self.word_preview_table.setItem(row, 0, word_item)
            
            # 词性
            pos_item = QTableWidgetItem(word['pos'])
            pos_item.setTextAlignment(Qt.AlignCenter)
            self.word_preview_table.setItem(row, 1, pos_item)
            
            # 音标 (这里使用占位符，实际可以集成发音API)
            phonetic_item = QTableWidgetItem('[' + word['word'] + ']')
            phonetic_item.setTextAlignment(Qt.AlignCenter)
            self.word_preview_table.setItem(row, 2, phonetic_item)
            
            # 释义
            meaning_item = QTableWidgetItem(word['meaning'])
            self.word_preview_table.setItem(row, 3, meaning_item)
            
            # 示例句子 (这里使用占位符，实际可以扩展)
            example_item = QTableWidgetItem(f"This is a example for '{word['word']}'.")
            self.word_preview_table.setItem(row, 4, example_item)
            
            # 熟练度
            proficiency = word.get('proficiency', 0)
            proficiency_names = ['🔴 生疏', '🟠 初学', '🟡 熟悉', '🟢 熟练', '🔵 精通', '🟣 大师']
            proficiency_item = QTableWidgetItem(proficiency_names[proficiency])
            proficiency_item.setTextAlignment(Qt.AlignCenter)
            self.word_preview_table.setItem(row, 5, proficiency_item)
            
            # 操作按钮
            action_widget = QWidget()
            action_layout = QHBoxLayout()
            action_layout.setAlignment(Qt.AlignCenter)
            action_layout.setSpacing(10)
            
            # 发音按钮
            pronounce_btn = QPushButton('🔊')
            pronounce_btn.setFixedSize(30, 30)
            pronounce_btn.clicked.connect(lambda checked, w=word: self.pronounceWord(w))
            action_layout.addWidget(pronounce_btn)
            
            # 标记按钮
            mark_btn = QPushButton('⭐' if word['word'] in self.marked_words else '☆')
            mark_btn.setFixedSize(30, 30)
            mark_btn.clicked.connect(lambda checked, w=word: self.toggleMarkWord(w))
            action_layout.addWidget(mark_btn)
            
            action_widget.setLayout(action_layout)
            self.word_preview_table.setCellWidget(row, 6, action_widget)
        
        # 自动调整列宽
        for col in range(7):
            self.word_preview_table.resizeColumnToContents(col)
    
    def selectAllWords(self):
        """全选/取消全选"""
        is_all_selected = self.word_preview_table.rowCount() > 0 and all(
            self.word_preview_table.item(row, 0).isSelected() 
            for row in range(self.word_preview_table.rowCount())
        )
        
        for row in range(self.word_preview_table.rowCount()):
            self.word_preview_table.item(row, 0).setSelected(not is_all_selected)
        
        # 更新按钮文本
        self.select_all_btn.setText('取消全选' if not is_all_selected else '全选')
    
    def markSelectedWords(self):
        """标记选中的单词"""
        selected_rows = set()
        for item in self.word_preview_table.selectedItems():
            if item.column() == 0:
                selected_rows.add(item.row())
        
        for row in selected_rows:
            word_item = self.word_preview_table.item(row, 0)
            word = word_item.data(Qt.UserRole)
            self.marked_words.add(word['word'])
        
        # 更新表格显示
        self.loadWordPreviewList()
        
        QMessageBox.information(self, '成功', f'已标记 {len(selected_rows)} 个单词')
    
    def clearMarkedWords(self):
        """清除所有标记"""
        self.marked_words.clear()
        self.loadWordPreviewList()
        QMessageBox.information(self, '成功', '已清除所有标记')
    
    def pronounceCurrentWord(self):
        """播放当前默写单词的发音"""
        if hasattr(self, 'quiz_words') and self.current_word_index < len(self.quiz_words):
            current_word = self.quiz_words[self.current_word_index]
            self.pronounceWord(current_word)
            # 记录该单词使用了发音功能
            if hasattr(self, 'word_used_pronunciation'):
                self.word_used_pronunciation[current_word['word']] = True
        
    def pronounceWord(self, word):
        """发音单词"""
        try:
            import pyttsx3
            
            # 初始化语音引擎
            engine = pyttsx3.init()
            
            # 设置语速 (100-200)
            rate = engine.getProperty('rate')
            engine.setProperty('rate', 150)
            
            # 设置发音人 (英文)
            voices = engine.getProperty('voices')
            for voice in voices:
                if 'english' in voice.id.lower() or 'en' in voice.id.lower():
                    engine.setProperty('voice', voice.id)
                    break
            
            # 播放单词发音
            engine.say(word["word"])
            engine.runAndWait()
        except Exception as e:
            print(f'发音失败: {str(e)}')
            QMessageBox.warning(self, '发音失败', f'无法播放单词 "{word["word"]}" 的发音: {str(e)}')
    
    def toggleMarkWord(self, word):
        """切换单词标记状态"""
        if word['word'] in self.marked_words:
            self.marked_words.remove(word['word'])
        else:
            self.marked_words.add(word['word'])
        self.loadWordPreviewList()
    
    def updateRangePreview(self):
        """更新范围预览信息"""
        # 计算单词数量
        total_words = len(self.words)
        
        # 计算难度分布
        easy_count = sum(1 for word in self.words if len(word['word']) <= 2)
        medium_count = sum(1 for word in self.words if 3 <= len(word['word']) <= 5)
        hard_count = sum(1 for word in self.words if len(word['word']) >= 6)
        
        # 更新标签
        self.word_count_label.setText(f'单词数量: {total_words}')
        self.difficulty_dist_label.setText(f'难度分布: 简单: {easy_count}, 中等: {medium_count}, 困难: {hard_count}')
        
        # 计算预计完成时间（假设每个单词3秒）
        estimate_time = total_words * 3 // 60
        self.estimate_time_label.setText(f'预计完成时间: {estimate_time}分钟')
        
        # 更新进度条（基于单词熟练度计算掌握程度）
        if total_words > 0:
            # 统计当前单词本中熟练度较高的单词（熟练度>=3表示已掌握）
            mastered_words = sum(1 for word in self.words if word.get('proficiency', 0) >= 3)
            mastery_rate = (mastered_words / total_words) * 100
            self.range_progress.setValue(int(mastery_rate))
            self.range_progress.setFormat(f'已掌握: {int(mastery_rate)}%')
    
    def startQuizFromSelection(self):
        """从范围选择界面开始默写"""
        # 获取选择的单词本
        selected_items = self.wordbook_list.selectedItems()
        if selected_items:
            self.selected_wordbook = selected_items[0].text()
            # 重新加载单词
            self.loadWords(self.selected_wordbook)
        
        # 获取选择的范围
        range_index = self.range_btn_group.checkedId()
        range_options = ['all', 'first_half', 'second_half', 'custom']
        self.selected_range = range_options[range_index]
        
        # 获取选择的难度
        difficulty_index = self.difficulty_btn_group.checkedId()
        difficulty_options = ['all', 'easy', 'medium', 'hard']
        self.selected_difficulty = difficulty_options[difficulty_index]
        
        # 切换到默写界面并开始
        self.stacked_widget.setCurrentWidget(self.daily_quiz)
        self.startQuiz()
        
    def showOnlineRace(self):
        self.stacked_widget.setCurrentWidget(self.online_race)
        
    def showRanking(self):
        self.stacked_widget.setCurrentWidget(self.ranking)
        
    def showSettings(self):
        self.stacked_widget.setCurrentWidget(self.settings)
    
    def showWrongWords(self):
        # 显示错题本界面
        self.stacked_widget.setCurrentWidget(self.wrong_words_view)
        self.updateWrongWordsDisplay()
    
    def showRecords(self):
        # 显示默写记录界面
        self.stacked_widget.setCurrentWidget(self.records_view)
        self.updateRecordsDisplay()
    
    def createRecords(self):
        # 默写记录界面
        self.records_view = QWidget()
        layout = QVBoxLayout()
        
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        title = QLabel('默写记录')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # 记录列表区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        # 创建表格显示记录
        self.records_table = QTableWidget()
        self.records_table.setColumnCount(5)
        self.records_table.setHorizontalHeaderLabels(['日期', '总题数', '正确题数', '正确率', '用时'])
        
        # 设置表格属性
        header = self.records_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        self.records_table.setAlternatingRowColors(True)
        self.records_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        scroll_area.setWidget(self.records_table)
        layout.addWidget(scroll_area, 1)
        
        # 底部按钮
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)
        
        # 清空记录按钮
        clear_btn = QPushButton('🗑️ 清空记录')
        clear_btn.setFont(QFont('Microsoft YaHei', 14))
        clear_btn.setFixedSize(120, 40)
        clear_btn.clicked.connect(self.clearRecords)
        btn_layout.addWidget(clear_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        self.records_view.setLayout(layout)
        self.stacked_widget.addWidget(self.records_view)
    
    def updateRecordsDisplay(self):
        """更新默写记录显示"""
        try:
            from PyQt5.QtWidgets import QTableWidgetItem
            
            # 清空表格
            self.records_table.setRowCount(0)
            
            # 加载记录
            records = self.loadRecords()
            
            # 添加记录到表格
            for i, record in enumerate(records):
                self.records_table.insertRow(i)
                
                # 日期
                date_item = QTableWidgetItem(str(record.get('date', '')))
                self.records_table.setItem(i, 0, date_item)
                
                # 总题数
                total_item = QTableWidgetItem(str(record.get('total_words', '')))
                self.records_table.setItem(i, 1, total_item)
                
                # 正确题数
                correct_item = QTableWidgetItem(str(record.get('correct_words', '')))
                self.records_table.setItem(i, 2, correct_item)
                
                # 正确率
                accuracy_item = QTableWidgetItem(f"{record.get('accuracy', 0):.1f}%")
                self.records_table.setItem(i, 3, accuracy_item)
                
                # 用时
                time_item = QTableWidgetItem(str(record.get('time', '')))
                self.records_table.setItem(i, 4, time_item)
        except Exception as e:
            print(f'更新记录显示失败: {str(e)}')
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.critical(self, '错误', f'显示记录失败: {str(e)}')
    
    def loadRecords(self):
        """加载默写记录"""
        # 使用与程序同级的data目录
        records_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'quiz_records.json')
        records = []
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(records_file), exist_ok=True)
            
            if os.path.exists(records_file):
                import json
                with open(records_file, 'r', encoding='utf-8') as f:
                    data = f.read()
                    if data.strip():
                        records = json.loads(data)
        except Exception as e:
            print(f'加载记录失败: {str(e)}')
        
        return records
    
    def saveRecord(self, total_words, correct_words, total_time):
        """保存单次默写记录"""
        # 使用与程序同级的data目录
        records_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'quiz_records.json')
        records = self.loadRecords()
        
        # 创建新记录
        from datetime import datetime
        new_record = {
            'date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'total_words': total_words,
            'correct_words': correct_words,
            'accuracy': (correct_words / total_words) * 100 if total_words > 0 else 0,
            'time': total_time
        }
        
        # 添加到记录列表
        records.append(new_record)
        
        try:
            # 确保data目录存在
            os.makedirs(os.path.dirname(records_file), exist_ok=True)
            
            import json
            with open(records_file, 'w', encoding='utf-8') as f:
                json.dump(records, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f'保存记录失败: {str(e)}')
    
    def resetToFactorySettings(self):
        """恢复出厂设置，清除所有用户数据（除了单词表）"""
        reply = QMessageBox.question(self, '警告', '确定要恢复出厂设置吗？\n这将清除所有学习记录、熟练度数据和UI设置！\n单词表不会被删除。',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                # 定义要删除的数据文件，使用与程序同级的data目录
                current_dir = os.path.dirname(os.path.abspath(__file__))
                data_dir = os.path.join(current_dir, 'data')
                files_to_reset = [
                    os.path.join(data_dir, 'word_proficiency.json'),  # 单词熟练度数据
                    os.path.join(data_dir, 'wrong_words.json'),  # 错题本数据
                    os.path.join(data_dir, 'quiz_records.json'),  # 默写记录
                    os.path.join(current_dir, 'ui_layout.json')  # UI布局设置
                ]
                
                # 确保data目录存在
                os.makedirs(data_dir, exist_ok=True)
                
                # 删除或清空文件
                for file_path in files_to_reset:
                    if os.path.exists(file_path):
                        if file_path.endswith('.json'):
                            # 清空JSON文件，保留空结构
                            with open(file_path, 'w', encoding='utf-8') as f:
                                if 'word_proficiency' in file_path or 'ui_layout' in file_path:
                                    json.dump({}, f, ensure_ascii=False, indent=2)
                                else:
                                    json.dump([], f, ensure_ascii=False, indent=2)
                        else:
                            # 普通文件直接删除
                            os.remove(file_path)
                
                # 重置内存中的数据结构
                self.word_proficiency = {}
                self.all_wrong_words = []
                self.wrong_words = []
                
                # 重置单词本选择，重新加载第一个可用单词本
                self.loadFirstAvailableWordbook()
                
                # 重置UI布局
                self.loadUILayout()
                
                QMessageBox.information(self, '成功', '已恢复出厂设置！所有用户数据已清除。')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'恢复出厂设置失败: {str(e)}')
    
    def clearRecords(self):
        """清空所有默写记录"""
        from PyQt5.QtWidgets import QMessageBox
        
        reply = QMessageBox.question(self, '确认', '确定要清空所有默写记录吗？此操作不可恢复。',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                # 使用与程序同级的data目录
                records_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'quiz_records.json')
                if os.path.exists(records_file):
                    # 清空文件而不是删除，保留文件结构
                    with open(records_file, 'w', encoding='utf-8') as f:
                        json.dump([], f, ensure_ascii=False, indent=2)
                self.updateRecordsDisplay()
                QMessageBox.information(self, '成功', '已清空所有默写记录')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'清空记录失败: {str(e)}')
    
    def createWrongWords(self):
        # 错题本界面
        self.wrong_words_view = QWidget()
        layout = QVBoxLayout()
        
        # 返回主菜单按钮
        back_btn = QPushButton('🔙 返回主菜单')
        back_btn.clicked.connect(lambda: self.stacked_widget.setCurrentWidget(self.main_menu))
        layout.addWidget(back_btn, alignment=Qt.AlignLeft)
        
        # 标题
        title = QLabel('📚 错题本')
        title.setFont(QFont('Microsoft YaHei', 20, QFont.Bold))
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        
        # 错题列表区域
        # 创建滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet(f"background-color: {self.theme['wrong_words_bg']};")
        
        # 创建表格显示错题
        self.wrong_words_table = QTableWidget()
        self.wrong_words_table.setColumnCount(5)
        self.wrong_words_table.setHorizontalHeaderLabels(['📝 单词', '🔤 词性', '📖 释义', '💡 你的答案', '📅 日期'])
        
        # 设置表格属性
        header = self.wrong_words_table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Stretch)
        self.wrong_words_table.setAlternatingRowColors(True)
        self.wrong_words_table.setSelectionBehavior(QTableWidget.SelectRows)
        
        # 设置表格样式，使用错题本专用颜色
        table_stylesheet = f"""
            QTableWidget {{
                background-color: {self.theme['wrong_words_card']};
                color: {self.theme['wrong_words_text']};
                border: 2px solid {self.theme['border_color']};
                border-radius: 5px;
            }}
            QTableWidget::item {{
                padding: 8px;
            }}
            QTableWidget::header {{
                background-color: {self.theme['primary_color']};
                color: white;
                font-weight: bold;
            }}
            QTableWidget::item:selected {{
                background-color: {self.theme['primary_color']};
                color: white;
            }}
        """
        self.wrong_words_table.setStyleSheet(table_stylesheet)
        
        scroll_area.setWidget(self.wrong_words_table)
        layout.addWidget(scroll_area, 1)
        
        # 底部按钮区域
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(20)
        
        # 清空错题按钮
        clear_btn = QPushButton('🗑️ 清空错题')
        clear_btn.setFont(QFont('Microsoft YaHei', 14))
        clear_btn.setFixedSize(120, 40)
        clear_btn.clicked.connect(self.clearWrongWords)
        btn_layout.addWidget(clear_btn)
        
        # 重新练习按钮
        practice_btn = QPushButton('🔁 重新练习')
        practice_btn.setFont(QFont('Microsoft YaHei', 14))
        practice_btn.setFixedSize(120, 40)
        practice_btn.clicked.connect(self.practiceWrongWords)
        btn_layout.addWidget(practice_btn)
        
        btn_layout.addStretch()
        layout.addLayout(btn_layout)
        
        self.wrong_words_view.setLayout(layout)
        self.stacked_widget.addWidget(self.wrong_words_view)
    
    def updateWrongWordsDisplay(self):
        """更新错题本显示"""
        try:
            # 确保QTableWidgetItem可用
            from PyQt5.QtWidgets import QTableWidgetItem
            
            # 清空表格
            self.wrong_words_table.setRowCount(0)
            
            # 添加错题到表格
            for i, wrong_word in enumerate(self.all_wrong_words):
                self.wrong_words_table.insertRow(i)
                
                # 单词
                word_item = QTableWidgetItem(str(wrong_word.get('word', '')))
                self.wrong_words_table.setItem(i, 0, word_item)
                
                # 词性
                pos_item = QTableWidgetItem(str(wrong_word.get('pos', '')))
                self.wrong_words_table.setItem(i, 1, pos_item)
                
                # 释义
                meaning_item = QTableWidgetItem(str(wrong_word.get('meaning', '')))
                self.wrong_words_table.setItem(i, 2, meaning_item)
                
                # 你的答案
                user_answer_item = QTableWidgetItem(str(wrong_word.get('user_answer', '')))
                self.wrong_words_table.setItem(i, 3, user_answer_item)
                
                # 日期
                timestamp_item = QTableWidgetItem(str(wrong_word.get('timestamp', '')))
                self.wrong_words_table.setItem(i, 4, timestamp_item)
        except Exception as e:
            print(f"更新错题显示失败: {str(e)}")
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.critical(self, '错误', f'显示错题失败: {str(e)}')
    
    def clearWrongWords(self):
        """清空所有错题"""
        from PyQt5.QtWidgets import QMessageBox
        
        reply = QMessageBox.question(self, '确认', '确定要清空所有错题吗？此操作不可恢复。',
                                     QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        
        if reply == QMessageBox.Yes:
            try:
                wrong_words_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wrong_words.json')
                if os.path.exists(wrong_words_file):
                    os.remove(wrong_words_file)
                self.all_wrong_words = []
                self.updateWrongWordsDisplay()
                QMessageBox.information(self, '成功', '已清空所有错题')
            except Exception as e:
                QMessageBox.critical(self, '错误', f'清空错题失败: {str(e)}')
    
    def practiceWrongWords(self):
        """重新练习错题"""
        if not self.all_wrong_words:
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.information(self, '提示', '错题本为空，无法练习')
            return
        
        # 使用错题作为当前练习的单词
        self.quiz_words = []
        for wrong_word in self.all_wrong_words:
            self.quiz_words.append({
                'word': wrong_word['word'],
                'pos': wrong_word['pos'],
                'meaning': wrong_word['meaning']
            })
        
        # 随机打乱顺序
        import random
        random.shuffle(self.quiz_words)
        
        # 重置练习状态
        self.current_word_index = 0
        self.score = 0
        self.answered_count = 0
        self.wrong_words = []
        
        # 切换到日常默写界面开始练习
        self.stacked_widget.setCurrentWidget(self.daily_quiz)
        self.updateQuizDisplay()
        
    def loadWords(self, wordbook_name=None):
        # 如果没有指定单词本，使用当前选中的单词本
        if wordbook_name is None:
            wordbook_name = self.selected_wordbook
        
        # 从data目录加载指定单词表
        self.words = []
        
        try:
            # 检查单词本名称是否为空
            if not wordbook_name:
                raise Exception('未选择单词本')
            
            # 从data目录加载指定单词表
            word_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world', wordbook_name)
            import re
            # 使用兼容性读取方式，尝试多种编码
            encodings = ['utf-8', 'gbk', 'gb2312', 'cp936']
            lines = []
            
            # 确保data/world目录存在
            os.makedirs(os.path.dirname(word_file_path), exist_ok=True)
            
            # 检查文件是否存在
            if not os.path.exists(word_file_path):
                raise Exception(f'单词本文件不存在: {wordbook_name}')
            
            for encoding in encodings:
                try:
                    with open(word_file_path, 'r', encoding=encoding) as f:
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
                    # 5. 词组 释义（如：make a proposal 提出建议）
                    
                    # 第一步：处理包含→的格式
                    if '→' in line:
                        # 格式1：序号→单词 词性 释义
                        parts = line.split('→', 1)
                        if len(parts) == 2:
                            word_info = parts[1].strip()
                    # 第二步：处理纯空格分隔且有数字开头的格式（序号 单词 词性 释义）
                    elif line[0].isdigit():
                        # 格式2：序号 单词 词性 释义
                        # 用空格分割，跳过序号
                        parts = line.split(' ', 1)
                        if len(parts) == 2:
                            word_info = parts[1].strip()
                    # 第三步：其他情况直接作为单词信息
                    
                    # 解析单词信息，支持词组处理
                    # 关键改进：利用中文无空格的特性，最后一个token始终是中文释义
                    # 支持带音标的单词格式，如：heritage /ˈherɪtɪdʒ/ n 遗产
                    # 按空格分割成tokens
                    tokens = word_info.split()
                    if len(tokens) < 2:
                        # 至少需要单词/词组和释义
                        continue
                    
                    # 中文释义始终是最后一个token
                    meaning = tokens[-1]
                    
                    # 初始化变量
                    word = ""
                    pos = ""
                    
                    # 处理tokens，跳过音标
                    filtered_tokens = []
                    for token in tokens[:-1]:  # 排除最后一个token（释义）
                        # 检查是否是音标（以/或ˈ开头，以/结尾）
                        if (token.startswith('/') and token.endswith('/')) or (token.startswith('ˈ') and token.endswith('/')):
                            continue  # 跳过音标
                        filtered_tokens.append(token)
                    
                    if not filtered_tokens:
                        continue  # 没有有效tokens，跳过
                    
                    if len(filtered_tokens) > 1:
                        # 检查倒数第一个有效token是否为词性
                        possible_pos = filtered_tokens[-1]
                        # 词性特征：匹配常见词性标记，支持所有/分隔的复合词性
                        if re.match(r'^(n|v|adj|adv|prep|conj|pron|det|num|int|art|modal|aux|(?:n|v|adj|adv|prep|conj|pron|det|num|int|art|modal|aux)/(?:n|v|adj|adv|prep|conj|pron|det|num|int|art|modal|aux))$', possible_pos):
                            # 有词性，单词/词组是前面所有filtered_tokens
                            pos = possible_pos
                            word = ' '.join(filtered_tokens[:-1]).strip()
                        else:
                            # 没有词性，单词/词组是所有filtered_tokens
                            word = ' '.join(filtered_tokens).strip()
                    else:
                        # 只有一个有效token：单词/词组
                        word = filtered_tokens[0].strip()
                    
                    # 确保所有字段都有效
                    if word and meaning:
                        # 获取单词熟练度，如果不存在则默认为0
                        proficiency = self.word_proficiency.get(word, 0)
                        self.words.append({
                            'word': word,
                            'pos': pos,
                            'meaning': meaning,
                            'proficiency': proficiency
                        })
            
            print(f'成功加载 {len(self.words)} 个单词（单词本：{wordbook_name}）')
        except Exception as e:
            QMessageBox.critical(self, '错误', f'加载单词表失败：{str(e)}')
            self.words = []
    
    def loadFirstAvailableWordbook(self):
        """从目录中读取第一个可用的单词本"""
        wordbook_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'world')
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
            else:
                # 如果没有可用的单词本，显示警告
                QMessageBox.warning(self, '警告', '未找到任何单词本文件，请先导入单词本')
                self.words = []
        except Exception as e:
            print(f'加载单词本失败: {str(e)}')
            QMessageBox.critical(self, '错误', f'加载单词本失败: {str(e)}')
            self.words = []
    
    def eventFilter(self, obj, event):
        from PyQt5.QtCore import QEvent
        # 只处理answer_input的事件
        if obj == self.answer_input:
            # 1. 完全忽略所有输入法相关事件
            if event.type() in [QEvent.InputMethodQuery, QEvent.InputMethod]:
                return True
            
            # 2. 完全忽略鼠标事件，确保只接受键盘输入
            if event.type() in [QEvent.MouseButtonPress, QEvent.MouseButtonRelease, QEvent.MouseMove, QEvent.MouseButtonDblClick]:
                return False
            
            # 3. 完全忽略拖放事件
            if event.type() in [QEvent.DragEnter, QEvent.DragMove, QEvent.DragLeave, QEvent.Drop]:
                return True
            
            # 4. 处理键盘按下事件 - 采用模拟点击的方式逐个字母输入
            if event.type() == QEvent.KeyPress:
                key = event.key()
                
                # 直接处理字母键（只允许英文，绕过输入法，模拟点击方式输入）
                if key >= Qt.Key_A and key <= Qt.Key_Z:
                    # 获取当前文本和光标位置
                    current_text = self.answer_input.text()
                    cursor_pos = self.answer_input.cursorPosition()
                    
                    # 获取按下的字母（自动转换为小写，模拟点击输入）
                    letter = chr(key).lower()
                    
                    # 模拟点击方式：直接修改文本，不通过任何中间层
                    # 完全模拟物理键盘输入，每个字母都是独立的"点击"操作
                    new_text = current_text[:cursor_pos] + letter + current_text[cursor_pos:]
                    
                    # 清空输入框，模拟删除原有内容
                    self.answer_input.clear()
                    # 逐个字母重新输入，模拟点击效果
                    for i, char in enumerate(new_text):
                        # 延迟极短时间，模拟真实输入速度
                        import time
                        time.sleep(0.001)
                        # 设置完整文本，模拟点击输入效果
                        self.answer_input.setText(new_text[:i+1])
                        # 强制更新UI，确保每个字母都能被看到
                        self.answer_input.repaint()
                    
                    # 更新光标位置到末尾
                    self.answer_input.setCursorPosition(len(new_text))
                    
                    # 阻止事件继续传播，确保完全控制输入过程
                    return True
                
                # 处理退格键 - 模拟点击删除
                elif key == Qt.Key_Backspace:
                    current_text = self.answer_input.text()
                    cursor_pos = self.answer_input.cursorPosition()
                    
                    if cursor_pos > 0:
                        # 计算新文本
                        new_text = current_text[:cursor_pos-1] + current_text[cursor_pos:]
                        
                        # 模拟点击删除：清空并重新输入
                        self.answer_input.clear()
                        import time
                        for i, char in enumerate(new_text):
                            time.sleep(0.001)
                            self.answer_input.setText(new_text[:i+1])
                            self.answer_input.repaint()
                        
                        # 更新光标位置
                        self.answer_input.setCursorPosition(len(new_text))
                    
                    return True
                
                # 处理删除键 - 模拟点击删除
                elif key == Qt.Key_Delete:
                    current_text = self.answer_input.text()
                    cursor_pos = self.answer_input.cursorPosition()
                    
                    if cursor_pos < len(current_text):
                        # 计算新文本
                        new_text = current_text[:cursor_pos] + current_text[cursor_pos+1:]
                        
                        # 模拟点击删除：清空并重新输入
                        self.answer_input.clear()
                        import time
                        for i, char in enumerate(new_text):
                            time.sleep(0.001)
                            self.answer_input.setText(new_text[:i+1])
                            self.answer_input.repaint()
                        
                        # 更新光标位置
                        self.answer_input.setCursorPosition(len(new_text))
                    
                    return True
                
                # 处理回车键 - 允许事件传播，同时调用检查答案方法
                elif key == Qt.Key_Return or key == Qt.Key_Enter:
                    # 调用检查答案方法
                    self.checkAnswer()
                    return False  # 允许事件继续传播，确保returnPressed信号也能被触发
                
                # 处理空格键 - 模拟点击输入
                elif key == Qt.Key_Space:
                    # 获取当前文本和光标位置
                    current_text = self.answer_input.text()
                    cursor_pos = self.answer_input.cursorPosition()
                    
                    # 计算新文本
                    new_text = current_text[:cursor_pos] + ' ' + current_text[cursor_pos:]
                    
                    # 模拟点击输入：清空并重新输入
                    self.answer_input.clear()
                    import time
                    for i, char in enumerate(new_text):
                        time.sleep(0.001)
                        self.answer_input.setText(new_text[:i+1])
                        self.answer_input.repaint()
                    
                    # 更新光标位置
                    self.answer_input.setCursorPosition(len(new_text))
                    
                    return True
                
                # 处理上方向键 - 开发者通道功能：按一次拼写正确单词的一个字母（模拟点击方式）
                elif key == Qt.Key_Up:
                    # 检查开发者通道是否开启（从app_settings中读取）
                    if self.app_settings.get('dev_channel', False):
                        # 获取当前单词的正确拼写 - 使用正确的方式获取当前单词
                        if hasattr(self, 'quiz_words') and hasattr(self, 'current_word_index'):
                            # 检查当前索引是否有效
                            if 0 <= self.current_word_index < len(self.quiz_words):
                                # 获取当前单词
                                current_word = self.quiz_words[self.current_word_index]
                                correct_word = current_word.get('word', '').lower()
                                # 获取当前输入的文本
                                current_text = self.answer_input.text().lower()
                                
                                # 如果当前输入小于正确单词长度，添加下一个字母
                                if len(current_text) < len(correct_word):
                                    next_char = correct_word[len(current_text)]
                                    new_text = current_text + next_char
                                    
                                    # 模拟点击输入：清空并重新输入
                                    self.answer_input.clear()
                                    import time
                                    for i, char in enumerate(new_text):
                                        time.sleep(0.001)
                                        self.answer_input.setText(new_text[:i+1])
                                        self.answer_input.repaint()
                                    
                                    # 更新光标位置到末尾
                                    self.answer_input.setCursorPosition(len(new_text))
                    
                    return True
                
                # 处理Tab键 - 切换焦点，不输入内容
                elif key == Qt.Key_Tab:
                    return False
                
                # 阻止其他所有按键，确保只接受允许的键
                else:
                    return True
        
        # 其他事件正常处理
        return super().eventFilter(obj, event)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setStyle(QStyleFactory.create('Fusion'))
    window = WordQuizApp()
    window.show()
    sys.exit(app.exec_())