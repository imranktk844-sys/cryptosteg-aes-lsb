"""Tests for CryptoSteg encryption, LSB embedding, quality metrics, and error handling."""

from __future__ import annotations

from pathlib import Path

import pytest
from cryptography.exceptions import InvalidTag
from PIL import Image

from cryptosteg.cli import main
from cryptosteg.crypto import decrypt_message, encrypt_message
from cryptosteg.stego import (
    benchmark_capacities,
    embed_bytes,
    extract_bytes,
    max_payload_bytes,
)


def _make_cover(path: Path, size: tuple[int, int] = (128, 128)) -> Path:
    img = Image.new("RGB", size, color=(64, 128, 192))
    img.save(path, format="PNG")
    return path


def test_roundtrip_embed_and_extract(tmp_path: Path) -> None:
    cover = _make_cover(tmp_path / "cover.png", (160, 160))
    stego = tmp_path / "stego.png"
    secret = "Confidential network topology report: 10.0.4.0/24"

    blob = encrypt_message(secret, "StrongPass#2026")
    stats = embed_bytes(cover, stego, blob)

    assert stats["payload_bytes"] == len(blob)
    assert stats["psnr_db"] > 50.0

    recovered_blob = extract_bytes(stego)
    assert decrypt_message(recovered_blob, "StrongPass#2026").decode("utf-8") == secret


def test_wrong_password_rejected(tmp_path: Path) -> None:
    cover = _make_cover(tmp_path / "cover.png")
    stego = tmp_path / "stego.png"
    blob = encrypt_message("top-secret", "correct-password")
    embed_bytes(cover, stego, blob)

    extracted = extract_bytes(stego)
    with pytest.raises(InvalidTag):
        decrypt_message(extracted, "wrong-password")


def test_payload_capacity_limit_enforced(tmp_path: Path) -> None:
    cover = _make_cover(tmp_path / "tiny.png", (8, 8))
    with Image.open(cover) as img:
        cap = max_payload_bytes(img)
    assert cap == (8 * 8 * 3) // 8 - 4

    with pytest.raises(ValueError, match="exceeds image capacity"):
        embed_bytes(cover, tmp_path / "out.png", b"A" * (cap + 1))


def test_cli_embed_extract_and_benchmark(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cover = _make_cover(tmp_path / "cli_cover.png", (128, 128))
    stego = tmp_path / "cli_stego.png"

    assert main(["embed", "-i", str(cover), "-o", str(stego), "-m", "hello-ids", "-p", "pw123"]) == 0
    assert main(["extract", "-i", str(stego), "-p", "pw123"]) == 0
    captured = capsys.readouterr().out
    assert "hello-ids" in captured

    rows = benchmark_capacities([(64, 64), (128, 128)], tmp_dir=tmp_path / "bench")
    assert len(rows) == 2
    assert rows[1]["capacity_bytes"] > rows[0]["capacity_bytes"]
