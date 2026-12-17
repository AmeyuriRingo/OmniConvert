"""Прогоняет все доступные конвертации на файлах из папки: OmniConvert.exe --self-test <папка>."""
import json
import os

from core import formats
from core.converter import ConvertTask


def run(folder):
    """Пишет отчёт в <папка>/self-test/report.json, возвращает код выхода: 0, если всё сработало."""
    output = os.path.join(folder, "self-test")
    os.makedirs(output, exist_ok=True)
    report = {}
    for name in sorted(os.listdir(folder)):
        for target in formats.targets(name):
            def remember(_path, ok, message, _files, pair=f"{name} -> {target}"):
                report[pair] = "OK" if ok else message

            task = ConvertTask(os.path.join(folder, name), target, output)
            task.signals.finished.connect(remember)
            task.run()
    with open(os.path.join(output, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 0 if report and set(report.values()) == {"OK"} else 1
