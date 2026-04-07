#!/usr/bin/env python3
"""
Gmail Exporter - CLI
====================
Аргументы командной строки
"""

import argparse

from .constants import VERSION


def parse_arguments() -> argparse.Namespace:
    """
    Парсит аргументы командной строки.
    
    Returns:
        Namespace с аргументами
    """
    parser = argparse.ArgumentParser(
        description='📧 Gmail Exporter - Экспорт переписки из Gmail',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  %(prog)s                              # Запуск с настройками из config.ini
  %(prog)s --dry-run                    # Тестовый запуск без скачивания
  %(prog)s --format json                # Экспорт только в JSON
  %(prog)s --format txt,json,csv        # Экспорт в несколько форматов
  %(prog)s --date-from 2024-01-01       # С определённой даты
  %(prog)s --keywords "важно,срочно"    # Поиск по ключевым словам
  %(prog)s --verbose                    # Подробный вывод
  %(prog)s --stats-only                 # Только статистика без экспорта
        """
    )
    
    # Конфигурация
    parser.add_argument(
        '-c', '--config',
        type=str,
        default=None,
        help='Путь к файлу конфигурации (по умолчанию: config.ini)'
    )
    
    # Формат экспорта
    parser.add_argument(
        '-f', '--format',
        type=str,
        default=None,
        help='Формат экспорта: txt, json, csv (можно несколько через запятую)'
    )
    
    # Фильтрация по датам
    parser.add_argument(
        '--date-from',
        type=str,
        default=None,
        help='Начальная дата (YYYY-MM-DD или DD.MM.YYYY)'
    )
    
    parser.add_argument(
        '--date-to',
        type=str,
        default=None,
        help='Конечная дата (YYYY-MM-DD или DD.MM.YYYY)'
    )
    
    # Ключевые слова
    parser.add_argument(
        '-k', '--keywords',
        type=str,
        default=None,
        help='Ключевые слова для поиска (через запятую)'
    )
    
    # Режимы работы
    parser.add_argument(
        '--dry-run',
        action='store_true',
        help='Тестовый запуск без скачивания вложений'
    )
    
    parser.add_argument(
        '--stats-only',
        action='store_true',
        help='Вывести только статистику без создания файлов'
    )
    
    # Вывод
    parser.add_argument(
        '-v', '--verbose',
        action='store_true',
        help='Подробный вывод в консоль'
    )
    
    parser.add_argument(
        '-l', '--log-file',
        type=str,
        default=None,
        help='Путь к файлу лога'
    )
    
    # Лимиты
    parser.add_argument(
        '--max-results',
        type=int,
        default=None,
        help='Максимальное количество цепочек для обработки'
    )
    
    # Версия
    parser.add_argument(
        '--version',
        action='version',
        version=f'%(prog)s v{VERSION}'
    )
    
    return parser.parse_args()
