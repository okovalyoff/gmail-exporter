#!/usr/bin/env python3
"""
Gmail Exporter - Форматирование
===============================
Форматирование сообщений для вывода в TXT, JSON
"""

import logging
from email.utils import parseaddr
from typing import List, Dict, Any, Optional

from .utils import format_date_russian
from .gmail_api import (
    get_message_body, get_attachments, get_message_date,
    get_sender_email, message_contains_keywords, download_attachment
)


def format_message(message: dict, body: str, attachments: list, 
                   my_email: str, is_thread: bool = False) -> str:
    """Форматирует сообщение для записи в TXT файл."""
    headers = {h['name']: h['value'] for h in message['payload'].get('headers', [])}
    
    from_addr = parseaddr(headers.get('From', 'Неизвестно'))
    to_addr = parseaddr(headers.get('To', 'Неизвестно'))
    
    date_formatted = format_date_russian(headers.get('Date', ''))
    
    sender_email = from_addr[1].lower() if from_addr[1] else ''
    is_outgoing = sender_email == my_email.lower()
    
    direction = "📤" if is_outgoing else "📥"
    direction_text = "Исходящее" if is_outgoing else "Входящее"
    
    lines = []
    
    if is_thread:
        lines.append(f"{direction} {direction_text} | {date_formatted}")
        lines.append(f"От: {from_addr[1]} → Кому: {to_addr[1]}")
    else:
        lines.append(f"{direction} {direction_text.upper()} | {date_formatted}")
        lines.append(f"Тема: {headers.get('Subject', 'Без темы')}")
        lines.append(f"От: {from_addr[1]} → Кому: {to_addr[1]}")
    
    if attachments:
        lines.append(f"📎 Вложения: {', '.join(att['filename'] for att in attachments)}")
    
    lines.append("")
    lines.append(body if body else "[Без текста]")
    
    return '\n'.join(lines)


def format_thread_txt(thread_data: dict, service, my_email: str, 
                      keywords: List[str], dry_run: bool,
                      stats: dict, logger: logging.Logger) -> str:
    """Форматирует thread для TXT."""
    messages = thread_data.get('messages', [])
    
    if not messages:
        return ""
    
    messages.sort(key=get_message_date)
    
    # Фильтрация по ключевым словам
    if keywords:
        filtered_messages = []
        for msg in messages:
            if message_contains_keywords(msg, keywords, logger):
                filtered_messages.append(msg)
        messages = filtered_messages
        
        if not messages:
            return ""
    
    first_msg = messages[0]
    first_headers = {h['name']: h['value'] for h in first_msg['payload'].get('headers', [])}
    subject = first_headers.get('Subject', 'Без темы')
    
    is_thread = len(messages) > 1
    lines = []
    
    if is_thread:
        lines.append("═" * 50)
        lines.append(f"💬 ПЕРЕПИСКА: \"{subject}\" ({len(messages)} сообщ.)")
        lines.append("═" * 50)
    
    for i, message in enumerate(messages):
        body = get_message_body(message)
        attachments = get_attachments(service, message, logger)
        
        # Обновляем статистику
        stats['total_messages'] += 1
        stats['total_chars'] += len(body)
        
        sender = get_sender_email(message)
        if sender == my_email.lower():
            stats['outgoing_messages'] += 1
        else:
            stats['incoming_messages'] += 1
            stats['senders'].add(sender)
        
        # Скачиваем вложения
        for att in attachments:
            stats['total_attachments'] += 1
            stats['attachment_types'].add(att['filename'].split('.')[-1].lower())
            
            success, skipped, size = download_attachment(
                service, message['id'], att, dry_run, logger
            )
            if success:
                if skipped:
                    stats['attachments_skipped'] += 1
                else:
                    stats['attachments_downloaded'] += 1
                    stats['total_size'] += size
        
        formatted = format_message(message, body, attachments, my_email, is_thread)
        
        if is_thread and i > 0:
            lines.append("")
            lines.append("─" * 30)
        
        lines.append(formatted)
    
    lines.append("")
    return '\n'.join(lines)


def format_thread_json(thread_data: dict, service, my_email: str,
                       keywords: List[str], logger: logging.Logger) -> Optional[Dict[str, Any]]:
    """Форматирует thread для JSON."""
    from datetime import datetime
    
    messages = thread_data.get('messages', [])
    
    if not messages:
        return None
    
    messages.sort(key=get_message_date)
    
    # Фильтрация
    if keywords:
        messages = [m for m in messages if message_contains_keywords(m, keywords, logger)]
        if not messages:
            return None
    
    first_msg = messages[0]
    first_headers = {h['name']: h['value'] for h in first_msg['payload'].get('headers', [])}
    
    thread_json = {
        'id': thread_data.get('id'),
        'subject': first_headers.get('Subject', 'Без темы'),
        'messages_count': len(messages),
        'messages': []
    }
    
    for message in messages:
        headers = {h['name']: h['value'] for h in message['payload'].get('headers', [])}
        from_addr = parseaddr(headers.get('From', ''))
        to_addr = parseaddr(headers.get('To', ''))
        
        msg_date = get_message_date(message)
        
        msg_json = {
            'id': message.get('id'),
            'date': format_date_russian(headers.get('Date', '')),
            'date_iso': msg_date.isoformat() if msg_date != datetime.min else None,
            'from': {
                'email': from_addr[1],
                'name': from_addr[0]
            },
            'to': {
                'email': to_addr[1],
                'name': to_addr[0]
            },
            'subject': headers.get('Subject', ''),
            'body': get_message_body(message),
            'attachments': get_attachments(service, message, logger)
        }
        
        thread_json['messages'].append(msg_json)
    
    return thread_json
