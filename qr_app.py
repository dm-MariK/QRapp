#!/usr/bin/env python3
"""
QR codes: reading and generation (Tkinter).
Dependencies:
    pip install qrcode pillow opencv-python numpy pyzbar
OR from the Ubuntu repositories:
    sudo apt-get install python3-tk python3-pil python3-pil.imagetk python3-qrcode python3-opencv python3-numpy
OR in a conda environment:
    conda create -n qr -c conda-forge python=3.12 tk pillow numpy opencv qrcode pyzbar zbar
    conda activate qr
    python qr_app.py
Optional (the "Use pyzbar for bad images" checkbox):
    pyzbar + the libzbar0 system library (sudo apt install libzbar0)
"""

from __future__ import annotations  # lets annotations like "str | None" work on Python 3.7–3.9

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import cv2
import numpy as np
import qrcode
from PIL import Image, ImageOps, ImageTk
import os

# pyzbar is optional: if it (or libzbar) is missing, the checkbox is simply disabled
try:
    from pyzbar.pyzbar import decode as zbar_decode, ZBarSymbol
    PYZBAR_AVAILABLE = True
except Exception:  # ImportError, or failure to locate libzbar
    PYZBAR_AVAILABLE = False

PREVIEW_SIZE = 300  # preview area size, px
IMAGE_TYPES = [
    ("Images", "*.png *.jpg *.jpeg *.bmp *.gif *.webp"),
    ("All files", "*.*"),
]
#SAVE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP"}
SAVE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".bmp": "BMP", ".gif": "GIF", ".webp": "WEBP"}

# tk.Text styling: clearly visible selection and cursor
TEXT_STYLE = dict(
    selectbackground="#0a64d6",          # selected text background: blue
    selectforeground="white",            # selected text color: white
    inactiveselectbackground="#0a64d6",  # selection stays visible when the field loses focus
    insertbackground="black",            # text cursor color
    insertwidth=2,                       # cursor width, px
    insertofftime=400,                   # blinking: off for 400 ms,
    insertontime=600,                    #           on for 600 ms
    cursor="xterm",                      # mouse pointer over the field: I-beam
    undo=True,                           # Ctrl+Z / Ctrl+Shift+Z
)


# ---------- Logic ----------

def _fix_encoding(text: str) -> str:
    """Decoders sometimes return UTF-8 as latin-1 (Cyrillic turns into "Ð¿Ñ...")."""
    try:
        return text.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return text


def decode_qr_cv2(pil_image: Image.Image) -> str | None:
    """Decode a QR code with cv2.QRCodeDetector. Returns the text or None."""
    detector = cv2.QRCodeDetector()
    gray = np.array(pil_image.convert("L"))

    # 1st attempt: as is; 2nd: with a white border (helps when the code is cropped tightly);
    # 3rd: an enlarged copy (helps with small images).
    candidates = [
        gray,
        cv2.copyMakeBorder(gray, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255),
        cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_NEAREST),
    ]
    for img in candidates:
        text, _points, _ = detector.detectAndDecode(img)  # code corners and the rectified code are not needed
        if text:
            return _fix_encoding(text)
    return None


def decode_qr_pyzbar(pil_image: Image.Image) -> str | None:
    """Decode a QR code with pyzbar (ZBar). Returns the text or None."""
    if not PYZBAR_AVAILABLE:
        raise RuntimeError("pyzbar is not installed")
    gray = pil_image.convert("L")
    results = zbar_decode(gray, symbols=[ZBarSymbol.QRCODE])
    if not results:
        # retry with a white border, same as for OpenCV
        bordered = ImageOps.expand(gray, border=40, fill=255)
        results = zbar_decode(bordered, symbols=[ZBarSymbol.QRCODE])
    if not results:
        return None
    data: bytes = results[0].data  # pyzbar returns bytes
    try:
        return _fix_encoding(data.decode("utf-8"))
    except UnicodeDecodeError:
        return data.decode("latin-1")


def decode_qr(pil_image: Image.Image, use_pyzbar: bool = False) -> str | None:
    """Choose the decoder. With use_pyzbar, try ZBar first, then OpenCV as a fallback."""
    if use_pyzbar and PYZBAR_AVAILABLE:
        text = decode_qr_pyzbar(pil_image)
        if text is not None:
            return text
    return decode_qr_cv2(pil_image)


def make_qr(text: str) -> Image.Image:
    """Generate a QR code for the text."""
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
        self.title("QR codes: read and generate")
        self.minsize(720, 480)

        self.loaded_image: Image.Image | None = None     # image on the "Read" tab
        self.generated_image: Image.Image | None = None
        # PhotoImage references must be kept, otherwise the garbage collector deletes the image
        self._read_photo = None
        self._gen_photo = None

        notebook = ttk.Notebook(self)
        notebook.pack(fill="both", expand=True, padx=8, pady=8)
        notebook.add(self._build_read_tab(notebook), text="Read QR")
        notebook.add(self._build_generate_tab(notebook), text="Create QR")

    # --- "Read" tab ---
    def _build_read_tab(self, parent):
        frame = ttk.Frame(parent, padding=10)
        frame.columnconfigure(1, weight=1)
        frame.rowconfigure(1, weight=1)

        ttk.Button(frame, text="Open image…", command=self.open_image).grid(
            row=0, column=0, sticky="w", pady=(0, 8))
        self.read_path_var = tk.StringVar(value="No file selected")
        ttk.Label(frame, textvariable=self.read_path_var, foreground="gray").grid(
            row=0, column=1, sticky="w", padx=8, pady=(0, 8))

        # Left panel: preview + checkbox
        left = ttk.Frame(frame)
        left.grid(row=1, column=0, sticky="n")

        # row 0: preview
        self.read_preview = self._make_preview(left)
        self.read_preview.grid(row=0, column=0)

        # row 1: decoder choice
        self.use_pyzbar = tk.BooleanVar(value=False)
        pyzbar_check = ttk.Checkbutton(left, text="Use pyzbar for bad images",
                                       variable=self.use_pyzbar,
                                       command=self.decode_loaded)  # re-decode immediately
        pyzbar_check.grid(row=1, column=0, sticky="w", pady=(6, 0))
        if not PYZBAR_AVAILABLE:
            pyzbar_check.config(state="disabled", text="Use pyzbar (not installed)")

        # row 2: "Re-read" and "Clear" buttons in one row
        read_buttons = ttk.Frame(left)
        read_buttons.grid(row=2, column=0, sticky="w", pady=(6, 0))
        self.reread_btn = ttk.Button(read_buttons, text="Re-read",
                                     command=self.decode_loaded,
                                     state="disabled")  # enabled after an image is loaded
        self.reread_btn.pack(side="left")
        ttk.Button(read_buttons, text="Clear", command=self.clear_read).pack(
            side="left", padx=6)

        # Right panel: decoded text
        right = ttk.Frame(frame)
        right.grid(row=1, column=1, sticky="nsew", padx=(10, 0))
        right.rowconfigure(1, weight=1)
        right.columnconfigure(0, weight=1)
        ttk.Label(right, text="Decoded text:").grid(row=0, column=0, sticky="w")
        self.read_text = tk.Text(right, wrap="word", height=10, **TEXT_STYLE)
        self.read_text.grid(row=1, column=0, sticky="nsew")
        ttk.Button(right, text="Copy", command=self.copy_decoded).grid(
            row=2, column=0, sticky="e", pady=(6, 0))
        return frame

    # --- "Create" tab ---
    def _build_generate_tab(self, parent):
        frame = ttk.Frame(parent, padding=10)
        frame.columnconfigure(0, weight=1)  # the left text panel stretches
        frame.rowconfigure(0, weight=1)

        # Left panel: text input
        left = ttk.Frame(frame)
        left.grid(row=0, column=0, sticky="nsew")
        left.rowconfigure(1, weight=1)
        left.columnconfigure(0, weight=1)

        ttk.Label(left, text="Text for the QR code:").grid(row=0, column=0, sticky="w")
        self.gen_text = tk.Text(left, wrap="word", height=10, **TEXT_STYLE)
        self.gen_text.grid(row=1, column=0, sticky="nsew")

        # Right panel: preview + buttons
        right = ttk.Frame(frame)
        right.grid(row=0, column=1, sticky="ns", padx=(10, 0))
        right.rowconfigure(2, weight=1)  # всё лишнее место по вертикали получает строка 2

        # row 0: preview
        self.gen_preview = self._make_preview(right)
        self.gen_preview.grid(row=0, column=0)

        # row 1: buttons: Generate and Save
        buttons = ttk.Frame(right)
        buttons.grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Button(buttons, text="Generate", command=self.generate).pack(side="left")
        self.save_btn = ttk.Button(buttons, text="Save…", command=self.save_image,
                                   state="disabled")
        self.save_btn.pack(side="left", padx=6)
        
        # # row 2: Clear button
        ttk.Button(right, text="Clear", command=self.clear_gen_pan).grid(
                                row=2, column=0, sticky="sw", pady=(6, 0))
        return frame

    def _make_preview(self, parent):
        # Fixed-size square for the image
        box = tk.Frame(parent, width=PREVIEW_SIZE, height=PREVIEW_SIZE,
                       bg="white", relief="sunken", bd=1)
        box.pack_propagate(False)  # don't shrink to fit the content
        label = tk.Label(box, bg="white", text="No image", fg="gray")
        label.pack(fill="both", expand=True)
        box.label = label
        return box

    @staticmethod
    def _to_photo(img: Image.Image) -> ImageTk.PhotoImage:
        preview = img.copy()
        preview.thumbnail((PREVIEW_SIZE - 10, PREVIEW_SIZE - 10), Image.NEAREST)
        return ImageTk.PhotoImage(preview)

    # --- Actions ---
    def open_image(self):
        path = filedialog.askopenfilename(title="Select an image with a QR code",
                                          filetypes=IMAGE_TYPES)
        if not path:
            return
        try:
            img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
        except Exception as e:
            messagebox.showerror("Error", f"Could not open the file:\n{e}")
            return

        self.loaded_image = img
        self.read_path_var.set(path)
        self._read_photo = self._to_photo(img)
        self.read_preview.label.config(image=self._read_photo, text="")
        self.reread_btn.config(state="normal")
        self.decode_loaded()

    def decode_loaded(self):
        """Decode the loaded image (on file open and via the "Re-read" button)."""
        if self.loaded_image is None:
            return
        self.read_text.delete("1.0", "end")
        text = decode_qr(self.loaded_image, use_pyzbar=self.use_pyzbar.get())
        if text is None:
            messagebox.showwarning("Not found", "No QR code was recognized in the image.")
        else:
            self.read_text.insert("1.0", text)

    def clear_read(self):
        """Reset the "Read" tab: image, preview, path and decoded text."""
        self.loaded_image = None
        self._read_photo = None
        self.read_preview.label.config(image="", text="No image")
        self.read_path_var.set("No file selected")
        self.read_text.delete("1.0", "end")
        self.reread_btn.config(state="disabled")  # nothing left to re-read

    def copy_decoded(self):
        text = self.read_text.get("1.0", "end-1c")
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)

    def generate(self):
        text = self.gen_text.get("1.0", "end-1c")
        if not text.strip():
            self.clear_gen()
            messagebox.showwarning("Empty text", "Enter text for the QR code.")
            return
        try:
            self.generated_image = make_qr(text)
        except Exception as e:  # e.g. the text is too long
            self.clear_gen()
            messagebox.showerror("Error", f"Could not create the QR code:\n{e}")
            return
        self._gen_photo = self._to_photo(self.generated_image)
        self.gen_preview.label.config(image=self._gen_photo, text="")
        self.save_btn.config(state="normal")
    
    def clear_gen(self):
        self.generated_image = None
        self._gen_photo = None
        self.gen_preview.label.config(image="", text="No image")
        self.save_btn.config(state="disabled")  # nothing to save
        
    def clear_gen_pan(self):
        self.clear_gen()
        self.gen_text.delete("1.0", "end")

    #def save_image(self):
        #if self.generated_image is None:
            #return
        #path = filedialog.asksaveasfilename(
            #title="Save QR code", defaultextension=".png",
            #filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("BMP", "*.bmp")])
        #if not path:
            #return
        #try:
            #self.generated_image.save(path)
            #messagebox.showinfo("Done", f"QR code saved:\n{path}")
        #except Exception as e:
            #messagebox.showerror("Error", f"Could not save the file:\n{e}")

    def save_image(self):
        if self.generated_image is None:
            return
        chosen = tk.StringVar(master=self, value="PNG")
        path = filedialog.asksaveasfilename(
            title="Save QR code",
            filetypes=[(name, "*" + ext) for ext, name in SAVE_FORMATS.items()],
            typevariable=chosen)            # Tk writes the selected filter name here
        if not path:
            return
        #root, ext = os.path.splitext(path)
        ext = os.path.splitext(path)[1].lower()
        if ext in SAVE_FORMATS.keys():          # known extension: it defines the format
            fmt = SAVE_FORMATS[ext]
        else:                              # no extension or an unknown one (my.image.file)
            fmt = chosen.get() or "PNG"
            #print(fmt)
            path += "." + fmt.lower()      # qr.png, my.image.file.jpeg
        try:
            self.generated_image.save(path, format=fmt)
            messagebox.showinfo("Done", f"QR code saved:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"Could not save the file:\n{e}")

if __name__ == "__main__":
    QRApp().mainloop()
