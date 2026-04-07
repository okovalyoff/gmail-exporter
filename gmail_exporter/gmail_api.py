#!/usr/bin/env python3
"""
Gmail Exporter - Gmail API
==========================
Работа с Gmail API: получение сообщений, вложений
"""

import os
import re
import base64
import logging
from email.utils import parseaddr, parsedate_to_datetime
from datetime import datetime
from typing import Optional, List, Set
from pathlib import Path

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .config import ATTACHMENTS_DIR


def get_message_body(message: dict) -> str:
    """Извлекает текстовое содержимое из сообщения."""
    body = ""
    
    if 'payload' not in message:
        return body
    
    payload = message['payload']
    
    def decode_data(data: str) -> str:
        try:
            return base64.urlsafe_b64decode(data).decode('utf-8', errors='replace')
        except Exception:
            return ""
    
    def extract_from_parts(parts: list, target_mime: str) -> str:
        for part in parts:
            mime_type = part.get('mimeType', '')
            
            if mime_type == target_mime and 'data' in part.get('body', {}):
                return decode_data(part['body']['data'])
            
            if 'parts' in part:
                result = extract_from_parts(part['parts'], target_mime)
                if result:
                    return result
        return ""
    
    if 'parts' in payload:
        body = extract_from_parts(payload['parts'], 'text/plain')
        
        if not body:
            html = extract_from_parts(payload['parts'], 'text/html')
            if html:
                body = re.sub(r'<[^>]+>', '', html)
                body = re.sub(r'\s+', ' ', body).strip()
    elif 'body' in payload and 'data' in payload['body']:
        body = decode_data(payload['body']['data'])
    
    return body


def is_inline_image(part: dict) -> bool:
    """Определяет, является ли часть inline-изображением."""
    filename = part.get('filename', '')
    size = part.get('body', {}).get('size', 0)
    
    if size > 0 and size < 10240:  # < 10 КБ
        inline_patterns = [
            r'^image\d*\.(png|gif|jpg|jpeg)$',
            r'^\d+\.(png|gif|jpg|jpeg)$',
            r'^emoji\w*\.(png|gif)$',
            r'^smiley\w*\.(png|gif)$',
            r'^icon\w*\.(png|gif|jpg)$',
            r'^footer.*\.(png|gif|jpg)$',
            r'^signature.*\.(png|gif|jpg)$',
            r'^logo.*\.(png|gif|jpg)$',
        ]
        
        filename_lower = filename.lower()
        for pattern in inline_patterns:
            if re.match(pattern, filename_lower):
                return True
        
        if part.get('headers'):
            for header in part.get('headers', []):
                if header.get('name', '').lower() == 'content-id':
                    return True
                if header.get('name', '').lower() == 'content-disposition':
                    if 'inline' in header.get('value', '').lower():
                        return True
    
    return False


def get_attachments(service, message: dict, logger: logging.Logger) -> list:
    """Извлекает информацию о вложениях, игнорируя inline-изображения."""
    attachments = []
    
    if 'payload' not in message:
        return attachments
    
    def find_attachments(parts: list):
        for part in parts:
            if part.get('filename'):
                if is_inline_image(part):
                    logger.debug(f"Пропуск inline-изображения: {part['filename']}")
                    continue
                
                attachment_id = part.get('body', {}).get('attachmentId')
                if attachment_id:
                    attachments.append({
                        'filename': part['filename'],
                        'attachment_id': attachment_id,
                        'mime_type': part.get('mimeType', 'application/octet-stream'),
                        'size': part.get('body', {}).get('size', 0)
                    })
            
            if 'parts' in part:
                find_attachments(part['parts'])
    
    payload = message['payload']
    if 'parts' in payload:
        find_attachments(payload['parts'])
    elif payload.get('filename') and not is_inline_image(payload):
        attachment_id = payload.get('body', {}).get('attachmentId')
        if attachment_id:
            attachments.append({
                'filename': payload['filename'],
                'attachment_id': attachment_id,
                'mime_type': payload.get('mimeType', 'application/octet-stream'),
                'size': payload.get('body', {}).get('size', 0)
            })
    
    return attachments


def check_file_exists(filename: str) -> tuple:
    """Проверяет, существует ли файл (включая варианты с суффиксами)."""
    exact_path = ATTACHMENTS_DIR / filename
    if exact_path.exists():
        return (True, True)
    
    name, ext = os.path.splitext(filename)
    matching_files = list(ATTACHMENTS_DIR.glob(f"{name}_*{ext}"))
    if matching_files:
        return (True, False)
    
    return (False, False)


def download_attachment(service, message_id: str, attachment: dict, 
                       dry_run: bool, logger: logging.Logger) -> tuple:
    """Скачивает вложение и сохраняет в папку attachments."""
    try:
        filename = attachment['filename']
        
        # Проверяем существование
        exists, exact_match = check_file_exists(filename)
        if exists:
            logger.debug(f"Файл уже существует: {filename}")
            return (True, True, 0)
        
        if dry_run:
            logger.info(f"[DRY-RUN] Скачан бы: {filename}")
            return (True, False, 0)
        
        # Скачиваем
        attachment_data = service.users().messages().attachments().get(
            userId='me',
            messageId=message_id,
            id=attachment['attachment_id']
        ).execute()
        
        file_data = base64.urlsafe_b64decode(attachment_data['data'])
        
        # Уникальный путь
        filepath = ATTACHMENTS_DIR / filename
        counter = 1
        name, ext = os.path.splitext(filename)
        while filepath.exists():
            filepath = ATTACHMENTS_DIR / f"{name}_{counter}{ext}"
            counter += 1
        
        with open(filepath, 'wb') as f:
            f.write(file_data)
        
        logger.debug(f"Скачан: {filepath.name}")
        return (True, False, len(file_data))
        
    except Exception as e:
        logger.error(f"Ошибка скачивания {attachment['filename']}: {e}")
        return (False, False, 0)


def get_message_date(message: dict) -> datetime:
    """Извлекает дату из сообщения для сортировки."""
    headers = {h['name']: h['value'] for h in message['payload'].get('headers', [])}
    date_str = headers.get('Date', '')
    
    if date_str:
        try:
            return parsedate_to_datetime(date_str)
        except Exception:
            pass
    
    return datetime.min


def get_sender_email(message: dict) -> str:
    """Извлекает email отправителя из сообщения."""
    headers = {h['name']: h['value'] for h in message['payload'].get('headers', [])}
    from_addr = parseaddr(headers.get('From', ''))
    return from_addr[1].lower() if from_addr[1] else ''


def message_contains_keywords(message: dict, keywords: List[str], 
                              logger: logging.Logger) -> bool:
    """Проверяет, содержит ли сообщение ключевые слова."""
    if not keywords:
        return True
    
    body = get_message_body(message).lower()
    headers = {h['name']: h['value'] for h in message['payload'].get('headers', [])}
    subject = headers.get('Subject', '').lower()
    
    combined_text = f"{subject} {body}"
    
    for keyword in keywords:
        if keyword in combined_text:
            logger.debug(f"Найдено ключевое слово '{keyword}'")
            return True
    
    return False


def fetch_threads_list(service, sender_emails: List[str], my_email: str, 
                       max_results: int, date_from: Optional[str], 
                       date_to: Optional[str], logger: logging.Logger) -> Set[str]:
    """Получает список ID thread'ов с фильтрацией."""
    all_thread_ids = set()
    
    for sender_email in sender_emails:
        query_parts = [f"from:{sender_email}", f"to:{sender_email}"]
        
        for base_query in query_parts:
            query = base_query
            
            if date_from:
                query += f" after:{date_from}"
            if date_to:
                query += f" before:{date_to}"
            
            logger.debug(f"Запрос: {query}")
            page_token = None
            
            try:
                while True:
                    params = {
                        'userId': 'me',
                        'q': query,
                        'maxResults': min(500, max_results)
                    }
                    
                    if page_token:
                        params['pageToken'] = page_token
                    
                    result = service.users().threads().list(**params).execute()
                    threads = result.get('threads', [])
                    
                    for thread in threads:
                        all_thread_ids.add(thread['id'])
                    
                    page_token = result.get('nextPageToken')
                    
                    if not page_token or len(all_thread_ids) >= max_results:
                        break
                        
            except HttpError as e:
                logger.error(f"Ошибка поиска thread'ов ({query}): {e}")
                continue
    
    logger.info(f"Найдено thread'ов: {len(all_thread_ids)}")
    return all_thread_ids


def get_thread_full(service, thread_id: str) -> Optional[dict]:
    """Получает полный thread со всеми сообщениями."""
    try:
        return service.users().threads().get(
            userId='me',
            id=thread_id,
            format='full'
        ).execute()
    except HttpError:
        return None
