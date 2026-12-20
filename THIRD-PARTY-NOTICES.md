# Код других проектов в OmniConvert

## DragShift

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
