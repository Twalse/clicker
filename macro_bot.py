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
        self.root.geometry("450x350")
        self.root.resizable(False, False)

        # --- Внутренние переменные состояния ---
        self.filepath = ""
        self.macros = []        # Список списков клавиш (каждая строка из файла)
        self.all_keys = []      # Все клавиши из файла подряд (для обычного режима)
        self.current_line = 0   # Индекс текущего макроса (для цикличного режима)

        self.running = False    # Статус работы макроса
        self.current_hotkey = "" # Текущая установленная горячая клавиша

        # Настройка интерфейса
        self.setup_ui()

        # Запуск фонового потока для выполнения нажатий
        # Daemon-поток завершится автоматически при закрытии программы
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

        # 2. Блок настройки горячей клавиши
        hotkey_frame = tk.Frame(self.root)
        hotkey_frame.pack(pady=10, fill=tk.X, padx=15)

        tk.Label(hotkey_frame, text="Горячая клавиша:").pack(side=tk.LEFT)
        self.hotkey_var = tk.StringVar(value="Home")
        # Combobox позволяет как выбрать из списка, так и вписать свою клавишу
        self.hotkey_entry = ttk.Combobox(
            hotkey_frame,
            textvariable=self.hotkey_var,
            values=["Home", "End", "Insert", "F5", "F6", "F7", "F8", "F9", "F10", "F11", "F12"],
            width=15
        )
        self.hotkey_entry.pack(side=tk.LEFT, padx=10)
        tk.Button(hotkey_frame, text="Применить", command=self.apply_hotkey).pack(side=tk.LEFT)

        # 3. Блок выбора режима работы
        mode_frame = tk.Frame(self.root)
        mode_frame.pack(pady=10, fill=tk.X, padx=15)

        tk.Label(mode_frame, text="Режим работы:").pack(side=tk.LEFT)
        self.mode_var = tk.StringVar(value="Обычный (по порядку)")
        self.mode_cb = ttk.Combobox(
            mode_frame,
            textvariable=self.mode_var,
            values=["Обычный (по порядку)", "Перебор макросов (цикличный)"],
            state="readonly",
            width=30
        )
        self.mode_cb.pack(side=tk.LEFT, padx=10)

        # 4. Блок настройки задержки
        delay_frame = tk.Frame(self.root)
        delay_frame.pack(pady=10, fill=tk.X, padx=15)

        tk.Label(delay_frame, text="Задержка между нажатиями (мс):").pack(side=tk.LEFT)
        self.delay_var = tk.StringVar(value="100")
        tk.Entry(delay_frame, textvariable=self.delay_var, width=10).pack(side=tk.LEFT, padx=10)

        # 5. Статусная строка
        status_frame = tk.Frame(self.root)
        status_frame.pack(pady=25, fill=tk.X, padx=15)

        self.status_label = tk.Label(status_frame, text="Остановлен", font=("Arial", 12, "bold"), fg="red")
        self.status_label.pack()

    def choose_file(self):
        """Открывает диалог выбора файла и загружает макросы."""
        path = filedialog.askopenfilename(filetypes=[("Text Files", "*.txt")])
        if path:
            self.filepath = path
            # Показываем только имя файла, а не весь путь
            self.file_label.config(text=path.split('/')[-1])
            self.load_macros()

    def load_macros(self):
        """Парсит TXT файл, очищает от пробелов и пустых строк."""
        self.macros = []
        self.all_keys = []
        self.current_line = 0

        try:
            with open(self.filepath, 'r', encoding='utf-8') as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue  # Игнорируем пустые строки

                    # Разбиваем строку по запятой и убираем пробелы у каждой клавиши
                    keys = [k.strip() for k in line.split(',')]
                    # Отфильтровываем случайно образовавшиеся пустые элементы
                    keys = [k for k in keys if k]

                    if keys:
                        self.macros.append(keys)
                        self.all_keys.extend(keys)

            if not self.macros:
                messagebox.showwarning("Внимание", "Файл пуст или не содержит корректных макросов.")
                self.file_label.config(text="Файл пуст")
            else:
                # Сбрасываем статус, если файл успешно загружен
                self.running = False
                self.update_status("Остановлен", "red")

        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось прочитать файл:\n{e}")

    def apply_hotkey(self):
        """Устанавливает глобальный хук на указанную клавишу."""
        hotkey = self.hotkey_var.get().strip()
        if not hotkey:
            messagebox.showwarning("Внимание", "Укажите горячую клавишу.")
            return

        # Удаляем предыдущий бинд, если он был
        if self.current_hotkey:
            try:
                keyboard.remove_hotkey(self.current_hotkey)
            except Exception:
                pass

        try:
            # Привязываем функцию toggle_macro к новой кнопке
            keyboard.add_hotkey(hotkey, self.toggle_macro)
            self.current_hotkey = hotkey
            messagebox.showinfo("Успех", f"Горячая клавиша '{hotkey}' успешно установлена.")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось установить горячую клавишу (возможно неверное название):\n{e}")

    def toggle_macro(self):
        """Функция-переключатель, вызываемая при нажатии горячей клавиши."""
        if not self.macros:
            return  # Если файл не загружен, ничего не делаем

        self.running = not self.running

        if self.running:
            # Макрос запускается
            mode = self.mode_var.get()
            if "Перебор" in mode:
                self.update_status(f"Работает. Активен макрос №{self.current_line + 1}", "green")
            else:
                self.update_status("Работает. Обычный режим", "green")
        else:
            # Макрос останавливается
            self.update_status("Остановлен", "red")

            mode = self.mode_var.get()
            if "Перебор" in mode:
                # Если режим цикличный, при остановке переключаемся на следующую строку макроса
                self.current_line = (self.current_line + 1) % len(self.macros)

    def update_status(self, text, color):
        """Потокобезопасное обновление статусного текста в GUI."""
        # Используем after для обновления UI из других потоков
        self.root.after(0, lambda: self.status_label.config(text=text, fg=color))

    def macro_worker(self):
        """Фоновый поток, который выполняет нажатия клавиш, пока self.running == True."""
        while True:
            if self.running:
                # Получаем текущую задержку (с обработкой ошибок ввода)
                try:
                    delay_ms = int(self.delay_var.get())
                    delay_s = delay_ms / 1000.0
                except ValueError:
                    delay_s = 0.1 # Значение по умолчанию, если ввели не число

                mode = self.mode_var.get()

                # Определяем, какую последовательность клавиш нажимать
                if "Обычный" in mode:
                    sequence = self.all_keys
                else:
                    sequence = self.macros[self.current_line]

                # Проходим по последовательности
                for key in sequence:
                    if not self.running:
                        break  # Прерываем цикл, если горячую клавишу нажали повторно

                    try:
                        keyboard.send(key) # Отправляем нажатие
                    except Exception as e:
                        print(f"Ошибка при нажатии клавиши '{key}': {e}")

                    # Имплементация "умного" сна (дробим паузу, чтобы моментально реагировать на остановку)
                    steps = int(delay_s / 0.01)
                    rem = delay_s % 0.01
                    for _ in range(steps):
                        if not self.running: break
                        time.sleep(0.01)

                    if self.running and rem > 0:
                        time.sleep(rem)
            else:
                # Если макрос выключен, поток просто ждет
                time.sleep(0.05)

    def on_close(self):
        """Корректное закрытие приложения и снятие глобальных хуков."""
        self.running = False
        try:
            if self.current_hotkey:
                keyboard.remove_hotkey(self.current_hotkey)
        except Exception:
            pass
        self.root.destroy()
        sys.exit()

if __name__ == "__main__":
    root = tk.Tk()
    app = MacroApp(root)
    root.mainloop()