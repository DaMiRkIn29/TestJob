"""
AI Song Separator - Разделение трека на минус и вокал
Использует Demucs для высококачественного разделения источников
"""

import os
import sys
import argparse
from pathlib import Path
import torch
import torchaudio
from demucs.pretrained import get_model
from demucs.apply import apply_model
from demucs.audio import AudioFile, save_audio
import warnings
warnings.filterwarnings('ignore')

# Альтернативная загрузка через soundfile (если доступен)
try:
    import soundfile as sf
    SOUNDFILE_AVAILABLE = True
except ImportError:
    SOUNDFILE_AVAILABLE = False

# Импорт модуля обработки вокала (опционально)
try:
    from vocal_processor import VocalProcessor
    VOCAL_PROCESSOR_AVAILABLE = True
except ImportError:
    VOCAL_PROCESSOR_AVAILABLE = False


class AudioSeparator:
    """Класс для разделения аудио на источники"""
    
    def __init__(self, model_name='htdemucs', device=None):
        """
        Инициализация сепаратора
        
        Args:
            model_name: Название модели Demucs ('htdemucs', 'htdemucs_ft', 'mdx_extra')
            device: Устройство для обработки ('cuda', 'cpu', или None для автоопределения)
        """
        self.model_name = model_name
        
        # Определение устройства
        # Безопасно обрабатываем случай, когда Torch собран без CUDA
        if device is None or device == 'auto':
            # Автовыбор: пробуем CUDA, но если она недоступна или не собрана — падаем на CPU
            try:
                self.device = 'cuda' if torch.cuda.is_available() else 'cpu'
            except Exception:
                self.device = 'cpu'
        else:
            # Явно указанное устройство
            if device == 'cuda':
                # Проверяем, поддерживает ли текущий PyTorch CUDA
                try:
                    if not torch.cuda.is_available():
                        print("CUDA недоступна или PyTorch собран без поддержки CUDA. Переключаюсь на CPU.")
                        self.device = 'cpu'
                    else:
                        self.device = 'cuda'
                except Exception:
                    print("Не удалось инициализировать CUDA. Использую CPU.")
                    self.device = 'cpu'
            else:
                self.device = device

        print(f"Используется устройство: {self.device}")
        print(f"Загрузка модели {model_name}...")
        
        # Загрузка предобученной модели
        self.model = get_model(model_name)
        self.model.to(self.device)
        self.model.eval()
        
        # Проверка порядка источников модели
        if hasattr(self.model, 'sources'):
            print(f"Порядок источников модели: {list(self.model.sources)}")
        else:
            print("⚠️ Модель не имеет атрибута 'sources', будет использован стандартный порядок")
        
        print("Модель загружена успешно!")
    
    def separate(self, input_path, output_dir=None, format='wav', split=True, 
                 shifts=1, overlap=0.25, segment=None, two_stems=None,
                 process_vocal=False, whisper_model='base', whisper_language=None,
                 ):
        """
        Разделение аудиофайла на источники
        
        Args:
            input_path: Путь к входному аудиофайлу
            output_dir: Директория для сохранения результатов (по умолчанию - папка рядом с файлом)
            format: Формат выходных файлов ('wav', 'mp3', 'flac')
            split: Разделять ли на сегменты для обработки больших файлов
            shifts: Количество сдвигов для улучшения качества (1-10, больше = лучше, но медленнее)
            overlap: Перекрытие сегментов (0.0-0.5)
            segment: Размер сегмента в секундах (None = автоматически)
            two_stems: Если указан ('vocals' или 'other'), разделяет только на 2 части
            process_vocal: Автоматически обрабатывать вокал (определение языка и распознавание текста)
            whisper_model: Размер модели Whisper для обработки вокала ('tiny', 'base', 'small', 'medium', 'large')
            whisper_language: Язык для Whisper (None = автоопределение)
        
        Returns:
            dict: Словарь с путями к выходным файлам и результатами обработки вокала
        """
        input_path = Path(input_path)
        
        if not input_path.exists():
            raise FileNotFoundError(f"Файл не найден: {input_path}")
        
        # Определение выходной директории
        if output_dir is None:
            output_dir = input_path.parent / f"{input_path.stem}_separated"
        else:
            output_dir = Path(output_dir)
        
        output_dir.mkdir(parents=True, exist_ok=True)
        
        print(f"\n▶ Файл: {input_path.name}")
        print(f"   Папка вывода: {output_dir}")
        
        # Загрузка аудио
        print("… загружаю аудио")
        wav = None
        sr = None
        
        # Метод 1: Попытка через torchaudio (использует torchcodec если доступен)
        try:
            wav, sr = torchaudio.load(str(input_path))
            wav = wav.to(self.device)
            # Ресемплинг если нужно
            if sr != self.model.samplerate:
                resampler = torchaudio.transforms.Resample(sr, self.model.samplerate)
                wav = resampler(wav)
                sr = self.model.samplerate
                print("   ✓ загружено через torchaudio")
        except Exception as e:
            print(f"torchaudio.load не сработал ({e}), пробую другие методы...")
        
        # Метод 2: Попытка через soundfile (если доступен, для WAV, FLAC и т.д.)
        if wav is None and SOUNDFILE_AVAILABLE:
            try:
                data, sr = sf.read(str(input_path), always_2d=True, dtype='float32')
                # soundfile возвращает [samples, channels], нужно преобразовать в [channels, samples]
                wav = torch.from_numpy(data.T).to(self.device)
                # Ресемплинг если нужно
                if sr != self.model.samplerate:
                    resampler = torchaudio.transforms.Resample(sr, self.model.samplerate)
                    wav = resampler(wav)
                    sr = self.model.samplerate
                print("   ✓ загружено через soundfile")
            except Exception as e:
                print(f"soundfile не сработал ({e}), пробую другие методы...")
        
        # Метод 3: Альтернативный способ через AudioFile из demucs (использует ffmpeg напрямую)
        if wav is None:
            try:
                audio_data, sr = AudioFile(input_path).read(streams=0, samplerate=self.model.samplerate, channels=2)
                # Преобразуем numpy array в torch tensor
                wav = torch.from_numpy(audio_data).to(self.device)
                print("   ✓ загружено через AudioFile (ffmpeg)")
            except Exception as e:
                raise RuntimeError(
                    f"Не удалось загрузить аудио файл всеми доступными методами.\n"
                    f"Проверьте, что файл существует и имеет поддерживаемый формат.\n"
                    f"Последняя ошибка (AudioFile): {e}"
                )
        
        # Нормализация до 2 каналов
        if wav.dim() == 1:
            wav = wav.unsqueeze(0).repeat(2, 1)
        elif wav.shape[0] == 1:
            wav = wav.repeat(2, 1)
        elif wav.shape[0] > 2:
            wav = wav[:2]
        
        wav = wav.unsqueeze(0)  # Добавляем batch dimension
        
        duration_sec = wav.shape[-1] / sr
        print(f"   Частота: {sr} Hz, длительность: {duration_sec:.2f} c")
        
        # Краткая оценка времени обработки
        est_cpu = duration_sec * 0.5
        est_gpu = duration_sec * 0.1
        if self.device == 'cuda':
            print(f"⏱ Оценка времени: ~{est_gpu:.1f} c (GPU)")
        else:
            print(f"⏱ Оценка времени: ~{est_cpu:.1f} c (CPU)")
        print("🔄 Разделение…", end="", flush=True)
        sys.stdout.flush()  # Принудительно выводим сообщения
        
        # Разделение
        import time
        start_time = time.time()
        
        with torch.no_grad():
            sources = apply_model(
                self.model,
                wav,
                device=self.device,
                shifts=shifts,
                split=split,
                overlap=overlap,
                segment=segment,
            )
        
        elapsed_time = time.time() - start_time
        print(f"\r✅ Разделение завершено за {elapsed_time:.1f} секунд")
        sys.stdout.flush()
        
        # Demucs возвращает: [batch, sources, channels, samples]
        sources = sources[0].cpu()  # Убираем batch dimension
        
        # ВАЖНО: apply_model() возвращает источники в порядке, указанном в model.sources
        # Но иногда порядок может отличаться. Создаём словарь для правильного маппинга
        if two_stems:
            if two_stems == 'vocals':
                source_names = ['other', 'vocals']
            else:
                source_names = ['vocals', 'other']
        else:
            # Получаем порядок источников из модели
            if hasattr(self.model, 'sources'):
                model_sources = list(self.model.sources)
                # print(f"Порядок источников из модели: {model_sources}")
            else:
                # Если атрибута нет, используем стандартный порядок для htdemucs
                model_sources = ['drums', 'bass', 'other', 'vocals']
                print(f"⚠️ Атрибут 'sources' не найден, используется стандартный порядок: {model_sources}")
            
            source_names = model_sources
        
        # Краткий вывод по источникам
        print(f"\nНайдено источников: {len(source_names)} ({', '.join(source_names)})")
        
        # Проверка соответствия количества
        if len(source_names) != sources.shape[0]:
            print(f"⚠️ ВНИМАНИЕ: Количество названий ({len(source_names)}) не совпадает с количеством источников ({sources.shape[0]})!")
            # Исправляем: используем стандартный порядок для htdemucs
            if sources.shape[0] == 4:
                source_names = ['drums', 'bass', 'other', 'vocals']
                print(f"Используется стандартный порядок: {source_names}")
        
        # Сохранение результатов
        # ВАЖНО: sources[idx] соответствует source_names[idx] по порядку
        output_files = {}
        base_name = input_path.stem
        
        print(f"\nСохранение файлов:")
        for idx, source_name in enumerate(source_names):
            source_audio = sources[idx]
            output_filename = f"{base_name}_{source_name}.{format}"
            output_path = output_dir / output_filename
            
            print(f"  [{idx}] {source_name}: {output_filename}")
            save_audio(source_audio, output_path, samplerate=self.model.samplerate)
            output_files[source_name] = str(output_path)
        
        # Создание минуса (все кроме вокала)
        if 'vocals' in source_names and not two_stems:
            print("Создание минуса (все источники кроме вокала)...")
            minus_sources = [sources[idx] for idx, name in enumerate(source_names) if name != 'vocals']
            minus_audio = torch.sum(torch.stack(minus_sources), dim=0)
            minus_path = output_dir / f"{base_name}_minus.{format}"
            save_audio(minus_audio, minus_path, samplerate=self.model.samplerate)
            output_files['minus'] = str(minus_path)
        
        # Обработка вокала (определение языка и распознавание текста)
        vocal_transcription = None
        if process_vocal and 'vocals' in output_files:
            print("\n— Обработка вокала (Whisper)…")
            if not VOCAL_PROCESSOR_AVAILABLE:
                print("⚠️ Модуль обработки вокала недоступен. Установите: pip install openai-whisper")
            else:
                try:
                    vocal_path = output_files['vocals']
                    processor = VocalProcessor(model_size=whisper_model, device=self.device)
                    vocal_transcription = processor.process_vocal(
                        vocal_path=vocal_path,
                        language=whisper_language,
                        save_results=True,
                        output_dir=output_dir
                    )
                    output_files['vocal_transcription'] = vocal_transcription
                    print(f"   ✓ Язык вокала: {vocal_transcription['language_name']} ({vocal_transcription['language']})")
                except Exception as e:
                    print(f"⚠️ Ошибка при обработке вокала: {e}")
                    print("Продолжаем без обработки вокала...")
        
        print(f"\n✓ Готово! Файлы сохранены в: {output_dir}")
        
        return output_files


def main():
    """Главная функция для CLI использования"""
    parser = argparse.ArgumentParser(
        description='Разделение аудиофайла на минус и вокал с помощью Demucs',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Примеры использования:
  python audio_separator.py song.mp3
  python audio_separator.py song.wav --output ./output --format wav
  python audio_separator.py song.mp3 --model htdemucs_ft --shifts 4
  python audio_separator.py song.wav --two-stems vocals
        """
    )
    
    parser.add_argument('input', type=str, help='Путь к входному аудиофайлу')
    parser.add_argument('--output', '-o', type=str, default=None, 
                       help='Директория для сохранения результатов')
    parser.add_argument('--model', '-m', type=str, default='htdemucs',
                       choices=['htdemucs', 'htdemucs_ft', 'mdx_extra'],
                       help='Модель для разделения (по умолчанию: htdemucs)')
    parser.add_argument('--format', '-f', type=str, default='wav',
                       choices=['wav', 'mp3', 'flac'],
                       help='Формат выходных файлов (по умолчанию: wav)')
    parser.add_argument('--shifts', '-s', type=int, default=1,
                       help='Количество сдвигов для улучшения качества (1-10, по умолчанию: 1)')
    parser.add_argument('--overlap', type=float, default=0.25,
                       help='Перекрытие сегментов (0.0-0.5, по умолчанию: 0.25)')
    parser.add_argument('--two-stems', type=str, choices=['vocals', 'other'],
                       help='Разделить только на 2 части (vocals/other)')
    parser.add_argument('--device', type=str, choices=['cuda', 'cpu'],
                       help='Устройство для обработки (по умолчанию: автоопределение)')
    parser.add_argument('--process-vocal', action='store_true',
                       help='Автоматически обрабатывать вокал (определение языка и распознавание текста)')
    parser.add_argument('--whisper-model', type=str, default='base',
                       choices=['tiny', 'base', 'small', 'medium', 'large'],
                       help='Размер модели Whisper для обработки вокала (по умолчанию: base)')
    parser.add_argument('--whisper-language', type=str, default=None,
                       help='Язык для Whisper (если не указан - определяется автоматически)')
    
    args = parser.parse_args()
    
    try:
        # Создание сепаратора
        separator = AudioSeparator(model_name=args.model, device=args.device)
        
        # Разделение
        output_files = separator.separate(
            input_path=args.input,
            output_dir=args.output,
            format=args.format,
            shifts=args.shifts,
            overlap=args.overlap,
            two_stems=args.two_stems,
            process_vocal=args.process_vocal,
            whisper_model=args.whisper_model,
            whisper_language=args.whisper_language
        )
        
        print("\n" + "="*50)
        print("РЕЗУЛЬТАТЫ:")
        print("="*50)
        for source, path in output_files.items():
            if source == 'vocal_transcription':
                # Только краткая сводка без полного текста
                trans = path
                print(f"  {'vocal_transcription':15} -> {trans['language_name']} ({trans['language']})")
                if trans.get('txt_path'):
                    print(f"  {'file':15} -> {trans['txt_path']}")
            else:
                print(f"  {source:15} -> {path}")
        
    except Exception as e:
        print(f"\n❌ Ошибка: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == '__main__':
    main()
