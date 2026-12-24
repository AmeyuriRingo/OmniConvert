# OmniConvert

[![Build](https://github.com/AmeyuriRingo/OmniConvert/actions/workflows/build.yml/badge.svg)](https://github.com/AmeyuriRingo/OmniConvert/actions/workflows/build.yml)
[![License: AGPL v3](https://img.shields.io/badge/license-AGPL--3.0-blue.svg)](LICENSE)

[Русская версия](README.ru.md)

A desktop file converter for Windows 11. It converts images, video, audio, documents and spreadsheets on your own computer: your files are never uploaded anywhere.

Python 3.14, PySide6 (Qt), FFmpeg, Pandoc, PyMuPDF, pytest, PyInstaller, Inno Setup, GitHub Actions. The interface is in Russian.

![Main window with a finished batch of seven files](docs/images/window.png)

## What it does

- **Batch queue.** Drop files or whole folders, pick a format for each one, convert them all.
- **Radial menu.** Hold Shift while dragging files in Explorer and drop them on a format.
- **Explorer integration.** Context menu item, "Send to" shortcut, tray icon, single running instance.
- **Safe with files.** Originals and earlier results are never overwritten. Cancelling leaves no half-written files.
- **No admin rights.** Per-user installer or portable ZIP, with FFmpeg and Pandoc inside.
- **Optional background removal.** A neural network (IS-Net) that runs locally. It is a separate 280 MB download, and every file is checked against a pinned SHA-256.

<img src="docs/images/wheel.png" width="280" alt="Radial menu offering formats for a PNG file">

| Type | Input | Output |
|---|---|---|
| Images | PNG, JPG, WEBP, BMP, GIF, TIFF | PNG, JPG, WEBP, BMP, GIF |
| Video | MP4, MKV, AVI, MOV, WEBM | the same, plus GIF, MP3, WAV, OGG |
| Audio | MP3, WAV, FLAC, AAC, OGG | the same |
| Documents | DOCX, TXT, MD, HTML | the same |
| PDF | PDF | DOCX, compressed PDF, several files merged into one |
| Spreadsheets | CSV, XLSX | XLSX, CSV (one file per sheet) |

## How it is tested

The suite has 264 tests. They run on every code push to `main`, and conversions are tested for real: sample files go through the actual FFmpeg, Pandoc and Qt, not mocks.

- **Every conversion the window offers is executed.** [`test_pairs.py`](tests/test_pairs.py) asks the interface which formats it offers for each sample file, converts to all of them and opens the results. A format without a sample file fails the suite.
- **Data is checked, not just "a file appeared".** `007` stays `007` in spreadsheets, long numbers are not rounded, phone photos keep their rotation, animations keep their frames, and AVI quality is measured against the source: [`test_tables.py`](tests/test_tables.py), [`test_images.py`](tests/test_images.py), [`test_media.py`](tests/test_media.py).
- **Interruptions.** Cancelling a running FFmpeg or Pandoc, or closing the window mid-conversion, must leave no partial files: [`test_cancel.py`](tests/test_cancel.py), [`test_window.py`](tests/test_window.py).
- **Concurrency.** Simultaneous launches must end up in one window, a new launch must not wait forever for a hung one, and malformed messages must not stop the server: [`test_instance.py`](tests/test_instance.py).
- **Downloads.** A corrupted file or an archive that tries to write outside its folder installs nothing: [`test_background.py`](tests/test_background.py).

Passing tests on the source code do not prove that the packaged program works, so [CI](.github/workflows/build.yml) goes on after them:

1. Builds the program and runs its built-in self-test, which performs every conversion again inside the packaged `.exe`.
2. Downloads the real background removal component and repeats the self-test with it.
3. Installs the program silently and self-tests the installed copy.
4. Uninstalls it while it is running, then checks that the program and its Explorer registry keys are gone.

A `v*` tag publishes the installer, the ZIP and their checksums as a release.

Not covered by automated tests: dragging with a physical mouse. It was checked by hand.

## Design

- [`src/core/catalog.py`](src/core/catalog.py) is the single list of operations. A new format is added there, and the window, the radial menu, the Explorer item and the self-test pick it up.
- `src/core` holds the logic, `src/ui` the Qt widgets.
- Conversions run in background threads, with at most two heavy jobs at a time.
- [`docs/ROADMAP.md`](docs/ROADMAP.md) (in Russian) records the bugs found at the start, the decisions made and the plans.

## Run from source

Windows and Python 3.12 or newer. Developed and tested on 3.14.

```powershell
pip install -r requirements.txt
python src/main.py
```

Tests (the model is about 170 MB):

```powershell
pip install -r requirements-dev.txt
python scripts/fetch_model.py
python -m pytest
```

Build, self-test and package. Packaging needs Inno Setup 6:

```powershell
python -m PyInstaller OmniConvert.spec --noconfirm
python tests/samples.py samples
dist/OmniConvert/OmniConvert.exe --self-test samples
python scripts/package.py 1.0.0
```

The self-test report is written to `samples/self-test/report.json`.

## License

[AGPL-3.0-or-later](LICENSE). PyMuPDF, which does the PDF work, is available under the AGPL or a commercial license.

The radial menu is based on [DragShift](https://github.com/llamaboi55/DragShift) (MIT). Bundled programs and libraries are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
