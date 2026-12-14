"""LSB pixel embedding, extraction, and image quality/capacity benchmarking."""

from __future__ import annotations

import math
import os
import struct
from pathlib import Path
from typing import Iterable

from PIL import Image

LENGTH_HEADER_BYTES = 4


def max_payload_bytes(image: Image.Image) -> int:
    """Return maximum payload bytes an image can hold using 1 LSB per RGB channel."""
    width, height = image.size
    total_bits = width * height * 3
    usable_bytes = (total_bits // 8) - LENGTH_HEADER_BYTES
    return max(0, usable_bytes)


def _bytes_to_bits(data: bytes) -> list[int]:
    bits: list[int] = []
    for byte in data:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    return bits


def _bits_to_bytes(bits: Iterable[int]) -> bytes:
    out = bytearray()
    current = 0
    count = 0
    for bit in bits:
        current = (current << 1) | (bit & 1)
        count += 1
        if count == 8:
            out.append(current)
            current = 0
            count = 0
    return bytes(out)


def _rgb_pixels(img: Image.Image) -> list[tuple[int, int, int]]:
    rgb = img.convert("RGB")
    if hasattr(rgb, "get_flattened_data"):
        return list(rgb.get_flattened_data())
    return list(rgb.getdata())


def compute_image_quality(orig: Image.Image, stego: Image.Image) -> tuple[float, float]:
    """Compute Mean Squared Error (MSE) and Peak Signal-to-Noise Ratio (PSNR) in dB."""
    orig_rgb = orig.convert("RGB")
    stego_rgb = stego.convert("RGB")
    if orig_rgb.size != stego_rgb.size:
        raise ValueError("Images must have identical dimensions for quality comparison.")

    p1 = _rgb_pixels(orig_rgb)
    p2 = _rgb_pixels(stego_rgb)
    sq_err = 0
    for (r1, g1, b1), (r2, g2, b2) in zip(p1, p2):
        dr = r1 - r2
        dg = g1 - g2
        db = b1 - b2
        sq_err += dr * dr + dg * dg + db * db

    total_channels = len(p1) * 3
    mse = sq_err / total_channels
    if mse == 0:
        return 0.0, float("inf")
    psnr = 10.0 * math.log10((255.0 ** 2) / mse)
    return mse, psnr


def embed_bytes(input_path: str | Path, output_path: str | Path, payload: bytes) -> dict[str, float | int]:
    """Embed raw payload bytes into the LSBs of a lossless image and save as PNG."""
    with Image.open(input_path) as src:
        orig_rgb = src.convert("RGB")

    capacity = max_payload_bytes(orig_rgb)
    if len(payload) > capacity:
        raise ValueError(
            f"Payload ({len(payload)} bytes) exceeds image capacity ({capacity} bytes)."
        )

    framed = struct.pack(">I", len(payload)) + payload
    bits = _bytes_to_bits(framed)

    pixels = _rgb_pixels(orig_rgb)
    new_pixels: list[tuple[int, int, int]] = []
    bit_idx = 0
    total_bits = len(bits)

    for r, g, b in pixels:
        if bit_idx < total_bits:
            r = (r & ~1) | bits[bit_idx]
            bit_idx += 1
        if bit_idx < total_bits:
            g = (g & ~1) | bits[bit_idx]
            bit_idx += 1
        if bit_idx < total_bits:
            b = (b & ~1) | bits[bit_idx]
            bit_idx += 1
        new_pixels.append((r, g, b))

    stego = Image.new("RGB", orig_rgb.size)
    stego.putdata(new_pixels)

    out_path = Path(output_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # PNG is lossless so LSB bits are preserved exactly
    stego.save(out_path, format="PNG")

    mse, psnr = compute_image_quality(orig_rgb, stego)
    utilization = (len(payload) / capacity * 100.0) if capacity else 0.0
    return {
        "capacity_bytes": capacity,
        "payload_bytes": len(payload),
        "utilization_pct": round(utilization, 2),
        "mse": round(mse, 6),
        "psnr_db": round(psnr, 2) if math.isfinite(psnr) else float("inf"),
    }


def extract_bytes(stego_path: str | Path) -> bytes:
    """Extract length-prefixed payload bytes from an LSB stego image."""
    with Image.open(stego_path) as src:
        rgb = src.convert("RGB")

    capacity = max_payload_bytes(rgb)
    pixels = _rgb_pixels(rgb)

    header_bits: list[int] = []
    needed_header_bits = LENGTH_HEADER_BYTES * 8
    channel_iter = (channel for pixel in pixels for channel in pixel)

    for _ in range(needed_header_bits):
        try:
            header_bits.append(next(channel_iter) & 1)
        except StopIteration as exc:
            raise ValueError("Image too small to contain a CryptoSteg header.") from exc

    payload_len = struct.unpack(">I", _bits_to_bytes(header_bits))[0]
    if payload_len == 0 or payload_len > capacity:
        raise ValueError("No valid CryptoSteg payload header found in image.")

    payload_bits = [next(channel_iter) & 1 for _ in range(payload_len * 8)]
    return _bits_to_bytes(payload_bits)


def benchmark_capacities(
    sizes: list[tuple[int, int]] | None = None,
    tmp_dir: str | Path | None = None,
) -> list[dict[str, float | int | str]]:
    """Measure payload capacity and visual distortion across image resolutions."""
    target_sizes = sizes or [(128, 128), (256, 256), (512, 512), (1024, 1024)]
    results: list[dict[str, float | int | str]] = []

    for width, height in target_sizes:
        img = Image.new("RGB", (width, height), color=(42, 98, 143))
        capacity = max_payload_bytes(img)
        sample_len = min(1024, capacity)
        sample_payload = os.urandom(sample_len)

        if tmp_dir is not None:
            base = Path(tmp_dir)
            base.mkdir(parents=True, exist_ok=True)
            in_file = base / f"cover_{width}x{height}.png"
            out_file = base / f"stego_{width}x{height}.png"
            img.save(in_file, format="PNG")
            stats = embed_bytes(in_file, out_file, sample_payload)
        else:
            # In-memory quality estimate at sample utilization
            framed = struct.pack(">I", sample_len) + sample_payload
            bits = _bytes_to_bits(framed)
            pixels = _rgb_pixels(img)
            mod_pixels = []
            idx = 0
            for r, g, b in pixels:
                if idx < len(bits):
                    r = (r & ~1) | bits[idx]
                    idx += 1
                if idx < len(bits):
                    g = (g & ~1) | bits[idx]
                    idx += 1
                if idx < len(bits):
                    b = (b & ~1) | bits[idx]
                    idx += 1
                mod_pixels.append((r, g, b))
            stego = Image.new("RGB", (width, height))
            stego.putdata(mod_pixels)
            mse, psnr = compute_image_quality(img, stego)
            stats = {
                "mse": round(mse, 6),
                "psnr_db": round(psnr, 2) if math.isfinite(psnr) else float("inf"),
            }

        results.append(
            {
                "resolution": f"{width}x{height}",
                "capacity_bytes": capacity,
                "sample_bytes": sample_len,
                "mse": stats["mse"],
                "psnr_db": stats["psnr_db"],
            }
        )
    return results
