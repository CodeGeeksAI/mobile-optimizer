#!/usr/bin/env python3
"""Entry point of the mobile-optimizer command line tool.

Usage: python3 mobile_optimizer.py --help
"""

import sys

from mobopt.cli import main

if __name__ == "__main__":
    sys.exit(main())
