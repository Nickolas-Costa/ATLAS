"""Compatibilidade para o antigo ponto de entrada; use app.py."""

import sys

from app import main


if __name__ == "__main__":
    sys.exit(main())
