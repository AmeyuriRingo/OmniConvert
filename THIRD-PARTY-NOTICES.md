# Third-party code and programs in OmniConvert

OmniConvert is licensed under AGPL-3.0-or-later, see `LICENSE`. This file covers what comes from other projects.
Full license texts are in the `licenses` folder (`_internal/licenses` in the built program).

## Код других проектов в OmniConvert

### DragShift

Из [DragShift](https://github.com/llamaboi55/DragShift) (коммит `fa7925a`, файлы `dragshift/trigger.py` и `dragshift/radial.py`) взяты и переработаны:

- `src/core/drag.py`: условие открытия меню (левая кнопка, сдвиг мыши, Shift) и опрос кнопок по таймеру;
- `src/core/wheel.py`: размеры кругового меню и выбор сектора;
- `src/ui/wheel.py`: рисование сектора и приём файлов окном, которое не забирает фокус.

```
MIT License

Copyright (c) 2026 DragShift contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Bundled programs and libraries

The built program contains the following. They are unmodified.

| Component | License | Source code |
|---|---|---|
| FFmpeg 7.1 (gyan.dev essentials build), run as a separate program | GPL-3.0-or-later, `licenses/GPL-3.0.txt` | <https://ffmpeg.org/releases/ffmpeg-7.1.tar.xz>, build: <https://www.gyan.dev/ffmpeg/builds/> |
| Pandoc 3.9, run as a separate program | GPL-2.0-or-later, `licenses/GPL-2.0.txt`, notices in `pypandoc/files/COPYRIGHT.txt` | <https://github.com/jgm/pandoc/tree/3.9> |
| PyMuPDF 1.28.2 with MuPDF | AGPL-3.0, `LICENSE` | <https://github.com/pymupdf/PyMuPDF> |
| PySide6 6.11.2 and Qt | LGPL-3.0, `licenses/LGPL-3.0.txt` | <https://code.qt.io/cgit/pyside/pyside-setup.git/> |
| Python and other libraries | see `licenses/<name>` in the built program | versions in `requirements-lock.txt`, sources on <https://pypi.org> |

## Downloaded on request

Background removal is not part of the program. When the user asks for it, OmniConvert downloads the
libraries from PyPI, each with its own license inside, and the `isnet-general-use` model
([DIS](https://github.com/xuebinqin/DIS), Apache-2.0) from the [rembg](https://github.com/danielgatis/rembg) release.
