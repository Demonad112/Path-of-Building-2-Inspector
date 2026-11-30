#!/usr/bin/env python3
"""pob2-workbench CLI (self-contained skill launcher): decode, inspect and optimize a PoB2 build."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from pob2_workbench.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
