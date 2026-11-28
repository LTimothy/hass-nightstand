"""Utility functions used in the Free Sleep integration."""

from homeassistant.const import UnitOfTemperature


def unit_to_fahrenheit(unit: UnitOfTemperature, value: float) -> int:
  """
  Convert a temperature value to Fahrenheit for the given unit (Celsius, Kelvin,
  or Fahrenheit), rounded to the nearest integer.

  :param unit: The current unit of temperature.
  :param value: The temperature value to convert.
  :return: The temperature value in Fahrenheit.
  """
  if unit == UnitOfTemperature.FAHRENHEIT:
    return round(value)

  celsius_value = value - 273.15 if unit == UnitOfTemperature.KELVIN else value
  return round((celsius_value * 1.8) + 32)
