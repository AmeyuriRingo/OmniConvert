"""Прогоняет все операции каталога на файлах из папки: OmniConvert.exe --self-test <папка>."""
import json
import os

from core import catalog
from core.job import Job
from core.tasks import ConvertTask, Status, Task


def run(folder):
    """Пишет отчёт в <папка>/self-test/report.json, возвращает код выхода: 0, если всё сработало."""
    output = os.path.join(folder, "self-test")
    os.makedirs(output, exist_ok=True)
    report = {}
    for name in sorted(os.listdir(folder)):
        # Не catalog.targets: пропавшая внешняя программа должна стать ошибкой, а не исчезнуть из отчёта
        for target in [target for operation in catalog.operations(name) for target in operation.targets]:
            task = ConvertTask(os.path.join(folder, name), target, output)
            task.run()
            report[f"{name} -> {target}"] = "OK" if task.status is Status.DONE else task.message
    # Удаление фона медленное, хватит одного изображения. Операция берётся из каталога напрямую:
    # окно без модели просто прячет её, а здесь отсутствие модели должно стать ошибкой
    remover = next((op for op in catalog.OPERATIONS if op.remove_bg), None)
    image = next((name for name in sorted(os.listdir(folder))
                  if remover and catalog.extension(name) in remover.sources), None)
    if image and remover:
        task = Task(Job(os.path.join(folder, image), "PNG", output), remover.run)
        task.run()
        report[f"{image} -> PNG (удаление фона)"] = "OK" if task.status is Status.DONE else task.message
    with open(os.path.join(output, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    return 0 if report and set(report.values()) == {"OK"} else 1
