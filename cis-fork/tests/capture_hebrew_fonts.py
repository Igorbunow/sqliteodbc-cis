"""Compatibility entry point for the original Hebrew font trial."""
from pathlib import Path
import runpy
import sys


if __name__ == '__main__':
    runner = Path(__file__).resolve().with_name('capture_locale_fonts.py')
    sys.exit(runpy.run_path(str(runner))['main'](default_locale='he-IL'))
