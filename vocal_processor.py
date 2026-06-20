"""
Модуль для обработки вокала: распознавание речи и определение языка
Использует Whisper для автоматического определения языка и распознавания текста
"""

import json
from pathlib import Path
import os
import torch
import torchaudio
import numpy as np
from typing import Dict, Optional, Tuple
import warnings
warnings.filterwarnings('ignore')

# Автоматически добавляем локальный ffmpeg из папки проекта в PATH (аналогично run_gui.bat)
try:
    PROJECT_ROOT = Path(__file__).resolve().parent
    # Путь должен совпадать с тем, что используется в run_gui.bat
    FFMPEG_DIR = PROJECT_ROOT / "ffmpeg-master-latest-win64-gpl-shared" / "bin"
    if FFMPEG_DIR.exists():
        os.environ["PATH"] = f"{FFMPEG_DIR}{os.pathsep}{os.environ.get('PATH', '')}"
    # else:  # можно раскомментировать для отладки
    #     print(f"Локальный ffmpeg не найден по пути: {FFMPEG_DIR}")
except Exception:
    # Не мешаем основной логике, если что-то пошло не так при настройке ffmpeg
    pass

try:
    import whisper
    WHISPER_AVAILABLE = True
except ImportError:
    WHISPER_AVAILABLE = False
    print("⚠️ Whisper не установлен. Установите: pip install openai-whisper")


class VocalProcessor:
    """Класс для обработки вокала: распознавание речи и определение языка"""
    
    def __init__(self, model_size='base', device=None):
        """
        Инициализация процессора вокала
        
        Args:
            model_size: Размер модели Whisper ('tiny', 'base', 'small', 'medium', 'large')
                       Больше = лучше качество, но медленнее
            device: Устройство для обработки ('cuda', 'cpu', или None для автоопределения)
        """
        if not WHISPER_AVAILABLE:
            raise ImportError("Whisper не установлен. Установите: pip install openai-whisper")
        
        self.model_size = model_size
        
        # Определение устройства
        if device is None or device == 'auto':
            try:
                self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
            except Exception:
                self.device = 'cpu'
        else:
            if device == 'cuda':
                try:
                    if not torch.cuda.is_available():
                        print("CUDA недоступна. Переключаюсь на CPU.")
                        self.device = 'cpu'
                    else:
                        self.device = 'cuda'
                except Exception:
                    print("Не удалось инициализировать CUDA. Использую CPU.")
                    self.device = 'cpu'
            else:
                self.device = device
        
        print(f"Используется устройство для Whisper: {self.device}")
        print(f"Загрузка модели Whisper ({model_size})...")
        
        # Загрузка модели Whisper
        self.model = whisper.load_model(model_size, device=self.device)
        print("Модель Whisper загружена успешно!")
    
    def process_vocal(self, vocal_path: str, language: Optional[str] = None, 
                     save_results: bool = True, output_dir: Optional[str] = None) -> Dict:
        """
        Обработка вокала: определение языка и распознавание текста
        
        Args:
            vocal_path: Путь к файлу с вокалом
            language: Язык (если None - определяется автоматически)
            save_results: Сохранять ли результаты в JSON файл
            output_dir: Директория для сохранения результатов (по умолчанию - рядом с файлом)
        
        Returns:
            dict: Словарь с результатами:
                - 'language': Определенный язык (код ISO 639-1)
                - 'language_name': Название языка
                - 'text': Полный текст
                - 'segments': Список сегментов с временными метками
                - 'words': Список слов с временными метками (если доступно)
        """
        vocal_path = Path(vocal_path)
        
        if not vocal_path.exists():
            raise FileNotFoundError(f"Файл вокала не найден: {vocal_path}")
        
        print(f"\nОбработка вокала: {vocal_path.name}")
        print("Определение языка и распознавание текста...")
        
        # Распознавание речи с помощью Whisper
        # Если язык не указан, Whisper определит его автоматически
        result = self.model.transcribe(
            str(vocal_path),
            language=language,  # None = автоопределение
            task='transcribe',  # 'transcribe' или 'translate'
            verbose=False
        )
        
        # Извлечение информации
        detected_language = result.get('language', 'unknown')
        language_name = self._get_language_name(detected_language)
        text = result.get('text', '').strip()
        segments = result.get('segments', [])
        
        # Формирование результата
        output = {
            'language': detected_language,
            'language_name': language_name,
            'text': text,
            'segments': segments,
            'words': self._extract_words(segments)
        }
        
        print(f"\n✓ Язык определен: {language_name} ({detected_language})")
        print(f"✓ Текст распознан ({len(text)} символов)")
        
        if segments:
            print(f"✓ Найдено сегментов: {len(segments)}")
        
        # Сохранение результатов
        if save_results:
            if output_dir is None:
                output_dir = vocal_path.parent
            else:
                output_dir = Path(output_dir)
            
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Сохранение JSON с результатами
            json_path = output_dir / f"{vocal_path.stem}_transcription.json"
            with open(json_path, 'w', encoding='utf-8') as f:
                json.dump(output, f, ensure_ascii=False, indent=2)
            
            # Сохранение текста в отдельный файл
            txt_path = output_dir / f"{vocal_path.stem}_transcription.txt"
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(f"Язык: {language_name} ({detected_language})\n")
                f.write("=" * 50 + "\n\n")
                f.write(text)
            
            print(f"✓ Результаты сохранены:")
            print(f"  - {json_path}")
            print(f"  - {txt_path}")
            
            output['json_path'] = str(json_path)
            output['txt_path'] = str(txt_path)
        
        return output
    
    def _extract_words(self, segments: list) -> list:
        """Извлечение слов с временными метками из сегментов"""
        words = []
        for segment in segments:
            segment_words = segment.get('words', [])
            for word_info in segment_words:
                words.append({
                    'word': word_info.get('word', ''),
                    'start': word_info.get('start', 0),
                    'end': word_info.get('end', 0),
                    'probability': word_info.get('probability', 0)
                })
        return words
    
    def _get_language_name(self, lang_code: str) -> str:
        """Получение названия языка по коду"""
        language_names = {
            'en': 'Английский',
            'ru': 'Русский',
            'es': 'Испанский',
            'fr': 'Французский',
            'de': 'Немецкий',
            'it': 'Итальянский',
            'pt': 'Португальский',
            'ja': 'Японский',
            'ko': 'Корейский',
            'zh': 'Китайский',
            'ar': 'Арабский',
            'tr': 'Турецкий',
            'pl': 'Польский',
            'nl': 'Голландский',
            'uk': 'Украинский',
            'cs': 'Чешский',
            'sv': 'Шведский',
            'no': 'Норвежский',
            'fi': 'Финский',
            'da': 'Датский',
            'el': 'Греческий',
            'he': 'Иврит',
            'hi': 'Хинди',
            'th': 'Тайский',
            'vi': 'Вьетнамский',
            'id': 'Индонезийский',
            'ms': 'Малайский',
            'unknown': 'Неизвестный'
        }
        return language_names.get(lang_code, f'Код: {lang_code}')
    
    def load_transcription(self, json_path: str) -> Dict:
        """Загрузка сохраненной транскрипции из JSON файла"""
        json_path = Path(json_path)
        if not json_path.exists():
            raise FileNotFoundError(f"Файл транскрипции не найден: {json_path}")
        
        with open(json_path, 'r', encoding='utf-8') as f:
            return json.load(f)


def main():
    """Тестовая функция для проверки работы модуля"""
    import argparse
    import sys
    
    parser = argparse.ArgumentParser(
        description='Обработка вокала: определение языка и распознавание текста',
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('vocal_file', type=str, help='Путь к файлу с вокалом')
    parser.add_argument('--model', '-m', type=str, default='base',
                       choices=['tiny', 'base', 'small', 'medium', 'large'],
                       help='Размер модели Whisper (по умолчанию: base)')
    parser.add_argument('--language', '-l', type=str, default=None,
                       help='Язык (если не указан - определяется автоматически)')
    parser.add_argument('--output', '-o', type=str, default=None,
                       help='Директория для сохранения результатов')
    parser.add_argument('--device', type=str, choices=['cuda', 'cpu'],
                       help='Устройство для обработки (по умолчанию: автоопределение)')
    
    args = parser.parse_args()
    
    try:
        processor = VocalProcessor(model_size=args.model, device=args.device)
        result = processor.process_vocal(
            vocal_path=args.vocal_file,
            language=args.language,
            save_results=True,
            output_dir=args.output
        )
        
        print("\n" + "="*50)
        print("РЕЗУЛЬТАТЫ:")
        print("="*50)
        print(f"Язык: {result['language_name']} ({result['language']})")
        print(f"\nТекст:\n{result['text']}")
        print(f"\nСегментов: {len(result['segments'])}")
        if result.get('json_path'):
            print(f"\nJSON сохранен: {result['json_path']}")
        if result.get('txt_path'):
            print(f"Текст сохранен: {result['txt_path']}")
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}", file=sys.stderr)
        import sys
        sys.exit(1)


if __name__ == '__main__':
    main()
