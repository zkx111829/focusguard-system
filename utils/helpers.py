# utils/helpers.py
import random
import json

def generate_math_question():
    """生成心算题目"""
    a = random.randint(10, 50)
    b = random.randint(5, 30)
    c = random.randint(1, 20)
    expression = f"{a} + {b} - {c}"
    answer = a + b - c
    return {'text': expression, 'answer': answer}

def generate_schulte_grid(size=3):
    """生成舒尔特方格"""
    numbers = list(range(1, size * size + 1))
    random.shuffle(numbers)
    return [numbers[i:i+size] for i in range(0, len(numbers), size)]

def calculate_score(correct_count, total_count, time_spent):
    """计算训练得分"""
    accuracy = correct_count / total_count if total_count > 0 else 0
    time_score = max(0, 100 - time_spent / 5)
    return int(accuracy * 60 + time_score * 0.4)

def format_duration(seconds):
    """格式化时长"""
    minutes = seconds // 60
    secs = seconds % 60
    return f"{minutes}分{secs}秒"