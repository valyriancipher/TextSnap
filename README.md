# TextSnap

Offline screen-to-text OCR utility for Windows. Drag a box over any part of your screen—PDFs, videos, slides, images, or dialogs—and copy the extracted text immediately without uploading screenshots anywhere.

## Features
- **Screen Region Capture (`Ctrl+Shift+S`):** Select any area on screen and extract text locally.
- **Image & Clipboard OCR:** Open image files or press `Ctrl+V` to extract text from copied screenshots.
- **Auto-Copy & Export:** Automatically copies extracted text to your clipboard or saves it to `.txt`.
- **Local OCR Engines:** Works with `rapidocr-onnxruntime` (bundled in the Windows `.exe` release) or local Tesseract OCR.

## Run from Source
```bash
pip install -r requirements.txt
python textsnap.py
```

## Windows Executable
Download `TextSnap_by_Valyriancipher.exe` from the **Releases** tab.

## License
MIT
