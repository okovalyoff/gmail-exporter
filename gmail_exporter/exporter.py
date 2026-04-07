#!/usr/bin/env python3
"""
Gmail Exporter - Экспорт
========================
Экспорт данных в файлы: TXT, JSON, CSV
"""

import json
import csv
import logging
from datetime import datetime
from typing import List

from .config import EXPORT_DIR
from .constants import TELEGRAM_MAX_LENGTH


def split_text_by_limit(text: str, max_length: int = TELEGRAM_MAX_LENGTH) -> List[str]:
    """
    Разбивает текст на части по лимиту символов.
    
    Args:
        text: Исходный текст
        max_length: Максимальная длина части
    
    Returns:
        Список частей текста
    """
    if len(text) <= max_length:
        return [text]
    
    parts = []
    current_part = ""
    
    thread_marker = "═" * 50
    msg_marker = "─" * 30
    
    threads = text.split(thread_marker + "\n")
    
    for thread in threads:
        if not thread.strip():
            continue
        
        full_thread = thread_marker + "\n" + thread
        
        if len(current_part) + len(full_thread) + 1 <= max_length:
            current_part += full_thread if not current_part else "\n" + full_thread
        else:
            if current_part:
                parts.append(current_part)
            
            if len(full_thread) > max_length:
                messages = full_thread.split(msg_marker + "\n")
                temp_part = ""
                
                for msg in messages:
                    if not msg.strip():
                        continue
                    
                    full_msg = msg_marker + "\n" + msg if temp_part else msg
                    
                    if len(temp_part) + len(full_msg) + 1 <= max_length:
                        temp_part += "\n" + full_msg if temp_part else full_msg
                    else:
                        if temp_part:
                            parts.append(temp_part)
                        temp_part = full_msg
                
                current_part = temp_part
            else:
                current_part = full_thread
    
    if current_part:
        parts.append(current_part)
    
    return parts


def export_to_txt(parts: List[str], logger: logging.Logger) -> int:
    """
    Сохраняет части текста в TXT файлы.
    
    Args:
        parts: Список частей текста
        logger: Логгер
    
    Returns:
        Количество созданных файлов
    """
    # Удаляем старые файлы
    for old_file in EXPORT_DIR.glob('part*.txt'):
        old_file.unlink()
    
    # Создаём новые
    for i, part in enumerate(parts, 1):
        filename = f"part{i:03d}.txt"
        filepath = EXPORT_DIR / filename
        
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(part)
    
    logger.info(f"Создано TXT файлов: {len(parts)}")
    return len(parts)


def export_to_json(threads_json: List[dict], logger: logging.Logger) -> str:
    """
    Сохраняет данные в JSON файл.
    
    Args:
        threads_json: Список thread'ов в JSON формате
        logger: Логгер
    
    Returns:
        Путь к файлу
    """
    filepath = EXPORT_DIR / 'export.json'
    
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump({
            'export_date': datetime.now().isoformat(),
            'threads_count': len(threads_json),
            'threads': threads_json
        }, f, ensure_ascii=False, indent=2)
    
    logger.info(f"Создан JSON файл: {filepath.name}")
    return str(filepath)


def export_to_csv(threads_json: List[dict], logger: logging.Logger) -> str:
    """
    Сохраняет данные в CSV файл.
    
    Args:
        threads_json: Список thread'ов в JSON формате
        logger: Логгер
    
    Returns:
        Путь к файлу
    """
    filepath = EXPORT_DIR / 'export.csv'
    
    with open(filepath, 'w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([
            'Thread ID', 'Message ID', 'Date', 'From Email', 'From Name',
            'To Email', 'Subject', 'Body Preview', 'Attachments Count'
        ])
        
        for thread in threads_json:
            for msg in thread.get('messages', []):
                body_preview = msg.get('body', '')[:200].replace('\n', ' ')
                writer.writerow([
                    thread.get('id', ''),
                    msg.get('id', ''),
                    msg.get('date', ''),
                    msg.get('from', {}).get('email', ''),
                    msg.get('from', {}).get('name', ''),
                    msg.get('to', {}).get('email', ''),
                    msg.get('subject', ''),
                    body_preview,
                    len(msg.get('attachments', []))
                ])
    
    logger.info(f"Создан CSV файл: {filepath.name}")
    return str(filepath)
