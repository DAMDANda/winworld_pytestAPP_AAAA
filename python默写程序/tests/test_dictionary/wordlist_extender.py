#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单词表扩展器
基于现有单词表生成更完整的词典数据
"""

import os
import random

class WordListExtender:
    """单词表扩展器类"""
    
    def __init__(self, output_dir="."):
        self.output_dir = output_dir
        os.makedirs(self.output_dir, exist_ok=True)
        
        # 基础单词列表（从现有的world/1.txt文件扩展）
        self.base_words = self._load_base_words()
        
        # 常见词性
        self.common_pos = ['n', 'v', 'adj', 'adv', 'prep', 'conj', 'pron', 'num', 'art', 'interj']
        
        # 示例释义库，用于扩展单词表
        self.example_meanings = {
            'n': [
                '一种动物', '一种植物', '一种食物', '一种物品', '一个地方',
                '一种概念', '一个人', '一种情绪', '一种状态', '一种活动'
            ],
            'v': [
                '做某事', '移动', '改变', '创造', '破坏',
                '学习', '工作', '玩耍', '吃饭', '睡觉'
            ],
            'adj': [
                '形容大小', '形容颜色', '形容形状', '形容性格', '形容质量',
                '形容数量', '形容状态', '形容情感', '形容时间', '形容空间'
            ],
            'adv': [
                '描述方式', '描述程度', '描述时间', '描述地点', '描述频率',
                '描述原因', '描述结果', '描述条件', '描述让步', '描述比较'
            ]
        }
    
    def _load