from pathlib import Path
import argparse
import os
import tempfile
import zipfile


def read_hex_list(list_path, font_directory):
    files = []
    seen = set()

    with list_path.open(encoding="utf-8") as file_list:
        for line_number, line in enumerate(file_list, start=1):
            filename = line.strip()

            if not filename or filename.startswith("#"):
                continue

            source_path = Path(filename)

            if source_path.name != filename or source_path.suffix.lower() != ".hex":
                raise ValueError(
                    f"{list_path}:{line_number}: "
                    f"expected a hex filename without a directory, "
                    f"got {filename!r}"
                )

            normalized_name = filename.casefold()

            if normalized_name in seen:
                raise ValueError(
                    f"{list_path}:{line_number}: " f"duplicate filename {filename!r}"
                )

            seen.add(normalized_name)

            source_path = font_directory / filename

            if not source_path.is_file():
                raise FileNotFoundError(
                    f"{list_path}:{line_number}: "
                    f"listed file not found: {source_path}"
                )

            files.append(source_path)

    if not files:
        raise ValueError(f"No hex filenames found in {list_path}")

    return files


def archives_equal(path1, path2):
    with zipfile.ZipFile(path1) as archive1:
        with zipfile.ZipFile(path2) as archive2:
            files1 = {
                info.filename: archive1.read(info.filename)
                for info in archive1.infolist()
                if not info.is_dir()
            }

            files2 = {
                info.filename: archive2.read(info.filename)
                for info in archive2.infolist()
                if not info.is_dir()
            }

            return files1 == files2


def update_archive(archive_path, files):
    # All HEX files in the archive are rebuilt from the TXT list.

    file_descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{archive_path.name}.",
        suffix=".tmp",
        dir=archive_path.parent,
    )
    os.close(file_descriptor)

    try:
        with zipfile.ZipFile(temporary_name, "w", zipfile.ZIP_DEFLATED) as output:

            if archive_path.is_file():
                with zipfile.ZipFile(archive_path, "r") as existing:
                    output.comment = existing.comment

                    for entry in existing.infolist():
                        if Path(entry.filename).suffix.lower() != ".hex":
                            output.writestr(entry, existing.read(entry))

            for source_path in files:
                output.write(source_path, arcname=source_path.name)

        if archive_path.is_file() and archives_equal(archive_path, temporary_name):
            return False
        
        os.replace(temporary_name, archive_path)
        return True

    finally:
        if os.path.exists(temporary_name):
            os.unlink(temporary_name)


def main():
    parser = argparse.ArgumentParser(description="Build or update font ZIP archives.")

    parser.add_argument(
        "--font-dir",
        type=Path,
        default=Path("assets/minecraft/font"),
        help=(
            "Directory containing the font lists and HEX files "
            "(default: assets/minecraft/font)."
        ),
    )

    parser.add_argument(
        "lists", nargs="+", help="Names of the font list files to process."
    )

    args = parser.parse_args()

    font_directory = args.font_dir.resolve()

    if not font_directory.is_dir():
        parser.error(f"Font directory does not exist: {font_directory}")

    builds = []

    # Read and validate all lists before updating any archive.
    for list_name in args.lists:
        list_path = Path(list_name)

        if list_path.name != list_name or list_path.suffix.lower() != ".txt":
            parser.error(
                f"Expected a .txt filename without a directory: " f"{list_name}"
            )

        list_path = font_directory / list_name
        archive_path = list_path.with_suffix(".zip")

        files = read_hex_list(list_path, font_directory)

        builds.append((archive_path, files))

    # Update all archives.
    for archive_path, files in builds:
        updated = update_archive(archive_path, files)

        status = "Updated" if updated else "Unchanged"

        print(f"{status}: {archive_path} " f"({len(files)} hex file(s))")


if __name__ == "__main__":
    main()