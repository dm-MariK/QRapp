#!/usr/bin/env python3
"""
QR-код: чтение и генерация (Tkinter).
Зависимости:
    pip install qrcode pillow opencv-python numpy pyzbar
ЛИБО из репозитория:
    sudo apt-get install python3-tk python3-pil python3-pil.imagetk python3-qrcode python3-opencv python3-numpy
ЛИБО в conda окружении:
    conda create -n qr -c conda-forge python=3.12 tk pillow numpy opencv qrcode pyzbar zbar
    conda activate qr
    python qr_app.py
Необязательно (галочка «Use pyzbar for bad images»):
    pyzbar + системная библиотека libzbar0 (sudo apt install libzbar0)
"""

from __future__ import annotations  # чтобы аннотации вида "str | None" работали на Python 3.7–3.9

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2
import numpy as np
import qrcode
from PIL import Image, ImageOps, ImageTk
import os

# pyzbar необязателен: если его (или libzbar) нет, галочка просто будет неактивна
try:
    from pyzbar.pyzbar import decode as zbar_decode, ZBarSymbol
    PYZBAR_AVAILABLE = True
except Exception:  # ImportError, а также ошибка поиска libzbar
    PYZBAR_AVAILABLE = False

PREVIEW_SIZE = 300  # размер области предпросмотра, px
IMAGE_TYPES = [
    ("Изображения", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
    ("Все файлы", "*.*"),
]
#SAVE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP"}
SAVE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP", ".gif": "GIF", ".webp": "WEBP"}

# Оформление полей tk.Text: заметное выделение и курсор
TEXT_STYLE = dict(
    selectbackground="#0a64d6",          # фон выделенного текста — синий
    selectforeground="white",            # цвет выделенного текста — белый
    inactiveselectbackground="#0a64d6",  # выделение не пропадает, когда поле теряет фокус
    insertbackground="black",            # цвет текстового курсора
    insertwidth=2,                       # толщина курсора, px
    insertofftime=400,                   # мигание: 400 мс выключен,
    insertontime=600,                    #          600 мс включён
    cursor="xterm",                      # указатель мыши над полем — «I-beam»
    undo=True,                           # Ctrl+Z / Ctrl+Shift+Z
)


# ---------- Логика ----------

def _fix_encoding(text: str) -> str:
    """Декодер иногда возвращает UTF-8 как latin-1 (кириллица превращается в «Ð¿Ñ...»)."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def decode_qr_cv2(pil_image: Image.Image) -> str | None:
    """Распознаёт QR-код через cv2.QRCodeDetector. Возвращает текст или None."""
    detector = cv2.QRCodeDetector()
    gray = np.array(pil_image.convert("L"))

    # 1-я попытка — как есть; 2-я — с белой рамкой (помогает, если код обрезан вплотную);
    # 3-я — увеличенная копия (помогает для маленьких картинок).
    candidates = [
        gray,
        cv2.copyMakeBorder(gray, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255),
        cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST),
    ]
    for img in candidates:
        text, _points, _ = detector.detectAndDecode(img)  # углы кода и выпрямленный код не нужны
        if text:
            return _fix_encoding(text)
    return None


def decode_qr_pyzbar(pil_image: Image.Image) -> str | None:
    """Распознаёт QR-код через pyzbar (ZBar). Возвращает текст или None."""
    if not PYZBAR_AVAILABLE:
        raise RuntimeError("pyzbar не установлен")
    gray = pil_image.convert("L")
    results = zbar_decode(gray, symbols=[ZBarSymbol.QRCODE])
    if not results:
        # повторная попытка с белой рамкой — как и для OpenCV
        bordered = ImageOps.expand(gray, border=40, fill=255)
        results = zbar_decode(bordered, symbols=[ZBarSymbol.QRCODE])
    if not results:
        return None
    data: bytes = results[0].data  # pyzbar возвращает байты
    try:
        return _fix_encoding(data.decode("utf-8"))
    except UnicodeDecodeError:
        return data.decode("latin-1")


def decode_qr(pil_image: Image.Image, use_pyzbar: bool = False) -> str | None:
    """Выбор декодера. С use_pyzbar сначала пробуем ZBar, затем OpenCV как запасной вариант."""
    if use_pyzbar and PYZBAR_AVAILABLE:
        text = decode_qr_pyzbar(pil_image)
        if text is not None:
            return text
    return decode_qr_cv2(pil_image)


def make_qr(text: str) -> Image.Image:
    """Генерирует QR-код для текста."""
    qr = qrcode.QRCode(
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr.add_data(text)
    qr.make(fit=True)
    return qr.make_image(fill_color="black", back_color="white").convert("RGB")


# ---------- GUI ----------

class QRApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("QR-коды: чтение и генерация")
        self.minsize(720, 480)

        self.loaded_image: Image.Image | None = None     # картинка на вкладке «Считать»
        self.generated_image: Image.Image | None = None
        # Ссылки на PhotoImage нужно хранить, иначе картинку удалит сборщик мусора
        self._read_photo = None
        self._gen_photo = None

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        notebook.add(self._build_read_tab(notebook), text="Считать QR")
        notebook.add(self._build_generate_tab(notebook), text="Создать QR")

    # --- Вкладка «Считать» ---
    def _build_read_tab(self, parent):
        frame = ttk.Frame(parent, padding=10)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)

        ttk.Button(frame, text="Открыть изображение…", command=self.open_image).grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.read_path_var = tk.StringVar(value="Файл не выбран")
        ttk.Label(frame, textvariable=self.read_path_var, foreground="gray").grid(
            row=0, column=1, sticky="w", padx=8, pady=(0, 8))

        # Левая панель: превью + галочка
        left = ttk.Frame(frame)
        left.grid(row=1, column=0, sticky="n")

        # row 0 — превью
        self.read_preview = self._make_preview(left)
        self.read_preview.grid(row=0, column=0)

        # row 1 — выбор декодера
        self.use_pyzbar = tk.BooleanVar(value=False)
        pyzbar_check = ttk.Checkbutton(left, text="Use pyzbar for bad images",
                                       variable=self.use_pyzbar,
                                       command=self.decode_loaded)  # сразу перераспознать
        pyzbar_check.grid(row=1, column=0, sticky="w", pady=(6, 0))
        if not PYZBAR_AVAILABLE:
            pyzbar_check.config(state="disabled", text="Use pyzbar (не установлен)")

        # row 2 — кнопки «Перечитать» и «Очистить» в одну строку
        read_buttons = ttk.Frame(left)
        read_buttons.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.reread_btn = ttk.Button(read_buttons, text="Перечитать",
                                     command=self.decode_loaded,
                                     state="disabled")  # станет активной после загрузки
        self.reread_btn.pack(side="left")
        ttk.Button(read_buttons, text="Очистить", command=self.clear_read).pack(
            side="left", padx=6)

        # Правая панель: распознанный текст
        right = ttk.Frame(frame)
        right.grid(row=1, column=1, sticky="nsew", padx=(10, 0))
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        ttk.Label(right, text="Распознанный текст:").grid(row=0, column=0, sticky="w")
        self.read_text = tk.Text(right, wrap="word", height=10, **TEXT_STYLE)
        self.read_text.grid(row=1, column=0, sticky="nsew")
        ttk.Button(right, text="Копировать", command=self.copy_decoded).grid(
            row=2, column=0, sticky="e", pady=(6, 0))
        return frame

    # --- Вкладка «Создать» ---
    def _build_generate_tab(self, parent):
        frame = ttk.Frame(parent, padding=10)
        frame.columnconfigure(0, weight=1)  # растягивается левая панель с текстом
        frame.rowconfigure(0, weight=1)

        # Левая панель: ввод текста
        left = ttk.Frame(frame)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        ttk.Label(left, text="Текст для QR-кода:").grid(row=0, column=0, sticky="w")
        self.gen_text = tk.Text(left, wrap="word", height=10, **TEXT_STYLE)
        self.gen_text.grid(row=1, column=0, sticky="nsew")

        # Правая панель: превью + кнопки
        right = ttk.Frame(frame)
        right.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        right.rowconfigure(2, weight=1)  # всё лишнее место по вертикали получает строка 2

        # row 0 — превью
        self.gen_preview = self._make_preview(right)
        self.gen_preview.grid(row=0, column=0)

        # row 1 — кнопки: Сгенерировать и Сохранить
        buttons = ttk.Frame(right)
        buttons.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(buttons, text="Сгенерировать", command=self.generate).pack(side="left")
        self.save_btn = ttk.Button(buttons, text="Сохранить…", command=self.save_image,
                                   state="disabled")
        self.save_btn.pack(side="left", padx=6)
        
        # # row 2: кнопка Очистить
        ttk.Button(right, text="Очистить", command=self.clear_gen_pan).grid(
                                row=2, column=0, sticky="sw", pady=(6, 0))
        return frame

    def _make_preview(self, parent):
        # Фиксированный квадрат под картинку
        box = tk.Frame(parent, width=PREVIEW_SIZE, height=PREVIEW_SIZE,
                       bg="white", relief="sunken", bd=1)
        box.pack_propagate(False)  # не ужиматься под размер содержимого
        label = tk.Label(box, bg="white", text="Нет изображения", fg="gray")
        label.pack(fill="both", expand=True)
        box.label = label
        return box

    @staticmethod
    def _to_photo(img: Image.Image) -> ImageTk.PhotoImage:
        preview = img.copy()
        preview.thumbnail((PREVIEW_SIZE - 10, PREVIEW_SIZE - 10), Image.NEAREST)
        return ImageTk.PhotoImage(preview)

    # --- Действия ---
    def open_image(self):
        path = filedialog.askopenfilename(title="Выберите изображение с QR-кодом",
                                          filetypes=IMAGE_TYPES)
        if not path:
            return
        try:
            img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось открыть файл:\n{e}")
            return

        self.loaded_image = img
        self.read_path_var.set(path)
        self._read_photo = self._to_photo(img)
        self.read_preview.label.config(image=self._read_photo, text="")
        self.reread_btn.config(state="normal")
        self.decode_loaded()

    def decode_loaded(self):
        """Распознаёт загруженную картинку (при открытии файла и по кнопке «Перечитать»)."""
        if self.loaded_image is None:
            return
        self.read_text.delete("1.0", "end")
        text = decode_qr(self.loaded_image, use_pyzbar=self.use_pyzbar.get())
        if text is None:
            messagebox.showwarning("Не найдено", "QR-код на изображении не распознан.")
        else:
            self.read_text.insert("1.0", text)

    def clear_read(self):
        """Сбрасывает вкладку «Считать»: картинку, превью, путь и распознанный текст."""
        self.loaded_image = None
        self._read_photo = None
        self.read_preview.label.config(image="", text="Нет изображения")
        self.read_path_var.set("Файл не выбран")
        self.read_text.delete("1.0", "end")
        self.reread_btn.config(state="disabled")  # перечитывать больше нечего

    def copy_decoded(self):
        text = self.read_text.get("1.0", "end-1c")
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)

    def generate(self):
        text = self.gen_text.get("1.0", "end-1c")
        if not text.strip():
            self.clear_gen()
            messagebox.showwarning("Пустой текст", "Введите текст для QR-кода.")
            return
        try:
            self.generated_image = make_qr(text)
        except Exception as e:  # например, слишком длинный текст
            self.clear_gen()
            messagebox.showerror("Ошибка", f"Не удалось создать QR-код:\n{e}")
            return
        self._gen_photo = self._to_photo(self.generated_image)
        self.gen_preview.label.config(image=self._gen_photo, text="")
        self.save_btn.config(state="normal")
    
    def clear_gen(self):
        self.generated_image = None
        self._gen_photo = None
        self.gen_preview.label.config(image="", text="Нет изображения")
        self.save_btn.config(state="disabled")  # nothing to save
        
    def clear_gen_pan(self):
        self.clear_gen()
        self.gen_text.delete("1.0", "end")

    #def save_image(self):
        #if self.generated_image is None:
            #return
        #path = filedialog.asksaveasfilename(
            #title="Сохранить QR-код", defaultextension=".png",
            #filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("BMP", "*.bmp")])
        #if not path:
            #return
        #try:
            #self.generated_image.save(path)
            #messagebox.showinfo("Готово", f"QR-код сохранён:\n{path}")
        #except Exception as e:
            #messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{e}")

    def save_image(self):
        if self.generated_image is None:
            return
        chosen = tk.StringVar(master=self, value="PNG")
        path = filedialog.asksaveasfilename(
            title="Сохранить QR-код",
            filetypes=[(name, "*" + ext) for ext, name in SAVE_FORMATS.items()],
            typevariable=chosen)            # сюда Tk запишет имя выбранного фильтра
        if not path:
            return
        #root, ext = os.path.splitext(path)
        ext = os.path.splitext(path)[1].lower()
        if ext in SAVE_FORMATS.keys():          # известное расширение — оно и задаёт формат
            fmt = SAVE_FORMATS[ext]
        else:                              # нет расширения или чужое (my.image.file)
            fmt = chosen.get() or "PNG"
            #print(fmt)
            path += "." + fmt.lower()      # qr.png, my.image.file.jpeg
        try:
            self.generated_image.save(path, format=fmt)
            messagebox.showinfo("Готово", f"QR-код сохранён:\n{path}")
        except Exception as e:
            messagebox.showerror("Ошибка", f"Не удалось сохранить файл:\n{e}")

if __name__ == "__main__":
    QRApp().mainloop()
