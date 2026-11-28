"""Constants for the Free Sleep integration."""

from typing import Final, Literal

DOMAIN: Final = 'nightstand'

DEVICE_STATUS_ENDPOINT: Final = '/api/deviceStatus'
JOBS_ENDPOINT: Final = '/api/jobs'
SERVICES_ENDPOINT: Final = '/api/services'
SETTINGS_ENDPOINT: Final = '/api/settings'
VITALS_SUMMARY_ENDPOINT: Final = '/api/metrics/vitals/summary'
PRESENCE_ENDPOINT: Final = '/api/metrics/presence'
EVENTS_ENDPOINT: Final = '/ws/events'

MIN_SERVER_VERSION: Final = '3.12.0'
HELLO_TIMEOUT_S: Final = 10
RECONNECT_MIN_S: Final = 1
RECONNECT_MAX_S: Final = 30
WS_HEARTBEAT_S: Final = 30

EIGHT_SLEEP_MIN_TEMPERATURE_F: Final = 55
EIGHT_SLEEP_MAX_TEMPERATURE_F: Final = 110
EIGHT_SLEEP_TEMPERATURE_STEP_F: Final = 0.5

PodSide = Literal['left', 'right']


CONF_UPDATE_INTERVAL: Final = 'update_interval'
