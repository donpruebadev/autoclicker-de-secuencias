"""Lanzador del autoclicker. Doble click en este archivo (no abre consola)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from clicker.ui import main  # noqa: E402

if __name__ == "__main__":
    main()
