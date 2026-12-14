# CryptoSteg – Encrypted Image Steganography Tool

Dual-layer confidentiality toolkit that encrypts payloads with **AES-256-GCM** (using **PBKDF2-HMAC-SHA256** password-based key derivation) before embedding ciphertext into lossless PNG pixels via **Least Significant Bit (LSB)** steganography.

## Features

- **Authenticated Encryption:** PBKDF2-HMAC-SHA256 (200,000 iterations, 16-byte random salt) + AES-256-GCM (12-byte random nonce + AAD) so both message confidentiality and integrity are enforced.
- **LSB Pixel Embedding:** Stores a 32-bit length header followed by encrypted bytes across the RGB least significant bits using **Pillow**, preserving lossless PNG output.
- **Image Quality & Capacity Evaluation:** Calculates maximum payload capacity per resolution along with MSE and PSNR distortion metrics.

## Quick Start

```bash
pip install -r requirements.txt

# Encrypt and embed a secret message
python -m cryptosteg.cli embed -i cover.png -o stego.png -m "Confidential payload" -p "YourStrongPassword"

# Extract and decrypt
python -m cryptosteg.cli extract -i stego.png -p "YourStrongPassword"

# Check image capacity or benchmark across resolutions
python -m cryptosteg.cli capacity -i cover.png
python -m cryptosteg.cli benchmark
```

## Running Tests

```bash
pytest -v
```
