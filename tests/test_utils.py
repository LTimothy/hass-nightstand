"""Tests for the `utils` module."""

import pytest
from homeassistant.const import UnitOfTemperature

from custom_components.nightstand.utils import (
  unit_to_fahrenheit,
)


@pytest.mark.parametrize(
  ('unit', 'value', 'expected'),
  [
    (UnitOfTemperature.CELSIUS, 0, 32),
    (UnitOfTemperature.CELSIUS, 100, 212),
    (UnitOfTemperature.CELSIUS, -40, -40),
    (UnitOfTemperature.KELVIN, 0, -460),
    (UnitOfTemperature.KELVIN, 373.15, 212),
    (UnitOfTemperature.KELVIN, 255.372, 0),
    (UnitOfTemperature.FAHRENHEIT, 32, 32),
    (UnitOfTemperature.FAHRENHEIT, 212, 212),
    (UnitOfTemperature.FAHRENHEIT, -40, -40),
  ],
)
def test_unit_to_fahrenheit(
  unit: UnitOfTemperature, value: float, expected: int
) -> None:
  """Test conversion of temperature values to Fahrenheit."""
  result = unit_to_fahrenheit(unit, value)
  assert result == expected
