"""Jalankan sebagai modul: py -m compressku (Windows) / python -m compressku."""
import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
