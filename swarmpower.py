#!/usr/bin/env python3
"""Backward-compatible shim: swarmpower.py delegates to superswarm.py."""
from superswarm import main

if __name__ == "__main__":
    raise SystemExit(main())
