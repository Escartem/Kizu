#!/usr/bin/env python3
"""Kizu command line: compile a Python file into a Scratch 3 project.

    python kizu.py examples/triangle.py -o triangle.sb3
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src'))

from cli import main  # noqa: E402

if __name__ == '__main__':
    sys.exit(main())
