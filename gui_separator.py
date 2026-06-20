"""
GUI интерфейс для Audio Separator
Простой и удобный графический интерфейс для разделения треков
"""

import sys
import threading
from pathlib import Path
import os
import io
from contextlib import redirect_stdout, redirect_stderr

try:
    import tkinter as tk
    from tkinter import ttk, filedialog, messagebox, scrolledtext
except ImportError:
    print("Ошибка: tkinter не установлен!")
    print("На Windows tkinter обычно идет в комплекте с Python.")
    print("Если его нет, установите: python -m pip install tk")
    sys.exit(1)

try:
    import pygame
    pygame.mixer.init()
    PYGAME_AVAILABLE = True
except ImportError:
    PYGAME_AVAILABLE = False
    print("⚠️ pygame не установлен. Плеер будет недоступен.")
    print("Установите: pip install pygame")

from audio_separator import AudioSeparator


class SeparatorGUI:
    """Графический интерфейс для разделения аудио"""
    
    def __init__(self, root):
        self.root = root
        self.root.title("AI Song Separator - Разделение трека на минус и вокал")
        self.root.geometry("1200x700")
        self.root.resizable(True, True)
        
        # Переменные
        self.input_file = tk.StringVar()
        self.output_dir = tk.StringVar()
        self.model_name = tk.StringVar(value='htdemucs')
        self.format_var = tk.StringVar(value='wav')
        self.shifts_var = tk.IntVar(value=1)
        self.two_stems_var = tk.StringVar(value='')
        self.device_var = tk.StringVar(value='auto')
        self.process_vocal_var = tk.BooleanVar(value=False)
        self.whisper_model_var = tk.StringVar(value='base')
        self.whisper_language_var = tk.StringVar(value='')
        
        self.separator = None
        self.is_processing = False
        self.progress_active = False
        
        # Переменные для плеера
        self.current_audio_file = None
        self.is_playing = False
        self.output_files = {}
        self.player_files = {}
        
        self.create_widgets()
    
    def create_widgets(self):
        """Создание виджетов интерфейса"""
        
        # Заголовок
        title_frame = ttk.Frame(self.root, padding="10")
        title_frame.pack(fill=tk.X)
        title_label = ttk.Label(
            title_frame, 
            text="AI Song Separator", 
            font=('Arial', 16, 'bold')
        )
        title_label.pack()
        subtitle_label = ttk.Label(
            title_frame, 
            text="Разделение трека на минус и вокал с помощью Demucs", 
            font=('Arial', 10)
        )
        subtitle_label.pack()
        
        # Основной контейнер с горизонтальным разделением
        main_container = ttk.Frame(self.root)
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Левая панель - настройки
        left_panel = ttk.Frame(main_container)
        left_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))
        
        # Правая панель - плеер и файлы
        right_panel = ttk.Frame(main_container, width=350)
        right_panel.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(10, 0))
        right_panel.pack_propagate(False)
        
        # Основной фрейм (левая панель)
        main_frame = ttk.Frame(left_panel, padding="10")
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # Выбор входного файла
        input_frame = ttk.LabelFrame(main_frame, text="Входной файл", padding="5")
        input_frame.pack(fill=tk.X, pady=2)
        
        ttk.Entry(input_frame, textvariable=self.input_file, width=50).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(input_frame, text="Обзор...", command=self.browse_input).pack(side=tk.LEFT, padx=5)
        
        # Выбор выходной директории
        output_frame = ttk.LabelFrame(main_frame, text="Выходная директория", padding="5")
        output_frame.pack(fill=tk.X, pady=2)
        
        ttk.Entry(output_frame, textvariable=self.output_dir, width=50).pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        ttk.Button(output_frame, text="Обзор...", command=self.browse_output).pack(side=tk.LEFT, padx=5)
        
        # Настройки модели
        settings_frame = ttk.LabelFrame(main_frame, text="Настройки", padding="5")
        settings_frame.pack(fill=tk.X, pady=2)
        
        # Модель
        ttk.Label(settings_frame, text="Модель:").grid(row=0, column=0, sticky=tk.W, pady=5)
        model_combo = ttk.Combobox(
            settings_frame, 
            textvariable=self.model_name,
            values=['htdemucs', 'htdemucs_ft', 'mdx_extra'],
            state='readonly',
            width=20
        )
        model_combo.grid(row=0, column=1, sticky=tk.W, padx=5, pady=5)
        
        # Формат
        ttk.Label(settings_frame, text="Формат:").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=5)
        format_combo = ttk.Combobox(
            settings_frame,
            textvariable=self.format_var,
            values=['wav', 'mp3', 'flac'],
            state='readonly',
            width=15
        )
        format_combo.grid(row=0, column=3, sticky=tk.W, padx=5, pady=5)
        
        # Сдвиги (shifts)
        ttk.Label(settings_frame, text="Качество (shifts):").grid(row=1, column=0, sticky=tk.W, pady=5)
        shifts_scale = ttk.Scale(
            settings_frame,
            from_=1,
            to=10,
            variable=self.shifts_var,
            orient=tk.HORIZONTAL,
            length=200
        )
        shifts_scale.grid(row=1, column=1, sticky=tk.W, padx=5, pady=2)
        shifts_label = ttk.Label(settings_frame, textvariable=self.shifts_var)
        shifts_label.grid(row=1, column=2, sticky=tk.W, padx=5)
        
        # Two stems
        ttk.Label(settings_frame, text="Режим:").grid(row=2, column=0, sticky=tk.W, pady=2)
        two_stems_combo = ttk.Combobox(
            settings_frame,
            textvariable=self.two_stems_var,
            values=['', 'vocals', 'other'],
            state='readonly',
            width=20
        )
        two_stems_combo.grid(row=2, column=1, sticky=tk.W, padx=5, pady=2)
        ttk.Label(settings_frame, text="(пусто = все источники)").grid(row=2, column=2, sticky=tk.W, padx=5)
        
        # Устройство
        ttk.Label(settings_frame, text="Устройство:").grid(row=3, column=0, sticky=tk.W, pady=2)
        device_combo = ttk.Combobox(
            settings_frame,
            textvariable=self.device_var,
            values=['auto', 'cuda', 'cpu'],
            state='readonly',
            width=20
        )
        device_combo.grid(row=3, column=1, sticky=tk.W, padx=5, pady=2)
        
        # Обработка вокала
        vocal_frame = ttk.LabelFrame(main_frame, text="Обработка вокала (распознавание текста)", padding="5")
        vocal_frame.pack(fill=tk.X, pady=2)
        
        self.process_vocal_check = ttk.Checkbutton(
            vocal_frame,
            text="Автоматически определять язык и распознавать текст вокала",
            variable=self.process_vocal_var
        )
        self.process_vocal_check.pack(anchor=tk.W, pady=1)
        
        vocal_settings_frame = ttk.Frame(vocal_frame)
        vocal_settings_frame.pack(fill=tk.X, pady=2)
        
        ttk.Label(vocal_settings_frame, text="Модель Whisper:").grid(row=0, column=0, sticky=tk.W, pady=2)
        whisper_model_combo = ttk.Combobox(
            vocal_settings_frame,
            textvariable=self.whisper_model_var,
            values=['tiny', 'base', 'small', 'medium', 'large'],
            state='readonly',
            width=15
        )
        whisper_model_combo.grid(row=0, column=1, sticky=tk.W, padx=5, pady=2)
        
        ttk.Label(vocal_settings_frame, text="Язык (пусто=авто):").grid(row=0, column=2, sticky=tk.W, padx=(20, 0), pady=2)
        whisper_lang_entry = ttk.Entry(vocal_settings_frame, textvariable=self.whisper_language_var, width=15)
        whisper_lang_entry.grid(row=0, column=3, sticky=tk.W, padx=5, pady=2)
        ttk.Label(vocal_settings_frame, text="(ru, en, es, fr, de, ...)").grid(row=0, column=4, sticky=tk.W, padx=5)
        
        # Лог (внизу левой панели)
        log_frame = ttk.LabelFrame(left_panel, text="Лог выполнения", padding="5")
        log_frame.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        # Кнопки для работы с логом
        log_buttons_frame = ttk.Frame(log_frame)
        log_buttons_frame.pack(fill=tk.X, pady=(0, 5))
        ttk.Button(log_buttons_frame, text="📋 Копировать лог", command=self.copy_log).pack(side=tk.LEFT, padx=2)
        ttk.Button(log_buttons_frame, text="💾 Сохранить лог", command=self.save_log).pack(side=tk.LEFT, padx=2)
        ttk.Button(log_buttons_frame, text="🗑 Очистить", command=self.clear_log).pack(side=tk.LEFT, padx=2)
        
        self.log_text = scrolledtext.ScrolledText(log_frame, height=6, wrap=tk.WORD)
        self.log_text.pack(fill=tk.BOTH, expand=True)
        # Разрешаем выделение текста, но запрещаем редактирование
        # Используем режим NORMAL для выделения, но блокируем редактирование
        self.log_text.config(state=tk.NORMAL)
        
        # Блокируем все попытки редактирования
        def block_editing(event):
            # Разрешаем только Ctrl+C, Ctrl+A и выделение мышью
            if event.state & 0x4 and event.keysym in ['c', 'a']:  # Ctrl+C или Ctrl+A
                return None
            # Блокируем все остальные клавиши, кроме навигации
            if event.keysym in ['Up', 'Down', 'Left', 'Right', 'Home', 'End', 'Page_Up', 'Page_Down']:
                return None
            if event.char and event.char.isprintable():
                return "break"  # Блокируем ввод текста
            if event.keysym in ['Return', 'BackSpace', 'Delete', 'Tab']:
                return "break"  # Блокируем редактирование
        
        self.log_text.bind('<KeyPress>', block_editing)
        self.log_text.bind('<KeyRelease>', block_editing)
        
        # Контекстное меню для копирования
        self.log_menu = tk.Menu(self.root, tearoff=0)
        self.log_menu.add_command(label="Копировать", command=self.copy_log_selection)
        self.log_text.bind("<Button-3>", self.show_log_menu)  # Правая кнопка мыши
        
        # Горячие клавиши для копирования
        self.log_text.bind('<Control-c>', lambda e: (self.copy_log_selection(e), "break")[1])
        self.log_text.bind('<Control-a>', lambda e: (self.log_text.tag_add(tk.SEL, "1.0", tk.END), self.log_text.see(tk.END), "break")[2])
        
        # ========== ПРАВАЯ ПАНЕЛЬ ==========
        
        # Плеер для прослушивания результатов
        player_frame = ttk.LabelFrame(right_panel, text="🎵 Плеер", padding="5")
        player_frame.pack(fill=tk.X, pady=(0, 5))
        
        # Выбор файла для воспроизведения
        player_select_frame = ttk.Frame(player_frame)
        player_select_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(player_select_frame, text="Файл:").pack(side=tk.LEFT, padx=5)
        self.player_file_var = tk.StringVar(value="Выберите файл...")
        self.player_file_combo = ttk.Combobox(
            player_select_frame,
            textvariable=self.player_file_var,
            state='readonly',
            width=40
        )
        self.player_file_combo.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.player_file_combo.bind('<<ComboboxSelected>>', self.on_player_file_selected)
        
        # Кнопки управления плеером
        player_controls_frame = ttk.Frame(player_frame)
        player_controls_frame.pack(fill=tk.X, pady=5)
        
        self.play_button = ttk.Button(
            player_controls_frame,
            text="▶ Воспроизвести",
            command=self.play_audio,
            state=tk.DISABLED
        )
        self.play_button.pack(side=tk.LEFT, padx=5)
        
        self.pause_button = ttk.Button(
            player_controls_frame,
            text="⏸ Пауза",
            command=self.pause_audio,
            state=tk.DISABLED
        )
        self.pause_button.pack(side=tk.LEFT, padx=5)
        
        self.stop_button = ttk.Button(
            player_controls_frame,
            text="⏹ Стоп",
            command=self.stop_audio,
            state=tk.DISABLED
        )
        self.stop_button.pack(side=tk.LEFT, padx=5)
        
        # Быстрые кнопки для часто используемых файлов
        quick_play_frame = ttk.Frame(player_frame)
        quick_play_frame.pack(fill=tk.X, pady=5)
        
        ttk.Label(quick_play_frame, text="Быстрый доступ:").pack(side=tk.LEFT, padx=5)
        
        self.quick_play_original = ttk.Button(
            quick_play_frame,
            text="🎵 Оригинал",
            command=lambda: self.quick_play('original'),
            state=tk.DISABLED
        )
        self.quick_play_original.pack(side=tk.LEFT, padx=2)
        
        self.quick_play_vocals = ttk.Button(
            quick_play_frame,
            text="🎤 Вокал",
            command=lambda: self.quick_play('vocals'),
            state=tk.DISABLED
        )
        self.quick_play_vocals.pack(side=tk.LEFT, padx=2)
        
        self.quick_play_minus = ttk.Button(
            quick_play_frame,
            text="🎹 Минус",
            command=lambda: self.quick_play('minus'),
            state=tk.DISABLED
        )
        self.quick_play_minus.pack(side=tk.LEFT, padx=2)
        
        self.quick_play_final = ttk.Button(
            quick_play_frame,
            text="✨ Финальный",
            command=lambda: self.quick_play('final_track'),
            state=tk.DISABLED
        )
        self.quick_play_final.pack(side=tk.LEFT, padx=2)
        
        # Статус плеера
        self.player_status_var = tk.StringVar(value="Плеер готов")
        ttk.Label(player_frame, textvariable=self.player_status_var, foreground="gray", wraplength=300).pack(pady=5)
        
        # Файловый менеджер
        files_frame = ttk.LabelFrame(right_panel, text="📁 Результаты обработки", padding="5")
        files_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 5))
        
        # Список файлов с прокруткой
        files_list_frame = ttk.Frame(files_frame)
        files_list_frame.pack(fill=tk.BOTH, expand=True)
        
        # Scrollbar для списка файлов
        files_scrollbar = ttk.Scrollbar(files_list_frame)
        files_scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.files_listbox = tk.Listbox(
            files_list_frame,
            yscrollcommand=files_scrollbar.set,
            height=12,
            selectmode=tk.SINGLE
        )
        self.files_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.files_listbox.bind('<<ListboxSelect>>', self.on_file_list_select)
        files_scrollbar.config(command=self.files_listbox.yview)
        
        # Кнопки для работы с файлами
        files_buttons_frame = ttk.Frame(files_frame)
        files_buttons_frame.pack(fill=tk.X, pady=(5, 0))
        
        ttk.Button(
            files_buttons_frame,
            text="📂 Открыть папку",
            command=self.open_output_folder
        ).pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        ttk.Button(
            files_buttons_frame,
            text="🔄 Обновить",
            command=self.refresh_files_list
        ).pack(side=tk.LEFT, padx=2, fill=tk.X, expand=True)
        
        # Кнопка запуска (внизу левой панели)
        button_frame = ttk.Frame(left_panel)
        button_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.start_button = ttk.Button(
            button_frame,
            text="Начать разделение",
            command=self.start_separation,
            style='Accent.TButton',
            width=18
        )
        self.start_button.pack(side=tk.LEFT, padx=5, pady=3)
        
        self.progress = ttk.Progressbar(button_frame, mode='indeterminate', length=200)
        self.progress.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5, pady=3)
    
    def log(self, message):
        """Добавление сообщения в лог"""
        # Виджет всегда в режиме NORMAL, но редактирование заблокировано через события
        self.log_text.insert(tk.END, message + '\n')
        self.log_text.see(tk.END)
        self.root.update_idletasks()
    
    def copy_log(self):
        """Копирование всего лога в буфер обмена"""
        try:
            content = self.log_text.get(1.0, tk.END)
            self.root.clipboard_clear()
            self.root.clipboard_append(content)
            messagebox.showinfo("Успех", "Лог скопирован в буфер обмена!")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось скопировать лог: {e}")
    
    def copy_log_selection(self, event=None):
        """Копирование выделенного текста из лога"""
        try:
            if self.log_text.tag_ranges(tk.SEL):
                content = self.log_text.get(tk.SEL_FIRST, tk.SEL_LAST)
                self.root.clipboard_clear()
                self.root.clipboard_append(content)
                # Не показываем сообщение при использовании Ctrl+C
                if event is None:
                    messagebox.showinfo("Успех", "Выделенный текст скопирован в буфер обмена!")
            else:
                # Если ничего не выделено, копируем весь лог
                content = self.log_text.get(1.0, tk.END)
                self.root.clipboard_clear()
                self.root.clipboard_append(content)
                if event is None:
                    messagebox.showinfo("Успех", "Лог скопирован в буфер обмена!")
        except Exception as e:
            if event is None:
                messagebox.showerror("Ошибка", f"Не удалось скопировать текст: {e}")
    
    def save_log(self):
        """Сохранение лога в файл"""
        try:
            filename = filedialog.asksaveasfilename(
                title="Сохранить лог",
                defaultextension=".txt",
                filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")]
            )
            if filename:
                content = self.log_text.get(1.0, tk.END)
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(content)
                messagebox.showinfo("Успех", f"Лог сохранен в файл:\n{filename}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить лог: {e}")
    
    def clear_log(self):
        """Очистка лога"""
        try:
            self.log_text.delete(1.0, tk.END)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось очистить лог: {e}")
    
    def show_log_menu(self, event):
        """Показ контекстного меню для лога"""
        try:
            self.log_menu.tk_popup(event.x_root, event.y_root)
        finally:
            self.log_menu.grab_release()
    
    def browse_input(self):
        """Выбор входного файла"""
        filename = filedialog.askopenfilename(
            title="Выберите аудиофайл",
            filetypes=[
                ("Аудио файлы", "*.mp3 *.wav *.flac *.m4a *.ogg"),
                ("Все файлы", "*.*")
            ]
        )
        if filename:
            self.input_file.set(filename)
            # Автоматически устанавливаем выходную директорию
            if not self.output_dir.get():
                output_path = Path(filename).parent / f"{Path(filename).stem}_separated"
                self.output_dir.set(str(output_path))
            # Обновляем список файлов
            self.refresh_files_list()
    
    def browse_output(self):
        """Выбор выходной директории"""
        dirname = filedialog.askdirectory(title="Выберите директорию для сохранения")
        if dirname:
            self.output_dir.set(dirname)
            # Обновляем список файлов
            self.refresh_files_list()
    
    def start_separation(self):
        """Запуск разделения в отдельном потоке"""
        if self.is_processing:
            messagebox.showwarning("Внимание", "Обработка уже выполняется!")
            return
        
        if not self.input_file.get():
            messagebox.showerror("Ошибка", "Выберите входной файл!")
            return
        
        if not Path(self.input_file.get()).exists():
            messagebox.showerror("Ошибка", "Входной файл не найден!")
            return
        
        # Очистка лога
        self.log_text.delete(1.0, tk.END)
        
        # Запуск в отдельном потоке
        thread = threading.Thread(target=self.separate_audio, daemon=True)
        thread.start()
    
    def separate_audio(self):
        """Разделение аудио (выполняется в отдельном потоке)"""
        self.is_processing = True
        self.start_button.config(state=tk.DISABLED)
        self.progress.start()
        
        # Класс для перехвата stdout/stderr и перенаправления в лог
        class LogRedirect:
            def __init__(self, log_func):
                self.log_func = log_func
                self.buffer = ""
            
            def write(self, text):
                if text.strip():
                    self.buffer += text
                    # Отправляем строки по мере их завершения
                    while '\n' in self.buffer:
                        line, self.buffer = self.buffer.split('\n', 1)
                        if line.strip():
                            self.log_func(line.strip())
            
            def flush(self):
                if self.buffer.strip():
                    self.log_func(self.buffer.strip())
                    self.buffer = ""
        
        log_redirect = LogRedirect(self.log)
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        
        try:
            # Перенаправляем stdout и stderr в лог
            sys.stdout = log_redirect
            sys.stderr = log_redirect
            
            self.log("="*50)
            self.log("Начало разделения трека")
            self.log("="*50)
            
            # Определение устройства
            device = None if self.device_var.get() == 'auto' else self.device_var.get()
            
            # Создание сепаратора
            self.log(f"Загрузка модели {self.model_name.get()}...")
            self.separator = AudioSeparator(
                model_name=self.model_name.get(),
                device=device
            )
            
            # Параметры two_stems
            two_stems = None if not self.two_stems_var.get() else self.two_stems_var.get()
            
            # Параметры обработки вокала
            process_vocal = self.process_vocal_var.get()
            whisper_model = self.whisper_model_var.get()
            whisper_language = self.whisper_language_var.get().strip() or None
            
            # Флаг для отслеживания прогресса
            self.progress_active = True
            
            # Запускаем поток для периодических сообщений о прогрессе
            def progress_monitor():
                import time
                wait_time = 0
                while self.progress_active and self.is_processing:
                    time.sleep(5)  # Проверяем каждые 5 секунд
                    if self.progress_active and self.is_processing:
                        wait_time += 5
                        if wait_time >= 10:  # После 10 секунд начинаем отправлять сообщения
                            self.log(f"⏳ Обработка продолжается... (прошло {wait_time} секунд)")
                            self.log("💡 Это нормально для больших файлов или при работе на CPU")
            
            progress_thread = threading.Thread(target=progress_monitor, daemon=True)
            progress_thread.start()
            
            # Разделение
            try:
                output_files = self.separator.separate(
                    input_path=self.input_file.get(),
                    output_dir=self.output_dir.get() if self.output_dir.get() else None,
                    format=self.format_var.get(),
                    shifts=self.shifts_var.get(),
                    two_stems=two_stems,
                    process_vocal=process_vocal,
                    whisper_model=whisper_model,
                    whisper_language=whisper_language
                )
            finally:
                # Останавливаем мониторинг прогресса
                self.progress_active = False
            
            self.log("\n" + "="*50)
            self.log("РАЗДЕЛЕНИЕ ЗАВЕРШЕНО УСПЕШНО!")
            self.log("="*50)
            self.log("\nСозданные файлы:")
            for source, path in output_files.items():
                if source == 'vocal_transcription':
                    # Специальный вывод для транскрипции
                    trans = path
                    self.log(f"  • {'vocal_transcription':15} -> Язык: {trans['language_name']} ({trans['language']})")
                    self.log(f"    Текст: {trans['text'][:200]}..." if len(trans['text']) > 200 else f"    Текст: {trans['text']}")
                    if trans.get('json_path'):
                        self.log(f"    JSON: {trans['json_path']}")
                    if trans.get('txt_path'):
                        self.log(f"    TXT: {trans['txt_path']}")
                else:
                    self.log(f"  • {source:15} -> {path}")
            
            # Сохранение путей к файлам для плеера
            self.output_files = output_files
            self.update_player_files()
            self.refresh_files_list()
            
            messagebox.showinfo("Готово!", f"Разделение завершено!\n\nФайлы сохранены в:\n{Path(list(output_files.values())[0]).parent}")
            
        except Exception as e:
            error_msg = f"Ошибка при разделении: {str(e)}"
            self.log(f"\n❌ {error_msg}")
            import traceback
            self.log(f"Детали ошибки:\n{traceback.format_exc()}")
            messagebox.showerror("Ошибка", error_msg)
        
        finally:
            # Восстанавливаем stdout/stderr
            sys.stdout = old_stdout
            sys.stderr = old_stderr
            log_redirect.flush()
            
            self.is_processing = False
            self.progress.stop()
            self.start_button.config(state=tk.NORMAL)
    
    def update_player_files(self):
        """Обновление списка файлов в плеере"""
        if not PYGAME_AVAILABLE:
            return
        
        files_list = []
        
        # Добавляем оригинальный файл
        if self.input_file.get() and Path(self.input_file.get()).exists():
            files_list.append(("Оригинал", self.input_file.get()))
        
        # Добавляем файлы из результатов
        file_labels = {
            'vocals': 'Вокал',
            'minus': 'Минус',
            'drums': 'Барабаны',
            'bass': 'Бас',
            'other': 'Другие инструменты',
        }
        
        for source, path in self.output_files.items():
            if source in file_labels and Path(path).exists():
                files_list.append((file_labels[source], path))
        
        # Обновляем комбобокс
        if files_list:
            self.player_file_combo['values'] = [f"{label}: {Path(path).name}" for label, path in files_list]
            self.player_file_combo.current(0)
            self.player_file_combo.config(state='readonly')
            
            # Сохраняем пути для быстрого доступа
            self.player_files = {label: path for label, path in files_list}
            
            # Активируем кнопки
            self.play_button.config(state=tk.NORMAL)
            self.quick_play_original.config(state=tk.NORMAL if 'Оригинал' in self.player_files else tk.DISABLED)
            self.quick_play_vocals.config(state=tk.NORMAL if 'Вокал' in self.player_files else tk.DISABLED)
            self.quick_play_minus.config(state=tk.NORMAL if 'Минус' in self.player_files else tk.DISABLED)
            self.quick_play_final.config(state=tk.NORMAL if 'Финальный трек' in self.player_files else tk.DISABLED)
        else:
            self.player_file_combo['values'] = []
            self.player_file_combo.set("Файлы не найдены")
            self.player_file_combo.config(state='disabled')
            self.play_button.config(state=tk.DISABLED)
    
    def on_player_file_selected(self, event=None):
        """Обработчик выбора файла в плеере"""
        if not PYGAME_AVAILABLE:
            messagebox.showwarning("Плеер недоступен", "pygame не установлен. Установите: pip install pygame")
            return
        
        selection = self.player_file_var.get()
        if selection and ":" in selection:
            label = selection.split(":")[0].strip()
            if hasattr(self, 'player_files') and label in self.player_files:
                self.current_audio_file = self.player_files[label]
                self.player_status_var.set(f"Выбран: {Path(self.current_audio_file).name}")
    
    def quick_play(self, file_type):
        """Быстрое воспроизведение файла по типу"""
        if not PYGAME_AVAILABLE:
            messagebox.showwarning("Плеер недоступен", "pygame не установлен. Установите: pip install pygame")
            return
        
        file_map = {
            'original': 'Оригинал',
            'vocals': 'Вокал',
            'minus': 'Минус',
            'final_track': 'Финальный трек'
        }
        
        if file_type in file_map and hasattr(self, 'player_files'):
            label = file_map[file_type]
            if label in self.player_files:
                self.current_audio_file = self.player_files[label]
                self.player_file_var.set(f"{label}: {Path(self.current_audio_file).name}")
                self.play_audio()
    
    def play_audio(self):
        """Воспроизведение аудио"""
        if not PYGAME_AVAILABLE:
            messagebox.showwarning("Плеер недоступен", "pygame не установлен. Установите: pip install pygame")
            return
        
        if not self.current_audio_file:
            # Пытаемся получить файл из выбранного в комбобоксе
            selection = self.player_file_var.get()
            if selection and ":" in selection:
                label = selection.split(":")[0].strip()
                if hasattr(self, 'player_files') and label in self.player_files:
                    self.current_audio_file = self.player_files[label]
                else:
                    messagebox.showwarning("Ошибка", "Выберите файл для воспроизведения")
                    return
            else:
                messagebox.showwarning("Ошибка", "Выберите файл для воспроизведения")
                return
        
        if not Path(self.current_audio_file).exists():
            messagebox.showerror("Ошибка", f"Файл не найден: {self.current_audio_file}")
            return
        
        try:
            if self.is_playing:
                pygame.mixer.music.unpause()
            else:
                pygame.mixer.music.load(self.current_audio_file)
                pygame.mixer.music.play()
                self.is_playing = True
            
            self.player_status_var.set(f"▶ Воспроизведение: {Path(self.current_audio_file).name}")
            self.play_button.config(state=tk.DISABLED)
            self.pause_button.config(state=tk.NORMAL)
            self.stop_button.config(state=tk.NORMAL)
            
            # Проверка окончания воспроизведения
            self.root.after(100, self.check_playback)
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось воспроизвести файл: {e}")
    
    def pause_audio(self):
        """Пауза воспроизведения"""
        if not PYGAME_AVAILABLE:
            return
        
        if self.is_playing:
            pygame.mixer.music.pause()
            self.player_status_var.set("⏸ Пауза")
            self.play_button.config(state=tk.NORMAL)
            self.pause_button.config(state=tk.DISABLED)
    
    def stop_audio(self):
        """Остановка воспроизведения"""
        if not PYGAME_AVAILABLE:
            return
        
        pygame.mixer.music.stop()
        self.is_playing = False
        self.player_status_var.set("⏹ Остановлено")
        self.play_button.config(state=tk.NORMAL)
        self.pause_button.config(state=tk.DISABLED)
        self.stop_button.config(state=tk.DISABLED)
    
    def check_playback(self):
        """Проверка состояния воспроизведения"""
        if not PYGAME_AVAILABLE:
            return
        
        if self.is_playing:
            if pygame.mixer.music.get_busy():
                self.root.after(100, self.check_playback)
            else:
                # Воспроизведение завершено
                self.is_playing = False
                self.player_status_var.set("✓ Воспроизведение завершено")
                self.play_button.config(state=tk.NORMAL)
                self.pause_button.config(state=tk.DISABLED)
                self.stop_button.config(state=tk.DISABLED)
    
    def refresh_files_list(self):
        """Обновление списка файлов"""
        self.files_listbox.delete(0, tk.END)
        
        if not self.output_dir.get():
            return
        
        output_path = Path(self.output_dir.get())
        if not output_path.exists():
            return
        
        # Добавляем оригинальный файл
        if self.input_file.get() and Path(self.input_file.get()).exists():
            self.files_listbox.insert(tk.END, f"🎵 Оригинал: {Path(self.input_file.get()).name}")
        
        # Добавляем файлы из результатов
        file_icons = {
            'vocals': '🎤',
            'minus': '🎹',
            'drums': '🥁',
            'bass': '🎸',
            'other': '🎺',
        }
        
        for source, path in self.output_files.items():
            if source in file_icons and Path(path).exists():
                icon = file_icons[source]
                filename = Path(path).name
                self.files_listbox.insert(tk.END, f"{icon} {source}: {filename}")
        
        # Добавляем текстовые файлы
        if output_path.exists():
            for txt_file in output_path.glob("*_transcription.txt"):
                self.files_listbox.insert(tk.END, f"📄 Транскрипция: {txt_file.name}")
    
    def on_file_list_select(self, event=None):
        """Обработчик выбора файла в списке"""
        selection = self.files_listbox.curselection()
        if not selection:
            return
        
        selected_text = self.files_listbox.get(selection[0])
        
        # Определяем путь к файлу
        if "Оригинал:" in selected_text:
            if self.input_file.get() and Path(self.input_file.get()).exists():
                self.current_audio_file = self.input_file.get()
                self.player_file_var.set(f"Оригинал: {Path(self.current_audio_file).name}")
                self.player_status_var.set(f"Выбран: {Path(self.current_audio_file).name}")
                # Активируем кнопки плеера
                self.play_button.config(state=tk.NORMAL)
        elif "Транскрипция:" in selected_text or "Перевод:" in selected_text:
            # Текстовый файл - открываем в блокноте
            filename = selected_text.split(":", 1)[1].strip()
            output_path = Path(self.output_dir.get())
            txt_file = output_path / filename
            if txt_file.exists():
                import subprocess
                import platform
                if platform.system() == "Windows":
                    os.startfile(txt_file)
                elif platform.system() == "Darwin":
                    subprocess.Popen(["open", str(txt_file)])
                else:
                    subprocess.Popen(["xdg-open", str(txt_file)])
        elif ":" in selected_text:
            # Ищем файл в output_files
            parts = selected_text.split(":", 1)
            if len(parts) == 2:
                # Извлекаем source из текста (например, "🎤 vocals: filename.wav")
                source_text = parts[0].strip()
                source = source_text.split()[-1] if source_text.split() else ""
                
                for key, path in self.output_files.items():
                    if key == source and Path(path).exists():
                        self.current_audio_file = path
                        self.player_file_var.set(f"{source}: {Path(path).name}")
                        self.player_status_var.set(f"Выбран: {Path(path).name}")
                        # Активируем кнопки плеера
                        self.play_button.config(state=tk.NORMAL)
                        break
    
    def open_output_folder(self):
        """Открытие папки с результатами"""
        if self.output_dir.get() and Path(self.output_dir.get()).exists():
            import subprocess
            import platform
            
            folder_path = Path(self.output_dir.get())
            if platform.system() == "Windows":
                os.startfile(folder_path)
            elif platform.system() == "Darwin":  # macOS
                subprocess.Popen(["open", str(folder_path)])
            else:  # Linux
                subprocess.Popen(["xdg-open", str(folder_path)])
        else:
            messagebox.showwarning("Предупреждение", "Папка с результатами не найдена")


def main():
    """Запуск GUI приложения"""
    root = tk.Tk()
    app = SeparatorGUI(root)
    root.mainloop()


if __name__ == '__main__':
    main()
