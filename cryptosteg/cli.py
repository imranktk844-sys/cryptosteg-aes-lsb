"""Command-line interface for CryptoSteg."""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

from .crypto import decrypt_message, encrypt_message
from .stego import benchmark_capacities, embed_bytes, extract_bytes, max_payload_bytes


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cryptosteg",
        description="Encrypt messages with AES-256-GCM and embed them into PNG images via LSB steganography.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    embed_p = sub.add_parser("embed", help="Encrypt and embed a message into a cover image.")
    embed_p.add_argument("--input", "-i", required=True, help="Path to cover image.")
    embed_p.add_argument("--output", "-o", required=True, help="Output PNG path.")
    embed_p.add_argument("--message", "-m", required=True, help="Secret text message.")
    embed_p.add_argument("--password", "-p", required=True, help="Encryption password.")

    extract_p = sub.add_parser("extract", help="Extract and decrypt a hidden message.")
    extract_p.add_argument("--input", "-i", required=True, help="Path to stego PNG image.")
    extract_p.add_argument("--password", "-p", required=True, help="Decryption password.")

    cap_p = sub.add_parser("capacity", help="Check maximum payload capacity for an image.")
    cap_p.add_argument("--input", "-i", required=True, help="Path to cover image.")

    sub.add_parser("benchmark", help="Benchmark capacity and PSNR across standard resolutions.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "embed":
        blob = encrypt_message(args.message, args.password)
        stats = embed_bytes(args.input, args.output, blob)
        print(
            f"Embedded {stats['payload_bytes']} bytes into {args.output} "
            f"(capacity: {stats['capacity_bytes']} bytes, utilization: {stats['utilization_pct']}%, "
            f"PSNR: {stats['psnr_db']} dB)"
        )
        return 0

    if args.command == "extract":
        blob = extract_bytes(args.input)
        plaintext = decrypt_message(blob, args.password).decode("utf-8")
        print(plaintext)
        return 0

    if args.command == "capacity":
        with Image.open(Path(args.input)) as img:
            cap = max_payload_bytes(img)
            print(f"{args.input}: {img.size[0]}x{img.size[1]} -> max {cap} bytes")
        return 0

    if args.command == "benchmark":
        for row in benchmark_capacities():
            print(
                f"{row['resolution']:>10} | capacity={row['capacity_bytes']:>8} B | "
                f"sample={row['sample_bytes']:>4} B | MSE={row['mse']} | PSNR={row['psnr_db']} dB"
            )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
