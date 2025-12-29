import sys
import os
import json
import ast
import datetime
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QTextEdit, QTreeWidget, QTreeWidgetItem, QSplitter, QTabWidget,
    QGroupBox, QFormLayout, QLineEdit, QSpinBox, QComboBox, QCheckBox,
    QColorDialog, QFontComboBox, QDockWidget, QListWidget, QListWidgetItem,
    QTableWidget, QTableWidgetItem, QGridLayout, QScrollArea, QToolBox,
    QToolButton, QMenuBar, QMenu, QAction, QFileDialog, QStatusBar, QMessageBox
)
from PyQt5.QtCore import Qt, QObject, pyqtSignal, QPoint, QSize, QMimeData
from PyQt5.QtGui import QFont, QColor, QBrush, QIcon, QCursor, QPalette, QDrag, QPainter, QPen

class UIElement:
    """表示UI控件的类，包含控件的属性和布局信息"""
    def __init__(self, widget_type, properties, layout_info=None):
        self.widget_type = widget_type
        self.properties = properties
        self.layout_info = layout_info
        self.id = properties.get('objectName', f'{widget_type}_{id(self)}')
        self.position = properties.get('position', (0, 0))
        self.size = properties.get('size', (100, 30))
        self.parent_id = properties.get('parent_id', '')
        self.z_order = properties.get('z_order', 0)

class LayoutInfo:
    """表示布局的类，包含布局类型和子元素信息"""
    def __init__(self, layout_type, spacing=0, margins=(0, 0, 0, 0)):
        self.layout_type = layout_type
        self.spacing = spacing
        self.margins = margins
        self.elements = []  # 包含子控件或子布局
        self.id = f'{layout_type}_{id(self)}'

class CodeParser:
    """代码解析器，用于提取原程序中的UI构建信息"""
    def __init__(self, file_path):
        self.file_path = file_path
        self.ui_elements = []
        self.layouts = []
        self.class_name = ""
        self.create_methods = []
        self.parse_code()
    
    def parse_code(self):
        """解析Python代码，提取UI构建信息"""
        with open(self.file_path, 'r', encoding='utf-8') as f:
            code = f.read()
        
        print("=== 调试：查找类定义 ===")
        tree = ast.parse(code)
        
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                print(f"找到类: {node.name}")
                for base in node.bases:
                    if isinstance(base, ast.Attribute):
                        print(f"  基类: {base.attr}")
                    elif isinstance(base, ast.Name):
                        print(f"  基类: {base.id}")
                
                if node.name == 'WordQuizApp':
                    print(f"\n=== 调试：查找 {node.name} 中的create方法 ===")
                    for item in node.body:
                        if isinstance(item, ast.FunctionDef):
                            print(f"找到方法: {item.name}")
                            if item.name.startswith('create'):
                                self.create_methods.append(item)
                                print(f"  ✅ 添加到create_methods: {item.name}")
        
        print(f"\n=== 调试：找到 {len(self.create_methods)} 个create方法 ===")
        for method in self.create_methods:
            print(f"  - {method.name}")
    
    def extract_ui_elements(self):
        """提取UI元素信息"""
        ui_elements = []
        
        for method in self.create_methods:
            method_name = method.name
            print(f"\n=== 解析方法: {method_name} ===")
            
            # 遍历方法体，查找控件创建和布局设置
            for node in ast.walk(method):
                # 查找赋值语句中的控件或布局创建
                if isinstance(node, ast.Assign):
                    # 检查是否是函数调用赋值
                    if isinstance(node.value, ast.Call):
                        call_node = node.value
                        
                        # 获取调用的函数名称
                        widget_type = None
                        
                        if isinstance(call_node.func, ast.Name):
                            widget_type = call_node.func.id
                        elif isinstance(call_node.func, ast.Attribute):
                            widget_type = call_node.func.attr
                        
                        if widget_type:
                            # 提取控件属性
                            properties = self.extract_widget_properties(call_node)
                            
                            # 解析变量名作为控件ID
                            if len(node.targets) > 0 and isinstance(node.targets[0], ast.Name):
                                properties['objectName'] = node.targets[0].id
                            
                            if widget_type in ['QPushButton', 'QLabel', 'QLineEdit', 'QListWidget',
                                              'QTextEdit', 'QTableWidget', 'QProgressBar', 'QComboBox',
                                              'QSpinBox', 'QCheckBox', 'QGroupBox', 'QTabWidget',
                                              'QListWidget', 'QScrollArea']:
                                # 创建UI元素
                                ui_element = UIElement(widget_type, properties)
                                ui_elements.append(ui_element)
                                print(f"找到控件: {widget_type}, 属性: {properties}")
                            
                            # 检查是否是布局类型
                            elif widget_type in ['QVBoxLayout', 'QHBoxLayout', 'QGridLayout', 'QFormLayout']:
                                # 提取布局属性
                                layout_info = self.extract_layout_properties(call_node)
                                self.layouts.append(layout_info)
                                print(f"找到布局: {widget_type}, 信息: {layout_info.__dict__}")
        
        return ui_elements
    
    def extract_widget_properties(self, call_node):
        """提取控件的属性信息"""
        properties = {}
        
        # 提取控件文本（如果有）
        for arg in call_node.args:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                properties['text'] = arg.value
        
        return properties
    
    def extract_layout_properties(self, call_node):
        """提取布局的属性信息"""
        # 获取布局类型名称
        layout_type_name = ''
        if isinstance(call_node.func, ast.Name):
            layout_type_name = call_node.func.id
        elif isinstance(call_node.func, ast.Attribute):
            layout_type_name = call_node.func.attr
        else:
            layout_type_name = 'Unknown'
        
        layout_info = LayoutInfo(layout_type_name)
        return layout_info

class Command:
    """命令基类，用于封装可撤销的操作"""
    def __init__(self, description):
        self.description = description
    
    def execute(self):
        """执行命令"""
        pass
    
    def undo(self):
        """撤销命令"""
        pass
    
    def redo(self):
        """重做命令"""
        self.execute()

class PropertyChangeCommand(Command):
    """属性改变命令"""
    def __init__(self, widget, property_name, old_value, new_value):
        super().__init__(f"修改控件{widget.objectName()}的{property_name}属性")
        self.widget = widget
        self.property_name = property_name
        self.old_value = old_value
        self.new_value = new_value
    
    def execute(self):
        """执行命令，设置新值"""
        if hasattr(self.widget, f"set{self.property_name.capitalize()}"):
            setter = getattr(self.widget, f"set{self.property_name.capitalize()}")
            setter(self.new_value)
        elif hasattr(self.widget, self.property_name):
            setattr(self.widget, self.property_name, self.new_value)
    
    def undo(self):
        """撤销命令，恢复旧值"""
        if hasattr(self.widget, f"set{self.property_name.capitalize()}"):
            setter = getattr(self.widget, f"set{self.property_name.capitalize()}")
            setter(self.old_value)
        elif hasattr(self.widget, self.property_name):
            setattr(self.widget, self.property_name, self.old_value)

class WidgetMoveCommand(Command):
    """控件移动命令"""
    def __init__(self, widget, old_pos, new_pos):
        super().__init__(f"移动控件{widget.objectName()}")
        self.widget = widget
        self.old_pos = old_pos
        self.new_pos = new_pos
    
    def execute(self):
        """执行命令，移动到新位置"""
        self.widget.move(self.new_pos)
    
    def undo(self):
        """撤销命令，恢复到旧位置"""
        self.widget.move(self.old_pos)

class WidgetResizeCommand(Command):
    """控件调整大小命令"""
    def __init__(self, widget, old_geom, new_geom):
        super().__init__(f"调整控件{widget.objectName()}大小")
        self.widget = widget
        self.old_geom = old_geom
        self.new_geom = new_geom
    
    def execute(self):
        """执行命令，调整到新大小"""
        self.widget.setGeometry(self.new_geom)
    
    def undo(self):
        """撤销命令，恢复到旧大小"""
        self.widget.setGeometry(self.old_geom)

class GUIElementFactory:
    """GUI元素工厂类，用于创建各种UI控件"""
    @staticmethod
    def create_widget(widget_type, properties):
        """根据类型创建控件"""
        widget = None
        
        if widget_type == 'QPushButton':
            text = properties.get('text', 'Button')
            widget = QPushButton(text)
        elif widget_type == 'QLabel':
            text = properties.get('text', 'Label')
            widget = QLabel(text)
        elif widget_type == 'QLineEdit':
            widget = QLineEdit()
            placeholder = properties.get('placeholder', '')
            if placeholder:
                widget.setPlaceholderText(placeholder)
        elif widget_type == 'QTextEdit':
            widget = QTextEdit()
            read_only = properties.get('readOnly', False)
            widget.setReadOnly(read_only)
        elif widget_type == 'QListWidget':
            widget = QListWidget()
        elif widget_type == 'QTableWidget':
            rows = properties.get('rows', 10)
            columns = properties.get('columns', 5)
            widget = QTableWidget(rows, columns)
        elif widget_type == 'QProgressBar':
            widget = QProgressBar()
        elif widget_type == 'QComboBox':
            widget = QComboBox()
        elif widget_type == 'QSpinBox':
            widget = QSpinBox()
            min_val = properties.get('minimum', 0)
            max_val = properties.get('maximum', 100)
            widget.setRange(min_val, max_val)
        elif widget_type == 'QCheckBox':
            text = properties.get('text', 'Checkbox')
            widget = QCheckBox(text)
        elif widget_type == 'QGroupBox':
            title = properties.get('title', 'Group')
            widget = QGroupBox(title)
        elif widget_type == 'QTabWidget':
            widget = QTabWidget()
        
        if widget:
            # 设置控件属性
            if 'objectName' in properties:
                widget.setObjectName(properties['objectName'])
            if 'font' in properties:
                font = properties['font']
                widget.setFont(QFont(font.get('family', 'Arial'), font.get('pointSize', 12)))
            if 'geometry' in properties:
                geom = properties['geometry']
                widget.setGeometry(geom[0], geom[1], geom[2], geom[3])
            if 'fixedSize' in properties:
                size = properties['fixedSize']
                widget.setFixedSize(size[0], size[1])
        
        return widget
    
    @staticmethod
    def create_layout(layout_type, properties):
        """根据类型创建布局"""
        layout = None
        
        if layout_type == 'QVBoxLayout':
            layout = QVBoxLayout()
        elif layout_type == 'QHBoxLayout':
            layout = QHBoxLayout()
        elif layout_type == 'QGridLayout':
            layout = QGridLayout()
        elif layout_type == 'QFormLayout':
            layout = QFormLayout()
        
        if layout:
            # 设置布局属性
            if 'spacing' in properties:
                layout.setSpacing(properties['spacing'])
            if 'margins' in properties:
                margins = properties['margins']
                layout.setContentsMargins(margins[0], margins[1], margins[2], margins[3])
        
        return layout

class UIElementsPanel(QWidget):
    """UI元素面板，显示可用的UI控件"""
    elementSelected = pyqtSignal(str)
    
    def __init__(self):
        super().__init__()
        self.init_ui()
    
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        
        # 标题
        title = QLabel("UI控件库")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)
        
        # 创建工具盒
        self.tool_box = QToolBox()
        
        # 基础控件页
        basic_widget = QWidget()
        basic_layout = QGridLayout(basic_widget)
        
        # 按钮
        btn = QToolButton()
        btn.setText("QPushButton")
        btn.setIcon(QIcon())
        btn.setFixedSize(120, 40)
        btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        btn.clicked.connect(lambda: self.elementSelected.emit("QPushButton"))
        # 重新实现拖拽
        btn.mousePressEvent = lambda event, w=btn: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(btn, 0, 0)
        
        # 标签
        lbl = QToolButton()
        lbl.setText("QLabel")
        lbl.setIcon(QIcon())
        lbl.setFixedSize(120, 40)
        lbl.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        lbl.clicked.connect(lambda: self.elementSelected.emit("QLabel"))
        lbl.mousePressEvent = lambda event, w=lbl: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(lbl, 0, 1)
        
        # 输入框
        line = QToolButton()
        line.setText("QLineEdit")
        line.setIcon(QIcon())
        line.setFixedSize(120, 40)
        line.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        line.clicked.connect(lambda: self.elementSelected.emit("QLineEdit"))
        line.mousePressEvent = lambda event, w=line: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(line, 1, 0)
        
        # 文本编辑框
        text = QToolButton()
        text.setText("QTextEdit")
        text.setIcon(QIcon())
        text.setFixedSize(120, 40)
        text.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        text.clicked.connect(lambda: self.elementSelected.emit("QTextEdit"))
        text.mousePressEvent = lambda event, w=text: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(text, 1, 1)
        
        # 列表框
        list_w = QToolButton()
        list_w.setText("QListWidget")
        list_w.setIcon(QIcon())
        list_w.setFixedSize(120, 40)
        list_w.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        list_w.clicked.connect(lambda: self.elementSelected.emit("QListWidget"))
        list_w.mousePressEvent = lambda event, w=list_w: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(list_w, 2, 0)
        
        # 表格
        table = QToolButton()
        table.setText("QTableWidget")
        table.setIcon(QIcon())
        table.setFixedSize(120, 40)
        table.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        table.clicked.connect(lambda: self.elementSelected.emit("QTableWidget"))
        table.mousePressEvent = lambda event, w=table: self.on_tool_button_pressed(w, event)
        basic_layout.addWidget(table, 2, 1)
        
        self.tool_box.addItem(basic_widget, "基础控件")
        
        # 布局控件页
        layout_widget = QWidget()
        layout_layout = QGridLayout(layout_widget)
        
        # 垂直布局
        vbox = QToolButton()
        vbox.setText("QVBoxLayout")
        vbox.setIcon(QIcon())
        vbox.setFixedSize(120, 40)
        vbox.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        vbox.clicked.connect(lambda: self.elementSelected.emit("QVBoxLayout"))
        vbox.mousePressEvent = lambda event, w=vbox: self.on_tool_button_pressed(w, event)
        layout_layout.addWidget(vbox, 0, 0)
        
        # 水平布局
        hbox = QToolButton()
        hbox.setText("QHBoxLayout")
        hbox.setIcon(QIcon())
        hbox.setFixedSize(120, 40)
        hbox.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        hbox.clicked.connect(lambda: self.elementSelected.emit("QHBoxLayout"))
        hbox.mousePressEvent = lambda event, w=hbox: self.on_tool_button_pressed(w, event)
        layout_layout.addWidget(hbox, 0, 1)
        
        # 网格布局
        grid = QToolButton()
        grid.setText("QGridLayout")
        grid.setIcon(QIcon())
        grid.setFixedSize(120, 40)
        grid.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        grid.clicked.connect(lambda: self.elementSelected.emit("QGridLayout"))
        grid.mousePressEvent = lambda event, w=grid: self.on_tool_button_pressed(w, event)
        layout_layout.addWidget(grid, 1, 0)
        
        # 表单布局
        form = QToolButton()
        form.setText("QFormLayout")
        form.setIcon(QIcon())
        form.setFixedSize(120, 40)
        form.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        form.clicked.connect(lambda: self.elementSelected.emit("QFormLayout"))
        form.mousePressEvent = lambda event, w=form: self.on_tool_button_pressed(w, event)
        layout_layout.addWidget(form, 1, 1)
        
        self.tool_box.addItem(layout_widget, "布局控件")
        
        layout.addWidget(self.tool_box)
        layout.addStretch()
        
        self.setMinimumWidth(250)
    
    def on_tool_button_pressed(self, button, event):
        """工具按钮按下事件，开始拖拽"""
        if event.buttons() == Qt.LeftButton:
            widget_type = button.text()
            mime_data = QMimeData()
            mime_data.setText(widget_type)
            
            drag = QDrag(self)
            drag.setMimeData(mime_data)
            drag.exec_(Qt.CopyAction)

class PropertyPanel(QWidget):
    """属性面板，用于修改控件属性"""
    propertyChanged = pyqtSignal(str, str, object, object)
    
    def __init__(self):
        super().__init__()
        self.current_widget = None
        self.init_ui()
    
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        
        # 标题
        title = QLabel("属性编辑")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)
        
        # 滚动区域
        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        
        # 属性内容
        self.property_content = QWidget()
        self.property_layout = QVBoxLayout(self.property_content)
        
        scroll_area.setWidget(self.property_content)
        layout.addWidget(scroll_area)
        
        self.setMinimumWidth(280)
    
    def set_widget(self, widget):
        """设置当前选中的控件"""
        self.current_widget = widget
        self.refresh_properties()
    
    def refresh_properties(self):
        """刷新属性面板"""
        # 清空现有属性
        self.clear_properties()
        
        if not self.current_widget:
            return
        
        # 基本属性组
        basic_group = QGroupBox("基本属性")
        basic_layout = QFormLayout()
        
        # 对象名称
        self.name_edit = QLineEdit(self.current_widget.objectName())
        self.name_edit.textChanged.connect(self.on_name_changed)
        basic_layout.addRow("对象名称:", self.name_edit)
        
        # 文本
        if hasattr(self.current_widget, "text") and hasattr(self.current_widget, "setText"):
            self.text_edit = QLineEdit(self.current_widget.text())
            self.text_edit.textChanged.connect(self.on_text_changed)
            basic_layout.addRow("文本:", self.text_edit)
        
        # 尺寸
        size_group = QGroupBox("尺寸")
        size_layout = QGridLayout()
        
        # 宽度
        size_layout.addWidget(QLabel("宽度:"), 0, 0)
        self.width_spin = QSpinBox()
        self.width_spin.setRange(10, 2000)
        self.width_spin.setValue(self.current_widget.width())
        self.width_spin.valueChanged.connect(self.on_width_changed)
        size_layout.addWidget(self.width_spin, 0, 1)
        
        # 高度
        size_layout.addWidget(QLabel("高度:"), 0, 2)
        self.height_spin = QSpinBox()
        self.height_spin.setRange(10, 2000)
        self.height_spin.setValue(self.current_widget.height())
        self.height_spin.valueChanged.connect(self.on_height_changed)
        size_layout.addWidget(self.height_spin, 0, 3)
        size_group.setLayout(size_layout)
        
        # 字体组
        font_group = QGroupBox("字体")
        font_layout = QGridLayout()
        
        # 字体类型
        font_layout.addWidget(QLabel("字体:"), 0, 0)
        self.font_combo = QFontComboBox()
        self.font_combo.setCurrentFont(self.current_widget.font())
        self.font_combo.currentFontChanged.connect(self.on_font_changed)
        font_layout.addWidget(self.font_combo, 0, 1, 1, 3)
        
        # 字体大小
        font_layout.addWidget(QLabel("大小:"), 1, 0)
        self.font_size_spin = QSpinBox()
        self.font_size_spin.setRange(6, 72)
        self.font_size_spin.setValue(self.current_widget.font().pointSize())
        self.font_size_spin.valueChanged.connect(self.on_font_size_changed)
        font_layout.addWidget(self.font_size_spin, 1, 1)
        
        # 粗体
        self.bold_check = QCheckBox("粗体")
        self.bold_check.setChecked(self.current_widget.font().bold())
        self.bold_check.stateChanged.connect(self.on_font_bold_changed)
        font_layout.addWidget(self.bold_check, 1, 2)
        
        # 斜体
        self.italic_check = QCheckBox("斜体")
        self.italic_check.setChecked(self.current_widget.font().italic())
        self.italic_check.stateChanged.connect(self.on_font_italic_changed)
        font_layout.addWidget(self.italic_check, 1, 3)
        font_group.setLayout(font_layout)
        
        # 添加到主布局
        self.property_layout.addWidget(basic_group)
        self.property_layout.addWidget(size_group)
        self.property_layout.addWidget(font_group)
        self.property_layout.addStretch()
    
    def clear_properties(self):
        """清空属性面板"""
        while self.property_layout.count() > 0:
            item = self.property_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
    
    # 属性变更处理函数
    def on_name_changed(self, text):
        if self.current_widget:
            old_name = self.current_widget.objectName()
            self.current_widget.setObjectName(text)
            self.propertyChanged.emit("objectName", old_name, old_name, text)
    
    def on_text_changed(self, text):
        if self.current_widget:
            old_text = self.current_widget.text()
            self.current_widget.setText(text)
            self.propertyChanged.emit("text", self.current_widget.objectName(), old_text, text)
    
    def on_width_changed(self, value):
        if self.current_widget:
            old_width = self.current_widget.width()
            self.current_widget.setFixedWidth(value)
            self.propertyChanged.emit("width", self.current_widget.objectName(), old_width, value)
    
    def on_height_changed(self, value):
        if self.current_widget:
            old_height = self.current_widget.height()
            self.current_widget.setFixedHeight(value)
            self.propertyChanged.emit("height", self.current_widget.objectName(), old_height, value)
    
    def on_font_changed(self, font):
        if self.current_widget:
            old_font = self.current_widget.font()
            self.current_widget.setFont(font)
            self.propertyChanged.emit("font", self.current_widget.objectName(), old_font, font)
    
    def on_font_size_changed(self, size):
        if self.current_widget:
            font = self.current_widget.font()
            old_size = font.pointSize()
            font.setPointSize(size)
            self.current_widget.setFont(font)
            self.propertyChanged.emit("fontSize", self.current_widget.objectName(), old_size, size)
    
    def on_font_bold_changed(self, state):
        if self.current_widget:
            font = self.current_widget.font()
            old_bold = font.bold()
            font.setBold(state == Qt.Checked)
            self.current_widget.setFont(font)
            self.propertyChanged.emit("fontBold", self.current_widget.objectName(), old_bold, state == Qt.Checked)
    
    def on_font_italic_changed(self, state):
        if self.current_widget:
            font = self.current_widget.font()
            old_italic = font.italic()
            font.setItalic(state == Qt.Checked)
            self.current_widget.setFont(font)
            self.propertyChanged.emit("fontItalic", self.current_widget.objectName(), old_italic, state == Qt.Checked)

class ModificationHistoryPanel(QWidget):
    """修改历史面板，记录所有修改操作"""
    def __init__(self):
        super().__init__()
        self.modifications = []
        self.init_ui()
    
    def init_ui(self):
        """初始化UI"""
        layout = QVBoxLayout(self)
        
        # 标题
        title = QLabel("修改历史")
        title.setFont(QFont("Microsoft YaHei", 14, QFont.Bold))
        layout.addWidget(title)
        
        # 历史树
        self.history_tree = QTreeWidget()
        self.history_tree.setHeaderLabels(["时间", "类型", "控件", "属性", "修改前", "修改后"])
        self.history_tree.setColumnWidth(0, 150)
        self.history_tree.setColumnWidth(1, 100)
        self.history_tree.setColumnWidth(2, 120)
        self.history_tree.setColumnWidth(3, 100)
        
        layout.addWidget(self.history_tree)
        
        self.setMinimumHeight(200)
    
    def add_modification(self, mod_type, widget_id, property_name, old_value, new_value):
        """添加修改记录"""
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # 创建修改记录
        mod_record = {
            "timestamp": timestamp,
            "type": mod_type,
            "widget_id": widget_id,
            "property": property_name,
            "old_value": str(old_value),
            "new_value": str(new_value)
        }
        
        self.modifications.append(mod_record)
        
        # 添加到历史树
        item = QTreeWidgetItem([
            timestamp,
            mod_type,
            widget_id,
            property_name,
            str(old_value),
            str(new_value)
        ])
        self.history_tree.addTopLevelItem(item)
        self.history_tree.scrollToBottom()
    
    def get_modifications(self):
        """获取所有修改记录"""
        return self.modifications
    
    def clear_history(self):
        """清空历史记录"""
        self.modifications.clear()
        self.history_tree.clear()

class DesignCanvas(QWidget):
    """设计画布，用于可视化编辑UI"""
    widgetSelected = pyqtSignal(QWidget)
    widgetAdded = pyqtSignal(QWidget)
    
    def __init__(self):
        super().__init__()
        self.selected_widget = None
        self.design_layout = QVBoxLayout(self)
        self.layout_type = "QVBoxLayout"  # 当前布局类型
        self.setAcceptDrops(True)
        self.setStyleSheet("background-color: #f0f0f0;")
        self.widgets = []  # 存储所有控件
        self.resize_handle_size = 8
        self.is_resizing = False
        self.resize_direction = None
        self.drag_start_pos = QPoint()
        self.widget_start_geom = None
        self.widget_start_pos = None
        
        # 网格设置
        self.grid_visible = True
        self.grid_spacing = 20
        self.snap_to_grid = True
        
        # 撤销/重做栈
        self.undo_stack = []
        self.redo_stack = []
        self.max_stack_size = 50  # 最大栈大小
        
        # 布局切换控件
        self.layout_selector = QComboBox()
        self.layout_selector.addItems(["QVBoxLayout", "QHBoxLayout", "QGridLayout", "QFormLayout"])
        self.layout_selector.currentTextChanged.connect(self.on_layout_changed)
        self.layout_selector.setFixedWidth(150)
        
        # 网格控制控件
        self.grid_checkbox = QCheckBox("显示网格")
        self.grid_checkbox.setChecked(self.grid_visible)
        self.grid_checkbox.stateChanged.connect(self.on_grid_visible_changed)
        
        self.snap_checkbox = QCheckBox("对齐网格")
        self.snap_checkbox.setChecked(self.snap_to_grid)
        self.snap_checkbox.stateChanged.connect(self.on_snap_to_grid_changed)
        
        self.grid_spacing_spin = QSpinBox()
        self.grid_spacing_spin.setRange(10, 100)
        self.grid_spacing_spin.setValue(self.grid_spacing)
        self.grid_spacing_spin.valueChanged.connect(self.on_grid_spacing_changed)
        
        # 添加到布局中
        layout_control_widget = QWidget()
        layout_control_layout = QHBoxLayout(layout_control_widget)
        layout_control_layout.addWidget(QLabel("布局类型:"))
        layout_control_layout.addWidget(self.layout_selector)
        layout_control_layout.addWidget(QLabel("网格间距:"))
        layout_control_layout.addWidget(self.grid_spacing_spin)
        layout_control_layout.addWidget(self.grid_checkbox)
        layout_control_layout.addWidget(self.snap_checkbox)
        layout_control_layout.addStretch()
        
        self.design_layout.addWidget(layout_control_widget)
        self.design_layout.addStretch()
    
    def add_command(self, command):
        """添加命令到撤销栈"""
        # 执行命令
        command.execute()
        
        # 添加到撤销栈
        self.undo_stack.append(command)
        
        # 限制栈大小
        if len(self.undo_stack) > self.max_stack_size:
            self.undo_stack.pop(0)
        
        # 清空重做栈
        self.redo_stack.clear()
    
    def undo(self):
        """撤销操作"""
        if self.undo_stack:
            command = self.undo_stack.pop()
            command.undo()
            self.redo_stack.append(command)
            return True
        return False
    
    def redo(self):
        """重做操作"""
        if self.redo_stack:
            command = self.redo_stack.pop()
            command.redo()
            self.undo_stack.append(command)
            return True
        return False
    
    def paintEvent(self, event):
        """绘制事件，绘制网格"""
        super().paintEvent(event)
        
        if self.grid_visible:
            painter = QPainter(self)
            painter.setPen(QPen(Qt.lightGray, 0.5, Qt.DashLine))
            
            # 绘制水平网格线
            for y in range(0, self.height(), self.grid_spacing):
                painter.drawLine(0, y, self.width(), y)
            
            # 绘制垂直网格线
            for x in range(0, self.width(), self.grid_spacing):
                painter.drawLine(x, 0, x, self.height())
    
    def on_grid_visible_changed(self, state):
        """网格可见性改变事件"""
        self.grid_visible = state == Qt.Checked
        self.update()
    
    def on_snap_to_grid_changed(self, state):
        """网格对齐开关改变事件"""
        self.snap_to_grid = state == Qt.Checked
    
    def on_grid_spacing_changed(self, spacing):
        """网格间距改变事件"""
        self.grid_spacing = spacing
        self.update()
    
    def snap_to_grid_position(self, pos):
        """将位置对齐到网格"""
        if self.snap_to_grid:
            x = round(pos.x() / self.grid_spacing) * self.grid_spacing
            y = round(pos.y() / self.grid_spacing) * self.grid_spacing
            return QPoint(x, y)
        return pos
    
    def on_layout_changed(self, layout_type):
        """布局类型改变事件"""
        # 保存当前控件
        current_widgets = self.widgets.copy()
        
        # 清空当前布局
        self.clear_layout(self.design_layout)
        
        # 创建新布局
        new_layout = GUIElementFactory.create_layout(layout_type, {})
        if new_layout:
            # 替换布局
            self.design_layout = new_layout
            self.setLayout(self.design_layout)
            self.layout_type = layout_type
            
            # 重新添加控件
            for widget in current_widgets:
                self.design_layout.addWidget(widget)
    
    def clear_layout(self, layout):
        """清空布局中的所有控件"""
        if layout is not None:
            while layout.count() > 0:
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.setParent(None)
                else:
                    self.clear_layout(item.layout())
    
    def add_widget(self, widget_type, pos=None):
        """添加新控件"""
        # 创建控件
        widget = GUIElementFactory.create_widget(widget_type, {})
        if widget:
            # 设置样式
            widget.setStyleSheet("border: 1px dashed #888;")
            
            # 保存原始鼠标事件
            widget.original_mousePressEvent = widget.mousePressEvent
            widget.original_mouseMoveEvent = widget.mouseMoveEvent
            widget.original_mouseReleaseEvent = widget.mouseReleaseEvent
            
            # 重新绑定鼠标事件
            widget.mousePressEvent = lambda event, w=widget: self.on_widget_clicked(w, event)
            widget.mouseMoveEvent = lambda event, w=widget: self.on_widget_moved(w, event)
            widget.mouseReleaseEvent = lambda event, w=widget: self.on_widget_released(w, event)
            widget.leaveEvent = lambda event, w=widget: self.on_widget_leave(w, event)
            
            # 根据布局类型添加控件
            if self.layout_type == "QGridLayout":
                # 对于网格布局，计算行列位置
                row = self.design_layout.rowCount()
                col = 0
                self.design_layout.addWidget(widget, row, col)
            else:
                # 对于其他布局，直接添加
                self.design_layout.addWidget(widget)
            
            self.widgets.append(widget)
            self.widgetAdded.emit(widget)
            return widget
        return None
    
    def on_widget_clicked(self, widget, event):
        """控件点击事件"""
        # 检查是否点击在调整大小的手柄上
        self.resize_direction = self.get_resize_direction(widget, event.pos())
        if self.resize_direction:
            self.is_resizing = True
            self.widget_start_geom = widget.geometry()
            self.drag_start_pos = event.pos()
        else:
            # 更新选中状态
            self.select_widget(widget)
            self.drag_start_pos = event.pos()
            self.widget_start_pos = widget.pos()
            self.is_resizing = False
    
    def on_widget_moved(self, widget, event):
        """控件移动事件"""
        if self.is_resizing:
            # 调整大小
            self.resize_widget(widget, event)
        elif event.buttons() & Qt.LeftButton:
            # 计算移动距离
            delta = event.pos() - self.drag_start_pos
            new_x = widget.x() + delta.x()
            new_y = widget.y() + delta.y()
            
            # 网格对齐
            if self.snap_to_grid:
                new_x = round(new_x / self.grid_spacing) * self.grid_spacing
                new_y = round(new_y / self.grid_spacing) * self.grid_spacing
            
            # 更新控件位置
            widget.move(new_x, new_y)
            
            # 更新鼠标指针
            widget.setCursor(Qt.SizeAllCursor)
    
    def on_widget_released(self, widget, event):
        """控件释放事件"""
        if self.is_resizing:
            # 生成调整大小命令
            new_geom = widget.geometry()
            if new_geom != self.widget_start_geom:
                command = WidgetResizeCommand(widget, self.widget_start_geom, new_geom)
                self.add_command(command)
        else:
            # 生成移动命令
            new_pos = widget.pos()
            if new_pos != self.widget_start_pos:
                command = WidgetMoveCommand(widget, self.widget_start_pos, new_pos)
                self.add_command(command)
        
        self.is_resizing = False
        widget.setCursor(Qt.ArrowCursor)
    
    def on_widget_leave(self, widget, event):
        """鼠标离开控件事件"""
        if not self.is_resizing:
            widget.setCursor(Qt.ArrowCursor)
    
    def select_widget(self, widget):
        """选择控件"""
        # 移除之前选中控件的样式
        if self.selected_widget:
            self.selected_widget.setStyleSheet("border: 1px dashed #888;")
        
        # 设置新选中控件的样式
        self.selected_widget = widget
        widget.setStyleSheet("border: 2px solid #0078d4;")
        
        # 通知属性面板
        self.widgetSelected.emit(widget)
    
    def get_resize_direction(self, widget, pos):
        """获取调整大小的方向"""
        # 检查鼠标位置是否在调整大小的手柄上
        rect = widget.rect()
        resize_handle = self.resize_handle_size
        
        # 检查各个方向
        if pos.x() <= resize_handle and pos.y() <= resize_handle:
            return "top-left"
        elif pos.x() >= rect.width() - resize_handle and pos.y() <= resize_handle:
            return "top-right"
        elif pos.x() <= resize_handle and pos.y() >= rect.height() - resize_handle:
            return "bottom-left"
        elif pos.x() >= rect.width() - resize_handle and pos.y() >= rect.height() - resize_handle:
            return "bottom-right"
        elif pos.x() <= resize_handle:
            return "left"
        elif pos.x() >= rect.width() - resize_handle:
            return "right"
        elif pos.y() <= resize_handle:
            return "top"
        elif pos.y() >= rect.height() - resize_handle:
            return "bottom"
        
        return None
    
    def resize_widget(self, widget, event):
        """调整控件大小"""
        delta = event.pos() - self.drag_start_pos
        new_geom = self.widget_start_geom
        
        # 根据方向调整大小
        if self.resize_direction in ["bottom-right", "right", "bottom"]:
            if self.resize_direction in ["bottom-right", "right"]:
                new_width = max(50, new_geom.width() + delta.x())
                if self.snap_to_grid:
                    new_width = round(new_width / self.grid_spacing) * self.grid_spacing
                new_geom.setWidth(new_width)
            if self.resize_direction in ["bottom-right", "bottom"]:
                new_height = max(20, new_geom.height() + delta.y())
                if self.snap_to_grid:
                    new_height = round(new_height / self.grid_spacing) * self.grid_spacing
                new_geom.setHeight(new_height)
        elif self.resize_direction in ["top-left", "left", "top"]:
            if self.resize_direction in ["top-left", "left"]:
                new_width = max(50, new_geom.width() - delta.x())
                if self.snap_to_grid:
                    new_width = round(new_width / self.grid_spacing) * self.grid_spacing
                new_geom.setLeft(new_geom.right() - new_width)
            if self.resize_direction in ["top-left", "top"]:
                new_height = max(20, new_geom.height() - delta.y())
                if self.snap_to_grid:
                    new_height = round(new_height / self.grid_spacing) * self.grid_spacing
                new_geom.setTop(new_geom.bottom() - new_height)
        elif self.resize_direction == "top-right":
            new_width = max(50, new_geom.width() + delta.x())
            new_height = max(20, new_geom.height() - delta.y())
            if self.snap_to_grid:
                new_width = round(new_width / self.grid_spacing) * self.grid_spacing
                new_height = round(new_height / self.grid_spacing) * self.grid_spacing
            new_geom.setWidth(new_width)
            new_geom.setTop(new_geom.bottom() - new_height)
        elif self.resize_direction == "bottom-left":
            new_width = max(50, new_geom.width() - delta.x())
            new_height = max(20, new_geom.height() + delta.y())
            if self.snap_to_grid:
                new_width = round(new_width / self.grid_spacing) * self.grid_spacing
                new_height = round(new_height / self.grid_spacing) * self.grid_spacing
            new_geom.setLeft(new_geom.right() - new_width)
            new_geom.setHeight(new_height)
        
        # 网格对齐位置
        if self.snap_to_grid:
            new_x = round(new_geom.x() / self.grid_spacing) * self.grid_spacing
            new_y = round(new_geom.y() / self.grid_spacing) * self.grid_spacing
            new_geom.moveTo(new_x, new_y)
        
        # 更新控件位置和大小
        widget.setGeometry(new_geom)
    
    def dragEnterEvent(self, event):
        """拖拽进入事件"""
        if event.mimeData().hasText():
            event.acceptProposedAction()
    
    def dragMoveEvent(self, event):
        """拖拽移动事件"""
        if event.mimeData().hasText():
            event.acceptProposedAction()
    
    def dropEvent(self, event):
        """拖拽释放事件"""
        widget_type = event.mimeData().text()
        pos = event.pos()
        
        # 添加控件到指定位置
        self.add_widget(widget_type, pos)
        event.acceptProposedAction()

class UIEditorWindow(QMainWindow):
    """改进版QT UI可视化编辑器主窗口"""
    def __init__(self, original_file_path=None):
        super().__init__()
        self.original_file_path = original_file_path
        self.ui_elements = []
        self.parser = None
        self.is_dark_mode = False  # 主题模式
        self.init_ui()
        
        # 加载原程序（如果提供）
        if original_file_path:
            self.load_original_ui()
    
    def init_ui(self):
        """初始化UI"""
        self.setWindowTitle("改进版QT UI可视化编辑器")
        self.resize(1200, 800)
        
        # 设置全局样式
        self.setStyleSheet("""
            QMainWindow {
                background-color: #f0f0f0;
            }
            QDockWidget {
                background-color: #ffffff;
                border: 1px solid #e0e0e0;
                titlebar-close-icon: url();
                titlebar-normal-icon: url();
            }
            QDockWidget::title {
                background-color: #f5f5f5;
                padding: 5px 10px;
                border-bottom: 1px solid #e0e0e0;
                font-weight: bold;
            }
            QToolBox {
                border: 1px solid #e0e0e0;
            }
            QToolBox::tab {
                background-color: #f5f5f5;
                border: 1px solid #e0e0e0;
                padding: 5px 10px;
            }
            QToolBox::tab:selected {
                background-color: #e0e0e0;
                border-bottom: 1px solid #ffffff;
            }
            QGroupBox {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                margin-top: 6px;
                padding-top: 10px;
                background-color: #ffffff;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 5px 0 5px;
                font-weight: bold;
            }
            QToolButton {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                background-color: #ffffff;
                padding: 5px;
                margin: 2px;
            }
            QToolButton:hover {
                background-color: #f0f0f0;
                border-color: #0078d4;
            }
            QToolButton:pressed {
                background-color: #e0e0e0;
            }
            QComboBox {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                padding: 3px 5px;
                background-color: #ffffff;
            }
            QComboBox:hover {
                border-color: #0078d4;
            }
            QCheckBox {
                padding: 3px;
            }
            QCheckBox:hover {
                color: #0078d4;
            }
            QSpinBox {
                border: 1px solid #e0e0e0;
                border-radius: 4px;
                padding: 3px 5px;
                background-color: #ffffff;
            }
            QSpinBox:hover {
                border-color: #0078d4;
            }
        """)
        
        # 主布局
        self.central_widget = QWidget()
        self.central_widget.setStyleSheet("background-color: #f0f0f0;")
        main_layout = QHBoxLayout(self.central_widget)
        main_layout.setSpacing(10)
        main_layout.setContentsMargins(5, 5, 5, 5)
        
        # 左侧UI元素面板
        self.ui_elements_panel = UIElementsPanel()
        self.ui_elements_panel.setStyleSheet("background-color: #ffffff; border: 1px solid #e0e0e0; border-radius: 4px;")
        self.ui_elements_panel.elementSelected.connect(self.on_element_selected)
        main_layout.addWidget(self.ui_elements_panel, 0)
        
        # 中间设计区域
        self.design_canvas = DesignCanvas()
        self.design_canvas.setStyleSheet("background-color: #ffffff; border: 1px solid #e0e0e0; border-radius: 4px;")
        main_layout.addWidget(self.design_canvas, 1)
        
        # 右侧属性面板
        self.property_panel = PropertyPanel()
        self.property_panel.setStyleSheet("background-color: #ffffff; border: 1px solid #e0e0e0; border-radius: 4px;")
        self.property_panel.propertyChanged.connect(self.on_property_changed)
        main_layout.addWidget(self.property_panel, 0)
        
        # 连接信号
        self.design_canvas.widgetSelected.connect(self.property_panel.set_widget)
        
        # 底部修改历史面板
        self.modification_panel = ModificationHistoryPanel()
        self.modification_dock = QDockWidget("修改历史")
        self.modification_dock.setWidget(self.modification_panel)
        self.modification_dock.setMinimumHeight(200)
        self.addDockWidget(Qt.BottomDockWidgetArea, self.modification_dock)
        
        # 创建菜单栏
        self.create_menu_bar()
        
        # 创建状态栏
        self.status_bar = QStatusBar()
        self.status_bar.setStyleSheet("background-color: #f5f5f5; border-top: 1px solid #e0e0e0;")
        self.setStatusBar(self.status_bar)
        
        # 状态栏信息
        self.status_info = QLabel("就绪")
        self.status_bar.addWidget(self.status_info)
        
        self.setCentralWidget(self.central_widget)
    
    def create_menu_bar(self):
        """创建菜单栏"""
        menubar = self.menuBar()
        
        # 文件菜单
        file_menu = menubar.addMenu("文件")
        
        # 加载原程序
        load_action = QAction("加载原程序", self)
        load_action.setShortcut("Ctrl+L")
        load_action.triggered.connect(self.load_original)
        file_menu.addAction(load_action)
        
        # 导出修改方案
        export_action = QAction("导出修改方案", self)
        export_action.setShortcut("Ctrl+E")
        export_action.triggered.connect(self.export_modification_plan)
        file_menu.addAction(export_action)
        
        # 退出
        exit_action = QAction("退出", self)
        exit_action.setShortcut("Ctrl+Q")
        exit_action.triggered.connect(self.close)
        file_menu.addAction(exit_action)
        
        # 编辑菜单
        edit_menu = menubar.addMenu("编辑")
        
        # 撤销
        undo_action = QAction("撤销", self)
        undo_action.setShortcut("Ctrl+Z")
        undo_action.triggered.connect(self.on_undo)
        edit_menu.addAction(undo_action)
        
        # 重做
        redo_action = QAction("重做", self)
        redo_action.setShortcut("Ctrl+Y")
        redo_action.triggered.connect(self.on_redo)
        edit_menu.addAction(redo_action)
        
        # 清空历史
        clear_history_action = QAction("清空历史", self)
        clear_history_action.triggered.connect(self.modification_panel.clear_history)
        edit_menu.addAction(clear_history_action)
    
    def on_undo(self):
        """撤销操作"""
        if self.design_canvas.undo():
            self.status_bar.showMessage("已撤销")
        else:
            self.status_bar.showMessage("没有可撤销的操作")
    
    def on_redo(self):
        """重做操作"""
        if self.design_canvas.redo():
            self.status_bar.showMessage("已重做")
        else:
            self.status_bar.showMessage("没有可重做的操作")
        
        # 帮助菜单
        help_menu = menubar.addMenu("帮助")
        
        # 关于
        about_action = QAction("关于", self)
        help_menu.addAction(about_action)
    
    def load_original(self):
        """加载原程序"""
        file_path, _ = QFileDialog.getOpenFileName(self, "选择Python文件", ".", "Python Files (*.py)")
        if file_path:
            self.original_file_path = file_path
            self.load_original_ui()
    
    def load_original_ui(self):
        """加载原程序的UI"""
        print(f"加载原程序UI: {self.original_file_path}")
        
        # 解析原程序
        self.parser = CodeParser(self.original_file_path)
        self.ui_elements = self.parser.extract_ui_elements()
        
        # 清空设计区域
        self.clear_design_area()
        
        # 在设计区域中显示控件
        for element in self.ui_elements[:5]:  # 只显示前5个控件作为示例
            widget = GUIElementFactory.create_widget(element.widget_type, element.properties)
            if widget:
                self.design_canvas.design_layout.addWidget(widget)
                widget.setStyleSheet("border: 1px dashed #888;")
                widget.mousePressEvent = lambda event, w=widget: self.design_canvas.on_widget_clicked(w, event)
        
        # 显示加载信息
        self.status_bar.showMessage(f"已加载 {len(self.ui_elements)} 个控件和 {len(self.parser.layouts)} 个布局")
    
    def clear_design_area(self):
        """清空设计区域"""
        while self.design_canvas.design_layout.count() > 0:
            item = self.design_canvas.design_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
    
    def on_element_selected(self, element_type):
        """处理UI元素选择"""
        if element_type in ['QVBoxLayout', 'QHBoxLayout', 'QGridLayout', 'QFormLayout']:
            # 布局控件处理
            print(f"选择布局控件: {element_type}")
        else:
            # 普通控件处理
            widget = self.design_canvas.add_widget(element_type)
            if widget:
                self.status_bar.showMessage(f"已添加控件: {element_type}")
    
    def on_property_changed(self, property_name, widget_id, old_value, new_value):
        """处理属性变更"""
        self.modification_panel.add_modification("property", widget_id, property_name, old_value, new_value)
    
    def export_modification_plan(self):
        """导出修改方案"""
        if not self.original_file_path:
            QMessageBox.warning(self, "警告", "请先加载原程序")
            return
        
        # 创建导出数据
        export_data = {
            "metadata": {
                "tool_version": "2.0",
                "export_time": datetime.datetime.now().isoformat(),
                "original_file": os.path.basename(self.original_file_path),
                "original_path": self.original_file_path,
                "class_name": getattr(self.parser, 'class_name', '')
            },
            "ui_elements": [elem.__dict__ for elem in self.ui_elements],
            "layouts": [layout.__dict__ for layout in self.parser.layouts],
            "modification_history": self.modification_panel.get_modifications()
        }
        
        # 保存到文件
        export_path = os.path.splitext(self.original_file_path)[0] + "_ui_modification.json"
        with open(export_path, 'w', encoding='utf-8') as f:
            json.dump(export_data, f, ensure_ascii=False, indent=2)
        
        self.status_bar.showMessage(f"修改方案已导出到: {export_path}")

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = UIEditorWindow()
    
    if len(sys.argv) > 1:
        window.original_file_path = sys.argv[1]
        window.load_original_ui()
    
    window.show()
    sys.exit(app.exec_())
