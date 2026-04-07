#!/usr/bin/env python3
"""
Gmail Exporter - Авторизация
============================
OAuth 2.0 авторизация в Gmail API
"""

import logging
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow

from .constants import SCOPES
from .config import CREDENTIALS_FILE, TOKEN_FILE


def authenticate(logger: logging.Logger) -> Optional[Credentials]:
    """
    Авторизуется в Gmail API используя OAuth 2.0.
    
    Args:
        logger: Логгер для вывода сообщений
    
    Returns:
        Объект Credentials или None при ошибке
    """
    creds = None
    
    # Проверяем существующий токен
    if TOKEN_FILE.exists():
        try:
            creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
            logger.debug("Загружен существующий токен")
        except Exception as e:
            logger.warning(f"Ошибка при загрузке токена: {e}")
            creds = None
    
    # Если токен отсутствует или недействителен
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                logger.info("Обновление токена...")
                creds.refresh(Request())
            except Exception as e:
                logger.warning(f"Ошибка при обновлении токена: {e}")
                creds = None
        
        if not creds:
            if not CREDENTIALS_FILE.exists():
                logger.error(f"Файл credentials.json не найден: {CREDENTIALS_FILE}")
                return None
            
            try:
                logger.info("Открытие браузера для авторизации...")
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(CREDENTIALS_FILE), SCOPES
                )
                creds = flow.run_local_server(port=0)
            except Exception as e:
                logger.error(f"Ошибка авторизации: {e}")
                return None
        
        # Сохраняем токен
        try:
            with open(TOKEN_FILE, 'w', encoding='utf-8') as token:
                token.write(creds.to_json())
            logger.info(f"Токен сохранён: {TOKEN_FILE}")
        except Exception as e:
            logger.warning(f"Не удалось сохранить токен: {e}")
    
    return creds
