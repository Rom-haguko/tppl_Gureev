import threading
from dataclasses import dataclass

HOSTS = ("95.163.237.76", "84.237.21.36")
AUTH_KEY = b"isu_pt"
AUTH_OK = b"granted"
GET_CMD = b"get"
CONNECTIONS_PER_SERVER = 4
SOCKET_TIMEOUT = 2.0
RECONNECT_DELAY = 0.2
MAX_CONSECUTIVE_BAD = 1


@dataclass
class ServerConfig:
    name: str
    port: int
    packet_format: str
    packet_size: int
    output_file: str
    headers: tuple[str, ...]
    value_bounds: tuple[tuple[float, float], ...] = ()


SERVERS = (
    ServerConfig(
        name="server1",
        port=5123,
        packet_format=">Qfh",
        packet_size=15,
        output_file="temp_pressure.csv",
        headers=("timestamp_us", "temperature", "pressure"),
        value_bounds=((-100.0, 200.0), (100, 2000)),
    ),
    ServerConfig(
        name="server2",
        port=5124,
        packet_format=">Qiii",
        packet_size=21,
        output_file="accel.csv",
        headers=("timestamp_us", "x", "y", "z"),
        value_bounds=((-1000, 1000), (-1000, 1000), (-1000, 1000)),
    ),
)


class ServerStats:
    def __init__(self):
        self.received = 0
        self.valid = 0
        self.saved = 0
        self._lock = threading.Lock()

    def add_received(self):
        with self._lock:
            self.received += 1

    def add_valid(self):
        with self._lock:
            self.valid += 1

    def add_saved(self):
        with self._lock:
            self.saved += 1


class HostSelector:
    def __init__(self, hosts):
        self._hosts = tuple(hosts)
        self._index = 0
        self._lock = threading.Lock()

    def current(self):
        with self._lock:
            return self._hosts[self._index]

    def switch(self, failed_host):
        with self._lock:
            if self._hosts[self._index] == failed_host:
                self._index = (self._index + 1) % len(self._hosts)
