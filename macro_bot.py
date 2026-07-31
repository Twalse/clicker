import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import keyboard
import threading
import time
import sys

class MacroApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Продвинутый Макрос-бот")
        self.root.geometry("550x520")
        self.root.resizable(False, False)

        # --- Внутренние переменные состояния ---
        self.filepath = ""
        self.macros = []        # Список списков клавиш (каждая строка из файла)
        self.current_line = 0   # Индекс текущего макроса (для продолжения с места остановки)

        self.running = False    # Статус работы макроса
        self.current_start_hotkey = ""
        self.current_stop_hotkey = ""

        # Настройка интерфейса
        self.setup_ui()

        # Запуск фонового потока для выполнения нажатий
        self.macro_thread = threading.Thread(target=self.macro_worker, daemon=True)
        self.macro_thread.start()

        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def setup_ui(self):
        # 1. Блок выбора файла
        file_frame = tk.Frame(self.root)
        file_frame.pack(pady=10, fill=tk.X, padx=15)

        tk.Button(file_frame, text="Выбрать TXT файл", command=self.choose_file, width=20).pack(side=tk.LEFT)
        self.file_label = tk.Label(file_frame, text="Файл не выбран", fg="gray")
        self.file_label.pack(side=tk.LEFT, padx=10)

        # 2. Блок настройки горячих клавиш
        hotkey_frame = tk.Frame(self.root)
        hotkey_frame.pack(pady=5, fill=tk.X, padx=15)

        tk.Label(hotkey_frame, text="Старт:").pack(side=tk.LEFT)
        self.start_hotkey_var = tk.StringVar(value="Home")
        self.start_hotkey_entry = ttk.Combobox(
            hotkey_frame,
            textvariable=self.start_hotkey_var,
            values=["Home", "End", "Insert", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
            width=8
        )
        self.start_hotkey_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(hotkey_frame, text="Стоп:").pack(side=tk.LEFT, padx=(15, 0))
        self.stop_hotkey_var = tk.StringVar(value="End")
        self.stop_hotkey_entry = ttk.Combobox(
            hotkey_frame,
            textvariable=self.stop_hotkey_var,
            values=["Home", "End", "Insert", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
            width=8
        )
        self.stop_hotkey_entry.pack(side=tk.LEFT, padx=5)

        tk.Button(hotkey_frame, text="Применить", command=self.apply_hotkeys).pack(side=tk.LEFT, padx=15)

        # 3. Блок настроек режима
        mode_frame = tk.LabelFrame(self.root, text="Настройки режима")
        mode_frame.pack(pady=10, fill=tk.X, padx=15, ipady=5)

        tk.Label(mode_frame, text="Строк за один старт:").grid(row=0, column=0, padx=10, pady=5, sticky="e")
        self.batch_size_var = tk.StringVar(value="3")
        self.batch_size_cb = ttk.Combobox(
            mode_frame,
            textvariable=self.batch_size_var,
            values=["1", "2", "3"],
            state="readonly",
            width=5
        )
        self.batch_size_cb.grid(row=0, column=1, padx=5, pady=5, sticky="w")

        self.always_on_top_var = tk.BooleanVar(value=False)
        self.topmost_cb = tk.Checkbutton(
            mode_frame,
            text="Поверх всех окон",
            variable=self.always_on_top_var,
            command=self.toggle_topmost
        )
        self.topmost_cb.grid(row=0, column=2, padx=20, pady=5, sticky="w")

        self.enter_after_line_var = tk.BooleanVar(value=False)
        self.enter_cb = tk.Checkbutton(
            mode_frame,
            text="Нажимать ENTER после каждой строки",
            variable=self.enter_after_line_var
        )
        self.enter_cb.grid(row=1, column=0, columnspan=3, padx=10, pady=0, sticky="w")

        # 4. Блок задержек
        delay_frame = tk.LabelFrame(self.root, text="Задержки (в миллисекундах)")
        delay_frame.pack(pady=10, fill=tk.X, padx=15, ipady=5)

        tk.Label(delay_frame, text="Между клавишами:").grid(row=0, column=0, padx=10, pady=5, sticky="e")
        self.delay_keys_var = tk.StringVar(value="100")
        tk.Entry(delay_frame, textvariable=self.delay_keys_var, width=8).grid(row=0, column=1, padx=5, pady=5)

        tk.Label(delay_frame, text="Между строками:").grid(row=0, column=2, padx=10, pady=5, sticky="e")
        self.delay_lines_var = tk.StringVar(value="300")
        tk.Entry(delay_frame, textvariable=self.delay_lines_var, width=8).grid(row=0, column=3, padx=5, pady=5)

        tk.Label(delay_frame, text="Перед макросом:").grid(row=1, column=0, padx=10, pady=5, sticky="e")
        self.delay_macro_var = tk.StringVar(value="0")
        tk.Entry(delay_frame, textvariable=self.delay_macro_var, width=8).grid(row=1, column=1, padx=5, pady=5)

        # 5. Блок памяти макроса (где остановились)
        memory_frame = tk.Frame(self.root)
        memory_frame.pack(pady=10, fill=tk.X, padx=15)

        tk.Label(memory_frame, text="Память (следующая строка):").pack(side=tk.LEFT)
        self.memory_label = tk.Label(memory_frame, text="Нет данных", fg="blue", font=("Arial", 10, "bold"))
        self.memory_label.pack(side=tk.LEFT, padx=10)

        # 6. Статусная строка
        status_frame = tk.Frame(self.root)
        status_frame.pack(pady=10, fill=tk.X, padx=15)

        self.status_label = tk.Label(status_frame, text="Остановлен", font=("Arial", 12, "bold"), fg="red")
        self.status_label.pack()

    def toggle_topmost(self):
        """Включает или выключает режим поверх всех окон."""
        self.root.attributes("-topmost", self.always_on_top_var.get())

    def choose_file(self):
        """Открывает диалог выбора файла и загружает макросы."""
        path = filedialog.askopenfilename(filetypes=[("Text Files", "*.txt")])
        if path:
            self.filepath = path
            self.file_label.config(text=path.split('/')[-1])
            self.load_macros()

    def load_macros(self):
        """Парсит TXT файл, очищает от пробелов и пустых строк."""
        self.macros = []
        self.current_line = 0

        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue

                    keys = [k.strip() for k in line.split(',')]
                    keys = [k for k in keys if k]

                    if keys:
                        self.macros.append(keys)

            if not self.macros:
                messagebox.showwarning("Внимание", "Файл пуст или не содержит корректных макросов.")
                self.file_label.config(text="Файл пуст")
                self.update_memory("Нет данных")
            else:
                self.running = False
                self.update_status("Остановлен", "red")
                self.update_memory(f"Строка 1 из {len(self.macros)}")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{e}")

    def apply_hotkeys(self):
        """Устанавливает глобальные хуки на старт и стоп."""
        start_hk = self.start_hotkey_var.get().strip()
        stop_hk = self.stop_hotkey_var.get().strip()

        if not start_hk or not stop_hk:
            messagebox.showwarning("Внимание", "Укажите обе горячие клавиши.")
            return
        if start_hk.lower() == stop_hk.lower():
            messagebox.showwarning("Внимание", "Клавиши старта и стопа должны различаться.")
            return

        # Удаляем предыдущие бинды
        if self.current_start_hotkey:
            try: keyboard.remove_hotkey(self.current_start_hotkey)
            except Exception: pass
        if self.current_stop_hotkey:
            try: keyboard.remove_hotkey(self.current_stop_hotkey)
            except Exception: pass

        try:
            keyboard.add_hotkey(start_hk, self.start_macro)
            self.current_start_hotkey = start_hk

            keyboard.add_hotkey(stop_hk, self.stop_macro)
            self.current_stop_hotkey = stop_hk

            messagebox.showinfo("Успех", f"Старт: '{start_hk}', Стоп: '{stop_hk}' установлены.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось установить клавиши:\n{e}")

    def start_macro(self):
        """Запуск выполнения (выполняется выбранное количество строк)."""
        if not self.macros:
            return
        if not self.running:
            self.running = True

    def stop_macro(self):
        """Принудительная остановка макроса."""
        if self.running:
            self.running = False
            self.update_status("Остановлен пользователем", "red")
            self.update_memory(f"Очередь: Строка {self.current_line + 1} из {len(self.macros)}")

    def update_status(self, text, color):
        """Потокобезопасное обновление статуса."""
        self.root.after(0, lambda: self.status_label.config(text=text, fg=color))

    def update_memory(self, text):
        """Потокобезопасное обновление памяти (какая строка будет следующей)."""
        self.root.after(0, lambda: self.memory_label.config(text=text))

    def smart_sleep(self, delay_s):
        """Умный сон с возможностью мгновенного прерывания."""
        if delay_s <= 0:
            return
        steps = int(delay_s / 0.01)
        rem = delay_s % 0.01
        for _ in range(steps):
            if not self.running: return
            time.sleep(0.01)
        if self.running and rem > 0:
            time.sleep(rem)

    def macro_worker(self):
        """Фоновый поток выполнения макросов."""
        while True:
            if self.running:
                # Читаем настройки из UI
                try: delay_keys_s = int(self.delay_keys_var.get()) / 1000.0
                except ValueError: delay_keys_s = 0.1

                try: delay_lines_s = int(self.delay_lines_var.get()) / 1000.0
                except ValueError: delay_lines_s = 0.3

                try: delay_macro_s = int(self.delay_macro_var.get()) / 1000.0
                except ValueError: delay_macro_s = 0.0

                try: lines_to_execute = int(self.batch_size_var.get())
                except ValueError: lines_to_execute = 1

                press_enter = self.enter_after_line_var.get()

                # Задержка перед запуском всего макроса (очереди строк)
                if delay_macro_s > 0 and self.running:
                    self.update_status("Ожидание перед стартом...", "orange")
                    self.smart_sleep(delay_macro_s)

                executed_lines = 0

                while executed_lines < lines_to_execute and self.running:
                    if not self.macros:
                        self.running = False
                        break

                    sequence = self.macros[self.current_line]

                    # Обновляем UI
                    self.update_status(f"Работает. Строка №{self.current_line + 1}", "green")
                    self.update_memory(f"Текущая: {self.current_line + 1} из {len(self.macros)}")

                    for key in sequence:
                        if not self.running:
                            break
                        try:
                            keyboard.send(key)
                        except Exception as e:
                            print(f"Ошибка при нажатии '{key}': {e}")

                        self.smart_sleep(delay_keys_s)

                    if not self.running:
                        break

                    # Нажатие ENTER после строки, если включено
                    if press_enter and self.running:
                        try:
                            keyboard.send('enter')
                        except Exception:
                            pass
                        self.smart_sleep(delay_keys_s)

                    # Переход к следующей строке с зацикливанием
                    self.current_line = (self.current_line + 1) % len(self.macros)
                    executed_lines += 1

                    # Задержка между строками (если предстоит еще строка)
                    if executed_lines < lines_to_execute and self.running:
                        self.smart_sleep(delay_lines_s)

                # После выполнения нужного числа строк макрос автоматически останавливается
                if self.running:
                    self.running = False
                    self.update_status(f"Выполнено {executed_lines} строк. Остановлен", "blue")
                    self.update_memory(f"Очередь: Строка {self.current_line + 1} из {len(self.macros)}")

            else:
                time.sleep(0.05)

    def on_close(self):
        """Закрытие приложения."""
        self.running = False
        try:
            if self.current_start_hotkey: keyboard.remove_hotkey(self.current_start_hotkey)
            if self.current_stop_hotkey: keyboard.remove_hotkey(self.current_stop_hotkey)
        except Exception:
            pass
        self.root.destroy()
        sys.exit()

if __name__ == "__main__":
    root = tk.Tk()
    app = MacroApp(root)
    root.mainloop()