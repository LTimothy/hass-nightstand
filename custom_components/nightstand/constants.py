"""Constants for the Free Sleep integration."""

from typing import Final, Literal

DOMAIN: Final = 'nightstand'

DEVICE_STATUS_ENDPOINT: Final = '/api/deviceStatus'
JOBS_ENDPOINT: Final = '/api/jobs'
SERVICES_ENDPOINT: Final = '/api/services'
SETTINGS_ENDPOINT: Final = '/api/settings'
VITALS_SUMMARY_ENDPOINT: Final = '/api/metrics/vitals/summary'
PRESENCE_ENDPOINT: Final = '/api/metrics/presence'
SLEEP_ENDPOINT: Final = '/api/metrics/sleep'
SLEEP_SCORE_ENDPOINT: Final = '/api/metrics/sleep-score'
NEXT_ALARM_ENDPOINT: Final = '/api/alarms/next'
MISSED_ALARMS_ENDPOINT: Final = '/api/alarms/missed'
ALARM_SNOOZE_ENDPOINT: Final = '/api/alarm/snooze'
RHYTHM_SLEEPS_ENDPOINT: Final = '/api/rhythms/sleeps'
EVENTS_ENDPOINT: Final = '/ws/events'
RELEASES_URL: Final = (
  'https://raw.githubusercontent.com/LTimothy/nightstand/main/releases.json'
)
RELEASE_TAG_URL: Final = 'https://github.com/LTimothy/nightstand/releases/tag/v'

HELLO_TIMEOUT_S: Final = 10
RECONNECT_MIN_S: Final = 1
RECONNECT_MAX_S: Final = 30
WS_HEARTBEAT_S: Final = 30
LOG_ECHO_S: Final = 30
SLEEP_SCORE_INTERVAL_S: Final = 15 * 60
RELEASES_INTERVAL_S: Final = 6 * 60 * 60
# Polls run every 30 s, so a failed fetch waits before asking GitHub again.
RELEASES_RETRY_S: Final = 15 * 60
# The server's PRESENCE_STALE_MS: the stream reports about once a minute.
PRESENCE_STALE_S: Final = 5 * 60
# The nightly analysis runs at noon, so a night can be a day old when scored.
SLEEP_LOOKBACK_H: Final = 48

EIGHT_SLEEP_MIN_TEMPERATURE_F: Final = 55
EIGHT_SLEEP_MAX_TEMPERATURE_F: Final = 110
EIGHT_SLEEP_TEMPERATURE_STEP_F: Final = 0.5

PodSide = Literal['left', 'right']

TAP_EVENT_TYPES: Final = {
  'doubleTap': 'double_tap',
  'tripleTap': 'triple_tap',
  'quadTap': 'quad_tap',
}
BUTTON_EVENT_TYPES: Final = {
  'top': 'plus',
  'bottom': 'minus',
  'middle': 'center',
}
# A Pod 5 hub with a Pod 5 cover reports plus and minus as taps.
TAP_BUTTONS: Final = {'tripleTap': 'top', 'doubleTap': 'bottom'}
