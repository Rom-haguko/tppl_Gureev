import socket
import time

from .config import AUTH_KEY, AUTH_OK, GET_CMD, MAX_CONSECUTIVE_BAD, RECONNECT_DELAY, SOCKET_TIMEOUT
from .protocol import parse_packet


class Requester:
    def __init__(self, config, hosts, data_queue, stats, stop_event, end_time):
        self.config = config
        self.hosts = hosts
        self.data_queue = data_queue
        self.stats = stats
        self.stop_event = stop_event
        self.end_time = end_time
        self.sock = None

    def _remaining_time(self):
        return self.end_time - time.monotonic()

    def _socket_timeout(self):
        remaining = self._remaining_time()
        if remaining <= 0:
            return 0.0
        return min(SOCKET_TIMEOUT, remaining)

    def _close(self):
        if self.sock is not None:
            try:
                self.sock.close()
            except OSError:
                pass
            self.sock = None

    def _connect(self):
        timeout = self._socket_timeout()
        if timeout <= 0:
            return False

        host = self.hosts.current()
        sock = None
        try:
            sock = socket.create_connection((host, self.config.port), timeout=timeout)
            sock.settimeout(timeout)
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            sock.sendall(AUTH_KEY)
            response = sock.recv(1024)
            if response != AUTH_OK:
                sock.close()
                self.hosts.switch(host)
                return False
            self.sock = sock
            return True
        except OSError:
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
            self.hosts.switch(host)
            return False

    def _recv_packet(self, timeout):
        deadline = time.monotonic() + timeout
        data = bytearray()
        while len(data) < self.config.packet_size:
            left = deadline - time.monotonic()
            if left <= 0 or self.stop_event.is_set():
                raise TimeoutError
            self.sock.settimeout(left)
            chunk = self.sock.recv(self.config.packet_size - len(data))
            if not chunk:
                raise ConnectionError
            data.extend(chunk)
        return bytes(data)

    def __call__(self):
        consecutive_bad = 0
        try:
            while not self.stop_event.is_set() and self._remaining_time() > 0:
                if self.sock is None:
                    consecutive_bad = 0
                    if not self._connect():
                        self.stop_event.wait(min(RECONNECT_DELAY, max(0.0, self._remaining_time())))
                        continue

                timeout = self._socket_timeout()
                if timeout <= 0:
                    break

                try:
                    self.sock.settimeout(timeout)
                    self.sock.sendall(GET_CMD)
                    packet = self._recv_packet(timeout)
                except OSError:
                    self._close()
                    continue

                if not packet:
                    self._close()
                    continue

                self.stats.add_received()
                row = parse_packet(packet, self.config)
                if row is not None:
                    consecutive_bad = 0
                    self.stats.add_valid()
                    self.data_queue.put(row)
                else:
                    consecutive_bad += 1
                    if len(packet) != self.config.packet_size or consecutive_bad >= MAX_CONSECUTIVE_BAD:
                        self._close()
        finally:
            self._close()
