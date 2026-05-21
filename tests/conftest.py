"""
conftest.py – shared pytest fixtures.
"""
import sys
import os

# Ensure the src layout is on the path for all tests
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
