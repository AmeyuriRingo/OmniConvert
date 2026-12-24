# -*- mode: python ; coding: utf-8 -*-

import os
import sys

from PyInstaller.utils.hooks import collect_data_files

sys.path.insert(0, os.path.join(SPECPATH, 'scripts'))
import background_manifest
import licenses

# Удаление фона скачивается отдельно (src/core/background.py): его библиотек в программе нет
component = background_manifest.component_modules()

a = Analysis(
    ['src/main.py'],
    pathex=[],
    binaries=[],
    datas=collect_data_files('pypandoc')  # pandoc.exe
          + [('src/core/background.json', 'core')]  # что скачивать для удаления фона
          + licenses.build_datas(),
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pandas', 'tkinter', *sorted(component)],
    noarchive=False,
    optimize=0,
)

# Компонент пользуется стандартной библиотекой и numpy из программы. Всё, что ему нужно из
# них, добавляется сюда, даже если код самой программы этим не пользуется
probe = Analysis(['scripts/background_probe.py'], excludes=['tkinter'])


def top(dest):
    return dest.replace('\\', '/').split('/')[0]


present = {top(name) for name, *_ in a.binaries + a.datas} | {name.split('.')[0] for name, *_ in a.pure}
known = {name for name, *_ in a.pure}
a.pure += [entry for entry in probe.pure
           if entry[0].split('.')[0] not in component and entry[0] not in known]
for ours, theirs in ((a.binaries, probe.binaries), (a.datas, probe.datas)):
    have = {name for name, *_ in ours}
    ours += [entry for entry in theirs if entry[0] not in have
             and ('/' not in entry[0].replace('\\', '/') or top(entry[0]) in present)]

# Не нужно окну на QtWidgets и pdf2docx. В скобках сколько экономит в сжатом установщике
UNUSED = (
    'cv2/opencv_videoio_ffmpeg',               # 9.1 МБ: чтение видео в OpenCV
    'PySide6/opengl32sw.dll',                  # 4.8 МБ: программный OpenGL
    'PySide6/Qt6Quick', 'PySide6/Qt6Qml', 'PySide6/Qt6VirtualKeyboard',
    'PySide6/plugins/platforminputcontexts',   # 4 МБ: QML и экранная клавиатура
    'PySide6/Qt6Pdf', 'PySide6/plugins/imageformats/qpdf',  # 1.8 МБ: PDF как картинка
)


def needed(entry):
    dest = entry[0].replace('\\', '/')
    if dest.startswith('PySide6/translations/'):  # 0.8 МБ: окно только на русском
        return os.path.basename(dest).startswith(('qtbase_ru', 'qt_ru'))
    return not dest.startswith(UNUSED)


a.binaries = [entry for entry in a.binaries if needed(entry)]
a.datas = [entry for entry in a.datas if needed(entry)]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='OmniConvert',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='OmniConvert',
)
