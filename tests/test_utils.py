"""Tests for the `utils` module."""

from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from homeassistant.const import UnitOfTemperature

from custom_components.nightstand.utils import (
  is_schedule_paused,
  latest_release,
  tonight_only_end,
  unit_to_fahrenheit,
)

BERLIN = ZoneInfo('Europe/Berlin')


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


@pytest.mark.parametrize(
  ('now', 'power_offs', 'expected'),
  [
    # Tonight's power off, within a day.
    (
      datetime(2026, 11, 27, 21, 0, tzinfo=BERLIN),
      [datetime(2026, 11, 28, 6, 0, tzinfo=UTC)],
      datetime(2026, 11, 28, 7, 0, tzinfo=BERLIN),
    ),
    # The earliest power off after now wins; past ones are ignored.
    (
      datetime(2026, 11, 27, 21, 0, tzinfo=BERLIN),
      [
        datetime(2026, 11, 27, 6, 0, tzinfo=UTC),
        datetime(2026, 11, 29, 6, 0, tzinfo=UTC),
        datetime(2026, 11, 28, 6, 0, tzinfo=UTC),
      ],
      datetime(2026, 11, 28, 7, 0, tzinfo=BERLIN),
    ),
    # A power off more than a day away falls back to noon tomorrow.
    (
      datetime(2026, 11, 27, 21, 0, tzinfo=BERLIN),
      [datetime(2026, 11, 29, 6, 0, tzinfo=UTC)],
      datetime(2026, 11, 28, 12, 0, tzinfo=BERLIN),
    ),
    # Before 6 AM tonight is still going, so noon today.
    (
      datetime(2026, 11, 27, 5, 59, tzinfo=BERLIN),
      [],
      datetime(2026, 11, 27, 12, 0, tzinfo=BERLIN),
    ),
    (
      datetime(2026, 11, 27, 6, 0, tzinfo=BERLIN),
      [],
      datetime(2026, 11, 28, 12, 0, tzinfo=BERLIN),
    ),
    # Noon tomorrow keeps its wall time across a clock change.
    (
      datetime(2026, 10, 24, 22, 0, tzinfo=BERLIN),
      [],
      datetime(2026, 10, 25, 12, 0, tzinfo=BERLIN),
    ),
  ],
)
def test_tonight_only_end(
  now: datetime, power_offs: list[datetime], expected: datetime
) -> None:
  """The pause ends as the app's Tonight only option computes it."""
  end = tonight_only_end(power_offs, now)
  assert end == expected
  assert end.utcoffset() == expected.utcoffset()


NOW = datetime(2026, 11, 27, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
  ('pause', 'expected'),
  [
    (None, False),
    ({'active': False, 'expiresAt': ''}, False),
    ({'active': True, 'expiresAt': ''}, True),
    (
      {'active': True, 'expiresAt': (NOW + timedelta(hours=1)).isoformat()},
      True,
    ),
    ({'active': True, 'expiresAt': NOW.isoformat()}, False),
    (
      {'active': False, 'expiresAt': (NOW + timedelta(hours=1)).isoformat()},
      False,
    ),
    ({'active': True, 'expiresAt': 'soon'}, False),
  ],
)
def test_is_schedule_paused(
  pause: dict[str, object] | None, expected: bool
) -> None:
  """A pause counts while active and before its end, if it has one."""
  assert is_schedule_paused(pause, NOW) is expected


RELEASES = [
  {'kind': 'bundle', 'version': '3.12.0', 'channel': 'beta'},
  {'kind': 'bundle', 'version': '3.13.0-beta.1', 'channel': 'beta'},
  {'kind': 'bundle', 'version': '3.11.1', 'channel': 'stable'},
  {'kind': 'bundle', 'version': '3.9.0', 'channel': 'stable'},
]


@pytest.mark.parametrize(
  ('releases', 'channel', 'expected'),
  [
    (RELEASES, 'stable', '3.11.1'),
    (RELEASES, 'beta', '3.13.0-beta.1'),
    (RELEASES, 'nightly', '3.11.1'),
    (
      [
        None,
        'garbage',
        {'kind': 'bundle', 'version': 'x', 'channel': 'stable'},
        {'kind': 'bundle', 'version': 4, 'channel': 'stable'},
        {'kind': 'bundle', 'version': '9.0.0', 'channel': 'nightly'},
        {'kind': 'future', 'version': '9.0.0', 'channel': 'stable'},
        {'kind': 'bundle', 'version': '9.0.0-rc.1', 'channel': 'stable'},
        {'version': '3.1.0', 'channel': 'stable'},
        {'kind': 'agent', 'version': '3.0.0', 'channel': 'stable'},
      ],
      'stable',
      '3.0.0',
    ),
    ([], 'beta', None),
  ],
)
def test_latest_release(
  releases: list, channel: str, expected: str | None
) -> None:
  """The newest release on a channel or a more stable one."""
  assert latest_release(releases, channel) == expected
