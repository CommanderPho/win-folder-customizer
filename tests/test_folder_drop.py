from pathlib import Path

from folder_icon_builder.core.drop_paths import local_folder_paths


def test_local_folder_paths_filters_files(tmp_path: Path):
    folder = tmp_path / "A"
    folder.mkdir()
    file_path = tmp_path / "note.txt"
    file_path.write_text("x", encoding="utf-8")
    missing = tmp_path / "gone"

    result = local_folder_paths([folder, file_path, missing])
    assert result == [folder]
