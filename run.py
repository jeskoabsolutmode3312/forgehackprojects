"""Start the AEGIS server: python run.py"""
import sys

from app.__main__ import main

sys.exit(main(["serve"]))
