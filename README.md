# Costco / MG2 PDF Page Labeler

A standalone Windows desktop application and Python command-line utility that extracts drawing sheet numbers (e.g., `TS101`, `A101`, `A202.1`, `PH-A101`) from the bottom-right corner of PDF drawing sheets and applies them as official PDF page labels.

This enables PDF viewers like **Adobe Acrobat** and **Bluebeam Revu** to display correct sheet numbers in the page navigation sidebar instead of sequential page numbers.

## Features

- **Automated Text Extraction**: Scans the bottom-right block of each sheet and uses pattern matching to accurately extract drawing sheet numbers.
- **Smart Sorting**: Handles complex multi-candidate matches (e.g. details referencing other sheets) by prioritizing the lowest vertical element in the title block.
- **Progress Tracking**: Real-time progress bar and log window in the GUI.
- **Save Modes**: Supports creating a new labeled PDF copy or modifying the existing file in-place (with automated backup creation).
- **Ultra Lightweight EXE**: Compiled and optimized down to **13.5 MB** using `pypdf` and PyInstaller.

## Repository Contents

- **`label_pdf_app.exe`**: Optimized standalone Windows GUI application. No Python environment needed.
- **`label_pdf_app.py`**: Tkinter-based desktop GUI application source code.
- **`label_pdf_pages.py`**: CLI command-line source code.
- **`.gitignore`**: Ignores large PDF data files and PyInstaller build directories.

## Installation & Usage

### 1. Running the Executable (No setup required)
Just double-click **`label_pdf_app.exe`** on any Windows machine:
1. Click **Browse** to select your target PDF drawing set.
2. Choose your output mode (save in-place or create a copy).
3. Click **Label PDF Pages**.

### 2. Running from Source
Ensure Python is installed, then install dependencies:
```bash
pip install pypdf
```

To run the GUI:
```bash
python label_pdf_app.py
```

To run the CLI:
```bash
python label_pdf_pages.py <path_to_pdf> [--inplace]
```
