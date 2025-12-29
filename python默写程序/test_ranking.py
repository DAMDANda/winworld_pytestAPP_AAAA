import json
import os
from datetime import datetime, timedelta

# 创建测试默写记录
def create_test_records():
    # 获取data目录路径
    data_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
    os.makedirs(data_dir, exist_ok=True)
    
    records_file = os.path.join(data_dir, 'quiz_records.json')
    
    # 生成测试记录
    records = []
    base_date = datetime.now()
    
    # 生成10条测试记录
    for i in range(10):
        # 随机生成一些数据
        total_words = 20
        correct_words = 15 + (i % 5)
        accuracy = (correct_words / total_words) * 100
        time = 60 + (i * 5)
        
        # 创建记录
        record = {
            'date': (base_date - timedelta(days=i)).strftime('%Y-%m-%d %H:%M:%S'),
            'total_words': total_words,
            'correct_words': correct_words,
            'accuracy': accuracy,
            'time': time
        }
        records.append(record)
    
    # 写入文件
    with open(records_file, 'w', encoding='utf-8') as f:
        json.dump(records, f, ensure_ascii=False, indent=2)
    
    print(f"成功生成 {len(records)} 条测试记录")
    print(f"记录已保存到: {records_file}")

if __name__ == '__main__':
    create_test_records()