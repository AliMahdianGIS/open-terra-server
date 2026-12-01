"""Safe zip extraction: layouts that must work, and archives that must be refused."""

import stat
import zipfile
from pathlib import Path

import pytest

from apps.conversion.archive import ArchiveError, extract_zip

LIMITS = {"max_total_bytes": 10_000, "max_entries": 50}


def make_zip(path: Path, entries: dict[str, bytes], method: int = zipfile.ZIP_DEFLATED) -> Path:
    with zipfile.ZipFile(path, "w", method) as zf:
        for name, data in entries.items():
            zf.writestr(name, data)
    return path


@pytest.mark.parametrize(
    "entries",
    [
        {"model.obj": b"v 0 0 0", "model.mtl": b"", "model.prj": b"x"},  # flat
        {"city/tile_1/a.obj": b"v", "city/tile_2/b.obj": b"v"},  # one top folder, tiled
        {"Bâtiments/Тайл 1.OBJ": b"v", "textures/壁.jpg": b"\xff"},  # unicode, upper case
        {"dir\\windows\\style.obj": b"v"},  # backslash separators
    ],
)
def test_layouts_extract(tmp_path: Path, entries: dict[str, bytes]) -> None:
    archive = make_zip(tmp_path / "in.zip", entries)
    count = extract_zip(archive, tmp_path / "out", **LIMITS)
    assert count == len(entries)
    for name, data in entries.items():
        assert (tmp_path / "out" / name.replace("\\", "/")).read_bytes() == data


def test_os_clutter_is_skipped(tmp_path: Path) -> None:
    archive = make_zip(
        tmp_path / "in.zip",
        {
            "a.obj": b"v",
            "__MACOSX/._a.obj": b"junk",
            ".DS_Store": b"junk",
            "sub/Thumbs.db": b"junk",
        },
    )
    assert extract_zip(archive, tmp_path / "out", **LIMITS) == 1
    assert not (tmp_path / "out" / "__MACOSX").exists()


@pytest.mark.parametrize("name", ["../evil.obj", "a/../../evil.obj", "/abs.obj", "C:/x.obj"])
def test_zip_slip_is_refused(tmp_path: Path, name: str) -> None:
    archive = make_zip(tmp_path / "in.zip", {name: b"v"})
    with pytest.raises(ArchiveError, match="outside"):
        extract_zip(archive, tmp_path / "out", **LIMITS)
    assert not (tmp_path / "evil.obj").exists()


def test_symlinks_are_skipped(tmp_path: Path) -> None:
    archive = tmp_path / "in.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("a.obj", b"v")
        link = zipfile.ZipInfo("link.obj")
        link.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(link, "/etc/passwd")
    assert extract_zip(archive, tmp_path / "out", **LIMITS) == 1
    assert not (tmp_path / "out" / "link.obj").exists()


def test_declared_size_over_limit(tmp_path: Path) -> None:
    archive = make_zip(tmp_path / "in.zip", {"big.obj": b"0" * 20_000})
    with pytest.raises(ArchiveError, match="upload limit"):
        extract_zip(archive, tmp_path / "out", **LIMITS)


def test_actual_size_over_limit_despite_a_lying_header(tmp_path: Path) -> None:
    archive = make_zip(tmp_path / "in.zip", {"big.obj": b"0" * 20_000}, zipfile.ZIP_STORED)
    # Patch the central directory to claim a tiny uncompressed size.
    data = bytearray(archive.read_bytes())
    cd = data.rfind(b"PK\x01\x02")
    data[cd + 24 : cd + 28] = (10).to_bytes(4, "little")
    archive.write_bytes(bytes(data))
    with pytest.raises(ArchiveError):
        extract_zip(archive, tmp_path / "out", **LIMITS)


def test_too_many_entries(tmp_path: Path) -> None:
    archive = make_zip(tmp_path / "in.zip", {f"{i}.obj": b"v" for i in range(51)})
    with pytest.raises(ArchiveError, match="entries"):
        extract_zip(archive, tmp_path / "out", **LIMITS)


@pytest.mark.parametrize("content", [b"not a zip", b""])
def test_not_a_zip(tmp_path: Path, content: bytes) -> None:
    (tmp_path / "in.zip").write_bytes(content)
    with pytest.raises(ArchiveError, match="not a valid zip"):
        extract_zip(tmp_path / "in.zip", tmp_path / "out", **LIMITS)


def test_empty_zip(tmp_path: Path) -> None:
    archive = make_zip(tmp_path / "in.zip", {"folder/": b""})
    with pytest.raises(ArchiveError, match="no files"):
        extract_zip(archive, tmp_path / "out", **LIMITS)
