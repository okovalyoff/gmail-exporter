#!/usr/bin/env python3
"""
Gmail Exporter - Утилиты
========================
Вспомогательные функции форматирования
"""

import logging
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Optional

from .constants import MONTHS_RU


def setup_logging(verbose: bool = False, log_file: Optional[str] = None) -> logging.Logger:
    """
    Настройка логирования.
    
    Args:
        verbose: Подробный вывод в консоль
        log_file: Путь к файлу лога
    
    Returns:
        Настроенный логгер
    """
    from .config import LOGS_DIR
    
    LOGS_DIR.mkdir(exist_ok=True)
    
    if log_file is None:
        log_file = LOGS_DIR / f"gmail_exporter_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
    
    logger = logging.getLogger('gmail_exporter')
    logger.setLevel(logging.DEBUG)
    
    # Очистка старых обработчиков
    logger.handlers.clear()
    
    # Файловый обработчик
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_formatter = logging.Formatter(
        '%(asctime)s | %(levelname)-8s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    file_handler.setFormatter(file_formatter)
    logger.addHandler(file_handler)
    
    # Консольный обработчик
    console_level = logging.DEBUG if verbose else logging.INFO
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    console_formatter = logging.Formatter('%(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger


def format_date_russian(date_str: str) -> str:
    """Форматирует дату в русском формате: '15 января 2024 г., 10:30'"""
    if not date_str:
        return "Дата неизвестна"
    
    try:
        dt = parsedate_to_datetime(date_str)
        day = dt.day
        month = MONTHS_RU.get(dt.month, str(dt.month))
        year = dt.year
        time = dt.strftime('%H:%M')
        return f"{day} {month} {year} г., {time}"
    except Exception:
        return date_str


def format_size(size_bytes: int) -> str:
    """Форматирует размер в читаемый вид."""
    if size_bytes < 1024:
        return f"{size_bytes} Б"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} КБ"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} МБ"


def format_duration(seconds: float) -> str:
    """Форматирует длительность в читаемый вид."""
    if seconds < 60:
        return f"{seconds:.1f} сек"
    elif seconds < 3600:
        minutes = int(seconds // 60)
        secs = int(seconds % 60)
        return f"{minutes} мин {secs} сек"
    else:
        hours = int(seconds // 3600)
        minutes = int((seconds % 3600) // 60)
        return f"{hours} ч {minutes} мин"
