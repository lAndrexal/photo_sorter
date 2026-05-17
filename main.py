"""
sort_photos.py
Сортирует фото/видео по папкам ГГГГ/ММ на основе даты съёмки.
Зависимость: exiftool (https://exiftool.org/)

Использование:
  python sort_photos.py источник назначение [--move] [--dry-run] [--month-format num|ru|en]
"""
import argparse
import subprocess
import shutil
import sys
import platform
from pathlib import Path
from datetime import datetime

# ============================================================================
# Маппинг названий месяцев
# ============================================================================
MONTH_NAMES = {
    'ru': ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь',
           'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь'],
    'en': ['January', 'February', 'March', 'April', 'May', 'June',
           'July', 'August', 'September', 'October', 'November', 'December']
}

# ============================================================================
# Авто-поиск exiftool
# ============================================================================
EXIFTOOL_CMD = "exiftool"

if platform.system() == "Windows":
    candidates = [
        r"C:\Users\Administrator\AppData\Local\Programs\ExifTool\ExifTool.exe",
        r"C:\Users\%USERNAME%\AppData\Local\Programs\ExifTool\ExifTool.exe",
        r"C:\Program Files\ExifTool\ExifTool.exe",
        r"C:\exiftool\ExifTool.exe",
    ]
    for cand in candidates:
        resolved = Path(cand).expanduser()
        if resolved.exists():
            EXIFTOOL_CMD = str(resolved)
            break

# ============================================================================
# Получение даты съёмки
# ============================================================================
def get_capture_date(filepath: Path) -> datetime | None:
    tags = ['DateTimeOriginal', 'CreateDate', 'FileModifyDate']
    for tag in tags:
        try:
            res = subprocess.run(
                [EXIFTOOL_CMD, '-s', '-s', '-s', f'-{tag}', str(filepath)],
                capture_output=True, text=True, check=True, timeout=10,
                shell=(sys.platform == 'win32')
            )
            val = res.stdout.strip()
            if val and val != '0000:00:00 00:00:00':
                return datetime.strptime(val[:19], '%Y:%m:%d %H:%M:%S')
        except (subprocess.CalledProcessError, FileNotFoundError, ValueError, OSError):
            continue
    return None

# ============================================================================
# Основная логика
# ============================================================================
def main():
    parser = argparse.ArgumentParser(
        description="📸 Сортировка фото по папкам ГГГГ/ММ на основе даты съёмки",
        epilog="Пример: python sort_photos.py C:\\Photos D:\\Archive --month-format ru --move"
    )
    parser.add_argument('source', type=Path, help="📁 Исходная папка с фото")
    parser.add_argument('dest', type=Path, help="📁 Папка-назначение")
    parser.add_argument('--move', action='store_true', help="🚚 Перемещать (по умолч.: копировать)")
    parser.add_argument('--dry-run', action='store_true', help="👀 Тестовый прогон")
    parser.add_argument('--no-aae', action='store_true', help="🗑 Игнорировать .aae")
    parser.add_argument(
        '--month-format', choices=['num', 'ru', 'en'], default='num',
        help="Формат папки месяца: num (05), ru (05_Май), en (05_May)"
    )
    args = parser.parse_args()

    if not args.source.is_dir():
        print(f"❌ Исходная папка не найдена: {args.source}")
        sys.exit(1)

    # Проверка exiftool
    try:
        subprocess.run(
            [EXIFTOOL_CMD, '-ver'], capture_output=True, check=True,
            shell=(sys.platform == 'win32'), timeout=5
        )
    except FileNotFoundError:
        print(f"❌ Не найден: {EXIFTOOL_CMD}")
        sys.exit(1)
    except subprocess.TimeoutExpired:
        print("⚠️ exiftool не ответил вовремя — продолжаем")

    args.dest.mkdir(parents=True, exist_ok=True)
    EXTENSIONS = {'.heic', '.dng', '.png', '.jpg', '.jpeg', '.mov', '.aae'}
    processed = 0
    skipped = 0
    errors = 0

    print(f"🔎 Источник: {args.source}")
    print(f"📦 Назначение: {args.dest}")
    print(f"📅 Формат месяцев: {args.month_format}")
    if args.dry_run:
        print("⚠️  DRY-RUN РЕЖИМ")
    print("-" * 60)

    for file in args.source.rglob('*'):
        if not file.is_file():
            continue
            
        suffix = file.suffix.lower()
        if suffix not in EXTENSIONS:
            continue
        if suffix == '.aae' and args.no_aae:
            skipped += 1
            continue

        date = get_capture_date(file)
        
        # Логика формирования папки
        if not date:
            folder = 'NoDate'
        else:
            year = date.year
            if args.month_format == 'num':
                folder = f"{year}/{date.month:02d}"
            else:
                month_name = MONTH_NAMES[args.month_format][date.month - 1]
                # Префикс 05_ нужен для хронологической сортировки в проводнике
                folder = f"{year}/{date.month:02d}_{month_name}"

        target_dir = args.dest / folder
        target_path = target_dir / file.name
        
        # Обработка конфликтов имён
        if target_path.exists():
            stem, ext = file.stem, file.suffix
            counter = 1
            while (target_dir / f"{stem}_{counter}{ext}").exists():
                counter += 1
            target_path = target_dir / f"{stem}_{counter}{ext}"

        action = "🚚 MOVE" if args.move else "📋 COPY"
        date_str = date.strftime('%Y-%m-%d') if date else "NO DATE"
        print(f"{action}: {file.name} -> {folder}/ [{date_str}]")

        if not args.dry_run:
            try:
                target_dir.mkdir(parents=True, exist_ok=True)
                if args.move:
                    shutil.move(str(file), str(target_path))
                else:
                    shutil.copy2(str(file), str(target_path))
                processed += 1
            except Exception as e:
                print(f"   ❌ Ошибка: {e}")
                errors += 1
        else:
            processed += 1

    print("-" * 60)
    print(f"✅ Готово! Обработано: {processed}")
    if skipped: print(f"   Пропущено (.aae): {skipped}")
    if errors: print(f"   ❌ Ошибок: {errors}")
    if args.dry_run:
        print("\n💡 Уберите --dry-run для реального запуска.")

if __name__ == '__main__':
    main()