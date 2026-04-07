#!/usr/bin/env python3
"""
Gmail Exporter - Статистика
===========================
Расчёт и вывод статистики переписки
"""

import logging
from collections import Counter
from datetime import datetime
from email.utils import parseaddr
from typing import Dict, Any

from .utils import format_size
from .gmail_api import get_message_date, get_sender_email


def calculate_statistics(stats: dict, threads_data: list, 
                         my_email: str, logger: logging.Logger) -> dict:
    """
    Вычисляет детальную статистику переписки.
    
    Args:
        stats: Базовая статистика из обработки
        threads_data: Список thread'ов
        my_email: Email пользователя
        logger: Логгер
    
    Returns:
        Словарь с детальной статистикой
    """
    logger.info("Вычисление статистики...")
    
    # Счётчики
    monthly_stats = Counter()
    hourly_stats = Counter()
    sender_stats = Counter()
    sender_names = {}
    
    for thread in threads_data:
        for msg in thread.get('messages', []):
            # По датам
            dt = get_message_date(msg)
            if dt != datetime.min:
                monthly_stats[dt.strftime('%Y-%m')] += 1
                hourly_stats[dt.hour] += 1
            
            # По отправителям
            sender_email = get_sender_email(msg)
            if sender_email and sender_email != my_email.lower():
                sender_stats[sender_email] += 1
                
                # Сохраняем имя
                headers = {h['name']: h['value'] for h in msg['payload'].get('headers', [])}
                from_addr = parseaddr(headers.get('From', ''))
                if from_addr[0] and sender_email not in sender_names:
                    sender_names[sender_email] = from_addr[0]
    
    # Топ месяцев
    top_months = sorted(monthly_stats.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Пиковые часы
    peak_hours = sorted(hourly_stats.items(), key=lambda x: x[1], reverse=True)[:5]
    
    # Топ отправителей
    top_senders = []
    for email, count in sender_stats.most_common(10):
        top_senders.append({
            'email': email,
            'name': sender_names.get(email, ''),
            'messages': count
        })
    
    return {
        'basic': {
            'threads': stats['threads'],
            'total_messages': stats['total_messages'],
            'incoming_messages': stats['incoming_messages'],
            'outgoing_messages': stats['outgoing_messages'],
            'total_chars': stats['total_chars'],
            'avg_message_length': stats['total_chars'] // max(stats['total_messages'], 1),
        },
        'attachments': {
            'total': stats['total_attachments'],
            'downloaded': stats['attachments_downloaded'],
            'skipped': stats['attachments_skipped'],
            'total_size': format_size(stats['total_size']),
            'types': list(stats['attachment_types']),
        },
        'correspondents': {
            'unique_senders': len(stats['senders']),
            'top_senders': top_senders,
        },
        'activity': {
            'top_months': top_months,
            'peak_hours': peak_hours,
        }
    }


def print_statistics(stats_dict: dict, logger: logging.Logger):
    """
    Выводит статистику в консоль.
    
    Args:
        stats_dict: Словарь со статистикой
        logger: Логгер
    """
    logger.info("")
    logger.info("=" * 50)
    logger.info("📊 СТАТИСТИКА ПЕРЕПИСКИ")
    logger.info("=" * 50)
    
    # Базовая статистика
    basic = stats_dict['basic']
    logger.info(f"💬 Цепочек/писем: {basic['threads']}")
    logger.info(f"📨 Всего сообщений: {basic['total_messages']}")
    logger.info(f"   ├─ 📥 Входящих: {basic['incoming_messages']}")
    logger.info(f"   └─ 📤 Исходящих: {basic['outgoing_messages']}")
    logger.info(f"📝 Символов: {basic['total_chars']:,}")
    logger.info(f"📏 Средняя длина: {basic['avg_message_length']} символов")
    
    # Вложения
    att = stats_dict['attachments']
    logger.info(f"\n📎 Вложений: {att['total']}")
    logger.info(f"   ├─ Скачано: {att['downloaded']}")
    logger.info(f"   ├─ Пропущено: {att['skipped']}")
    logger.info(f"   ├─ Общий размер: {att['total_size']}")
    logger.info(f"   └─ Типы: {', '.join(att['types']) if att['types'] else 'нет'}")
    
    # Собеседники
    corr = stats_dict['correspondents']
    logger.info(f"\n👤 Собеседников: {corr['unique_senders']}")
    
    # Топ отправителей
    if corr['top_senders']:
        logger.info(f"\n🏆 ТОП ОТПРАВИТЕЛЕЙ:")
        for i, sender in enumerate(corr['top_senders'], 1):
            name_part = f" ({sender['name']})" if sender['name'] else ""
            logger.info(f"   {i}. {sender['email']}{name_part}")
            logger.info(f"      └─ {sender['messages']} сообщений")
    
    # Активность
    activity = stats_dict['activity']
    
    if activity['top_months']:
        logger.info(f"\n📅 Топ месяцев активности:")
        for month, count in activity['top_months']:
            logger.info(f"   • {month}: {count} сообщений")
    
    if activity['peak_hours']:
        logger.info(f"\n⏰ Пиковые часы:")
        for hour, count in activity['peak_hours']:
            logger.info(f"   • {hour:02d}:00 - {hour+1:02d}:00: {count} сообщений")
    
    logger.info("=" * 50)
