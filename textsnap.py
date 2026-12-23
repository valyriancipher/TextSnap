"""TextSnap — Offline Screen-to-Text OCR Utility.

Capture any region of your screen or open an image file and extract text
locally without uploading screenshots to the internet.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageGrab

APP_NAME = "TextSnap"
APP_VERSION = "1.0.0"

_RAPID_OCR = None


def detect_ocr_engine() -> str:
    """Return available local OCR engine name ('rapidocr', 'tesseract', or 'none')."""
    try:
        import rapidocr_onnxruntime  # noqa: F401
        return "rapidocr"
    except ImportError:
        pass
    if shutil.which("tesseract"):
        return "tesseract"
    return "none"


def extract_text_from_image(image: Image.Image) -> str:
    """Run local OCR on a PIL Image using RapidOCR or Tesseract."""
    global _RAPID_OCR
    engine = detect_ocr_engine()

    if engine == "rapidocr":
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR

        if _RAPID_OCR is None:
            _RAPID_OCR = RapidOCR()
        result, _ = _RAPID_OCR(np.array(image.convert("RGB")))
        if not result:
            return ""
        return "\n".join(line[1] for line in result if len(line) >= 2)

    if engine == "tesseract":
        with tempfile.TemporaryDirectory() as td:
            img_path = Path(td) / "crop.png"
            image.save(img_path, "PNG")
            proc = subprocess.run(
                ["tesseract", str(img_path), "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
            )
            if proc.returncode != 0:
                raise RuntimeError(proc.stderr.strip() or "Tesseract failed.")
            return proc.stdout.strip()

    raise RuntimeError(
        "No local OCR engine found.\n\n"
        "Install one of:\n"
        "  pip install rapidocr-onnxruntime\n"
        "or install Tesseract OCR for Windows."
    )


class RegionSelector:
    """Full-screen translucent overlay for dragging a capture rectangle."""

    def __init__(self, parent: tk.Tk, on_selected) -> None:
        self.on_selected = on_selected
        self.start_x = 0
        self.start_y = 0
        self.rect_id = None

        self.win = tk.Toplevel(parent)
        self.win.attributes("-fullscreen", True)
        self.win.attributes("-alpha", 0.28)
        self.win.attributes("-topmost", True)
        self.win.configure(bg="#111827", cursor="crosshair")

        self.canvas = tk.Canvas(self.win, bg="#111827", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.canvas.bind("<ButtonPress-1>", self._on_press)
        self.canvas.bind("<B1-Motion>", self._on_drag)
        self.canvas.bind("<ButtonRelease-1>", self._on_release)
        self.win.bind("<Escape>", lambda _e: self._cancel())

    def _on_press(self, event) -> None:
        self.start_x, self.start_y = event.x_root, event.y_root
        self.rect_id = self.canvas.create_rectangle(
            event.x, event.y, event.x, event.y,
            outline="#0067c0", width=2, fill="#ffffff", stipple="gray25"
        )

    def _on_drag(self, event) -> None:
        if self.rect_id is not None:
            self.canvas.coords(
                self.rect_id,
                self.start_x - self.win.winfo_rootx(),
                self.start_y - self.win.winfo_rooty(),
                event.x,
                event.y,
            )

    def _on_release(self, event) -> None:
        x1, y1 = min(self.start_x, event.x_root), min(self.start_y, event.y_root)
        x2, y2 = max(self.start_x, event.x_root), max(self.start_y, event.y_root)
        self.win.destroy()
        if (x2 - x1) >= 8 and (y2 - y1) >= 8:
            self.on_selected((x1, y1, x2, y2))
        else:
            self.on_selected(None)

    def _cancel(self) -> None:
        self.win.destroy()
        self.on_selected(None)


class TextSnapApp:
    BG = "#f3f3f3"

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title(f"{APP_NAME} {APP_VERSION}")
        self.root.geometry("680x480")
        self.root.minsize(540, 380)
        self.root.configure(bg=self.BG)

        self._build_ui()

    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("vista")
        except tk.TclError:
            style.theme_use("clam")

        toolbar = ttk.Frame(self.root, padding=(12, 10, 12, 6))
        toolbar.pack(fill="x")
        ttk.Button(toolbar, text="Capture Region (Ctrl+Shift+S)", command=self._start_capture).pack(side="left")
        ttk.Button(toolbar, text="Open Image...", command=self._open_image).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Paste Image (Ctrl+V)", command=self._paste_image).pack(side="left")

        self.auto_copy_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(toolbar, text="Auto-copy text", variable=self.auto_copy_var).pack(side="right")

        editor_frame = ttk.Frame(self.root, padding=(12, 4))
        editor_frame.pack(fill="both", expand=True)

        self.text_box = tk.Text(
            editor_frame, wrap="word", font=("Consolas", 10),
            bg="#ffffff", fg="#111827", relief="solid", borderwidth=1, padx=10, pady=8
        )
        sb = ttk.Scrollbar(editor_frame, orient="vertical", command=self.text_box.yview)
        self.text_box.configure(yscrollcommand=sb.set)
        self.text_box.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        actions = ttk.Frame(self.root, padding=(12, 6, 12, 8))
        actions.pack(fill="x")
        ttk.Button(actions, text="Copy All", command=self._copy_text).pack(side="left")
        ttk.Button(actions, text="Save .txt...", command=self._save_text).pack(side="left", padx=6)
        ttk.Button(actions, text="Clear", command=lambda: self.text_box.delete("1.0", "end")).pack(side="left")

        engine = detect_ocr_engine()
        eng_lbl = f"OCR Engine: {engine}" if engine != "none" else "OCR Engine: Not installed (pip install rapidocr-onnxruntime)"
        self.status_var = tk.StringVar(value=eng_lbl)
        ttk.Label(self.root, textvariable=self.status_var, relief="sunken", anchor="w", padding=(10, 3)).pack(fill="x", side="bottom")

        self.root.bind("<Control-Shift-S>", lambda _e: self._start_capture())
        self.root.bind("<Control-v>", lambda _e: self._paste_image())

    def _start_capture(self) -> None:
        self.root.withdraw()
        self.root.after(180, lambda: RegionSelector(self.root, self._finish_capture))

    def _finish_capture(self, bbox) -> None:
        if bbox is not None:
            try:
                img = ImageGrab.grab(bbox=bbox)
                self.root.deiconify()
                self._process_image(img, "screen region")
                return
            except Exception as exc:
                self.root.deiconify()
                messagebox.showerror(APP_NAME, str(exc))
                return
        self.root.deiconify()
        self.status_var.set("Capture cancelled.")

    def _open_image(self) -> None:
        path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.bmp *.tiff")])
        if not path:
            return
        with Image.open(path) as img:
            self._process_image(img.copy(), Path(path).name)

    def _paste_image(self) -> None:
        try:
            clip = ImageGrab.grabclipboard()
        except Exception:
            clip = None
        if isinstance(clip, Image.Image):
            self._process_image(clip, "clipboard image")
        elif isinstance(clip, list) and clip:
            p = Path(clip[0])
            if p.is_file():
                with Image.open(p) as img:
                    self._process_image(img.copy(), p.name)

    def _process_image(self, image: Image.Image, source_label: str) -> None:
        self.status_var.set(f"Reading text from {source_label}...")
        self.root.update_idletasks()
        try:
            text = extract_text_from_image(image)
        except Exception as exc:
            messagebox.showwarning(APP_NAME, str(exc))
            self.status_var.set("OCR engine not available.")
            return

        self.text_box.delete("1.0", "end")
        self.text_box.insert("1.0", text)
        if self.auto_copy_var.get() and text:
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            self.status_var.set(f"Extracted {len(text)} characters from {source_label} (copied to clipboard).")
        else:
            self.status_var.set(f"Extracted {len(text)} characters from {source_label}.")

    def _copy_text(self) -> None:
        txt = self.text_box.get("1.0", "end").strip()
        if txt:
            self.root.clipboard_clear()
            self.root.clipboard_append(txt)
            self.status_var.set("Copied text to clipboard.")

    def _save_text(self) -> None:
        txt = self.text_box.get("1.0", "end").strip()
        if not txt:
            return
        out = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text File", "*.txt")])
        if out:
            Path(out).write_text(txt, encoding="utf-8")
            self.status_var.set(f"Saved to {out}")


def main() -> None:
    root = tk.Tk()
    TextSnapApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
