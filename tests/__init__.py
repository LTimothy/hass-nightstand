"""Tests for the Nightstand integration."""

import importlib
import sys

try:
  import pytest_homeassistant  # noqa: F401
except ImportError:
  # Before Home Assistant 2026.11 the test helpers ship under their old name.
  sys.modules['pytest_homeassistant'] = importlib.import_module(
    'pytest_homeassistant_custom_component'
  )
