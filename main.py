#!/usr/bin/env python3
"""
Gmail Exporter - Точка входа
============================
Главный модуль приложения
"""

import sys
from datetime import datetime
from tqdm import tqdm

from gmail_exporter import VERSION
from gmail_exporter.cli import parse_arguments
from gmail_exporter.config import (
    load_config, parse_sender_emails, parse_my_email,
    parse_date_range, parse_keywords,
    EXPORT_DIR, ATTACHMENTS_DIR
)
from gmail_exporter.utils import setup_logging, format_duration
from gmail_exporter.auth import authenticate
from gmail_exporter.gmail_api import (
    fetch_threads_list, get_thread_full, get_message_date
)
from gmail_exporter.formatter import format_thread_txt, format_thread_json
from gmail_exporter.statistics import calculate_statistics, print_statistics
from gmail_exporter.exporter import (
    split_text_by_limit, export_to_txt, export_to_json, export_to_csv
)


def main():
    """Главная функция приложения."""
    start_time = datetime.now()
    
    # Парсим аргументы
    args = parse_arguments()
    
    # Настраиваем логирование
    logger = setup_logging(args.verbose, args.log_file)
    
    logger.info("=" * 50)
    logger.info(f"🚀 Gmail Exporter v{VERSION}")
    logger.info("=" * 50)
    
    # Загружаем конфигурацию
    config = load_config(args.config)
    
    # Применяем аргументы
    sender_emails = parse_sender_emails(config)
    my_email = parse_my_email(config)
    max_results = args.max_results or int(config.get('max_results', '1000'))
    
    # Диапазон дат
    date_from, date_to = parse_date_range(config)
    if args.date_from or args.date_to:
        def parse_cli_date(date_str):
            if not date_str:
                return None
            for fmt in ['%Y-%m-%d', '%d.%m.%Y']:
                try:
                    from datetime import datetime as dt
                    return dt.strptime(date_str, fmt).strftime('%Y/%m/%d')
                except ValueError:
                    continue
            return None
        
        date_from = parse_cli_date(args.date_from) or date_from
        date_to = parse_cli_date(args.date_to) or date_to
    
    # Ключевые слова
    keywords = parse_keywords(config)
    if args.keywords:
        keywords = [kw.strip().lower() for kw in args.keywords.split(',') if kw.strip()]
    
    # Формат экспорта
    export_format = args.format or config.get('export_format', 'txt')
    formats = [f.strip().lower() for f in export_format.split(',')]
    
    # Проверки
    if not sender_emails:
        logger.error("❌ Не указаны email собеседников в config.ini")
        return
    
    if not my_email:
        logger.error("❌ Не указан ваш email в config.ini (параметр my_email)")
        return
    
    # Выводим настройки
    logger.info(f"📧 Собеседники: {', '.join(sender_emails)}")
    logger.info(f"📤 Ваш email: {my_email}")
    logger.info(f"📊 Макс. результатов: {max_results}")
    
    if date_from or date_to:
        logger.info(f"📅 Период: {date_from or 'начала'} - {date_to or 'сейчас'}")
    if keywords:
        logger.info(f"🔍 Ключевые слова: {', '.join(keywords)}")
    if args.dry_run:
        logger.info("⚠️ Режим DRY-RUN (без скачивания)")
    if args.stats_only:
        logger.info("📊 Режим STATS-ONLY (только статистика)")
    
    logger.info(f"💾 Формат: {', '.join(formats)}")
    logger.info("")
    
    # Создаём папки
    EXPORT_DIR.mkdir(exist_ok=True)
    ATTACHMENTS_DIR.mkdir(exist_ok=True)
    logger.info(f"📁 Папка экспорта: {EXPORT_DIR}")
    
    # Авторизация
    logger.info("🔐 Авторизация в Gmail...")
    creds = authenticate(logger)
    
    if not creds:
        logger.error("❌ Авторизация не удалась")
        return
    
    logger.info("✅ Авторизация успешна\n")
    
    # Создаём сервис Gmail
    try:
        from googleapiclient.discovery import build
        service = build('gmail', 'v1', credentials=creds)
    except Exception as e:
        logger.error(f"❌ Ошибка создания сервиса: {e}")
        return
    
    # Получаем thread'ы
    logger.info("🔍 Поиск цепочек переписки...")
    thread_ids = fetch_threads_list(
        service, sender_emails, my_email, max_results,
        date_from, date_to, logger
    )
    
    if not thread_ids:
        logger.info("📭 Цепочки не найдены")
        return
    
    # Загружаем thread'ы
    logger.info(f"📥 Загрузка {len(thread_ids)} цепочек...")
    threads_data = []
    
    for thread_id in tqdm(thread_ids, desc="📥 Загрузка", unit="шт", ncols=80):
        thread = get_thread_full(service, thread_id)
        if thread:
            threads_data.append(thread)
    
    # Сортировка по дате
    logger.info("📅 Сортировка по дате...")
    threads_data.sort(
        key=lambda t: get_message_date(t.get('messages', [{}])[0]) 
        if t.get('messages') else datetime.min
    )
    
    # Статистика
    stats = {
        'threads': 0,
        'total_messages': 0,
        'incoming_messages': 0,
        'outgoing_messages': 0,
        'total_chars': 0,
        'total_attachments': 0,
        'attachments_downloaded': 0,
        'attachments_skipped': 0,
        'total_size': 0,
        'senders': set(),
        'attachment_types': set(),
    }
    
    # Обработка
    all_text = ""
    threads_json = []
    
    pbar = tqdm(threads_data, desc="📨 Обработка", unit="шт", ncols=100)
    
    for thread_data in pbar:
        stats['threads'] += 1
        
        # TXT
        if 'txt' in formats or not args.format:
            formatted = format_thread_txt(
                thread_data, service, my_email, keywords,
                args.dry_run, stats, logger
            )
            if formatted:
                all_text += formatted
        
        # JSON
        if 'json' in formats:
            thread_json = format_thread_json(
                thread_data, service, my_email, keywords, logger
            )
            if thread_json:
                threads_json.append(thread_json)
        
        pbar.set_postfix({
            'сообщ.': stats['total_messages'],
            'влож.': stats['attachments_downloaded']
        })
    
    pbar.close()
    
    # Статистика
    stats_dict = calculate_statistics(stats, threads_data, my_email, logger)
    print_statistics(stats_dict, logger)
    
    if args.stats_only:
        duration = (datetime.now() - start_time).total_seconds()
        logger.info(f"\n⏱️ Время выполнения: {format_duration(duration)}")
        return
    
    # Экспорт файлов
    files_created = 0
    
    if 'txt' in formats or not args.format:
        parts = split_text_by_limit(all_text)
        files_created = export_to_txt(parts, logger)
    
    if 'json' in formats:
        export_to_json(threads_json, logger)
    
    if 'csv' in formats:
        export_to_csv(threads_json, logger)
    
    # Итоги
    duration = (datetime.now() - start_time).total_seconds()
    
    logger.info("")
    logger.info("=" * 50)
    logger.info("✅ Экспорт завершён!")
    logger.info(f"📄 Создано файлов: {files_created}")
    logger.info(f"💬 Цепочек: {stats['threads']}")
    logger.info(f"📊 Сообщений: {stats['total_messages']}")
    logger.info(f"📎 Вложений: {stats['attachments_downloaded']} скачано")
    logger.info(f"📁 Расположение: {EXPORT_DIR}")
    logger.info(f"⏱️ Время выполнения: {format_duration(duration)}")
    logger.info("=" * 50)


if __name__ == '__main__':
    main()
