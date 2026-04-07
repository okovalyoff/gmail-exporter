#!/usr/bin/env python3
"""
Gmail Exporter - Конфигурация
=============================
Загрузка и парсинг настроек из config.ini
"""

import re
import configparser
from pathlib import Path
from typing import Optional, List, Tuple

# Пути по умолчанию
SCRIPT_DIR = Path(__file__).parent.parent.absolute()
EXPORT_DIR = SCRIPT_DIR / 'export'
ATTACHMENTS_DIR = EXPORT_DIR / 'attachments'
LOGS_DIR = SCRIPT_DIR / 'logs'
CONFIG_FILE = SCRIPT_DIR / 'config.ini'
CREDENTIALS_FILE = SCRIPT_DIR / 'credentials.json'
TOKEN_FILE = SCRIPT_DIR / 'token.json'


def load_config(config_path: Optional[str] = None) -> dict:
    """
    Загружает конфигурацию из файла.
    
    Args:
        config_path: Путь к файлу конфигурации
    
    Returns:
        Словарь с настройками
    """
    config = configparser.ConfigParser()
    config_file = Path(config_path) if config_path else CONFIG_FILE
    
    default_config = {
        'sender_emails': '',
        'my_email': '',
        'max_results': '1000',
        'date_from': '',
        'date_to': '',
        'keywords': '',
        'export_format': 'txt',
        'include_unread_only': 'false'
    }
    
    if config_file.exists():
        config.read(config_file, encoding='utf-8')
        if 'Gmail' in config:
            default_config.update(dict(config['Gmail']))
    
    return default_config


def parse_sender_emails(config: dict) -> List[str]:
    """Парсит список email-адресов собеседников."""
    raw_emails = config.get('sender_emails', '')
    if not raw_emails:
        return []
    
    emails = []
    for part in re.split(r'[,\n]+', raw_emails):
        email = part.strip().lower()
        if email and '@' in email:
            emails.append(email)
    
    return emails


def parse_my_email(config: dict) -> str:
    """Парсит свой email из конфигурации."""
    email = config.get('my_email', '').strip().lower()
    return email if email and '@' in email else ''


def parse_date_range(config: dict) -> Tuple[Optional[str], Optional[str]]:
    """
    Парсит диапазон дат из конфигурации.
    
    Returns:
        Кортеж (date_from, date_to) в формате Gmail API (YYYY/MM/DD)
    """
    from datetime import datetime
    
    date_from = config.get('date_from', '').strip()
    date_to = config.get('date_to', '').strip()
    
    def parse_date(date_str: str) -> Optional[str]:
        if not date_str:
            return None
        for fmt in ['%Y-%m-%d', '%d.%m.%Y', '%d/%m/%Y']:
            try:
                dt = datetime.strptime(date_str, fmt)
                return dt.strftime('%Y/%m/%d')
            except ValueError:
                continue
        return None
    
    return (parse_date(date_from), parse_date(date_to))


def parse_keywords(config: dict) -> List[str]:
    """Парсит ключевые слова для поиска."""
    keywords = config.get('keywords', '').strip()
    if not keywords:
        return []
    return [kw.strip().lower() for kw in keywords.split(',') if kw.strip()]
