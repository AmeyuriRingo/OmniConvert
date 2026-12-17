import os
import zipfile


def make_zip(job, files):
    """Упаковывает готовые файлы. Одинаковые имена из разных папок получают номер."""
    def write(output_file):
        with zipfile.ZipFile(output_file, "w", zipfile.ZIP_DEFLATED) as archive:
            for number, (path, name) in enumerate(zip(files, unique_names(files))):
                job.progress(number * 100 // len(files))
                info = zipfile.ZipInfo.from_file(path, name)
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(path, "rb") as source, archive.open(info, "w") as target:
                    while chunk := source.read(1024 * 1024):
                        job.check()
                        target.write(chunk)

    job.save_as("OmniConvert_Archive", write)


def unique_names(files):
    seen = set()
    for path in files:
        stem, ext = os.path.splitext(os.path.basename(path))
        name, number = stem + ext, 1
        while name.lower() in seen:
            number += 1
            name = f"{stem} ({number}){ext}"
        seen.add(name.lower())
        yield name
