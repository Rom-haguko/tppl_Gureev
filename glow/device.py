import os
import select
import termios
import time

from errors import DeviceError


class SerialDevice:
    def __init__(
        self,
        port: str,
        baudrate: int = 115200,
        timeout: float = 1.0,
        ready_timeout: float = 3.0,
    ) -> None:
        self.port = port
        self.baudrate = baudrate
        self.timeout = timeout
        self.ready_timeout = ready_timeout
        self._fd: int | None = None

    def open(self) -> None:
        try:
            self._fd = os.open(
                self.port,
                os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK,
            )
        except OSError as exc:
            raise DeviceError(f"cannot open port '{self.port}': {exc}") from exc

        try:
            self._configure_port(self._fd)
        except termios.error:
            pass

        self._wait_ready()

    def _wait_ready(self) -> None:
        deadline = time.monotonic() + self.ready_timeout
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            line = self._readline(remaining)
            if line == "READY":
                break

    def _configure_port(self, fd: int) -> None:
        attrs = termios.tcgetattr(fd)
        baud = getattr(termios, f"B{self.baudrate}", None)
        if baud is None:
            raise DeviceError(f"unsupported baudrate {self.baudrate}")

        attrs[0] &= ~(
            termios.IGNBRK
            | termios.BRKINT
            | termios.PARMRK
            | termios.ISTRIP
            | termios.INLCR
            | termios.IGNCR
            | termios.ICRNL
            | termios.IXON
            | termios.IXOFF
            | termios.IXANY
        )
        attrs[1] &= ~termios.OPOST
        attrs[2] &= ~(
            termios.CSIZE
            | termios.PARENB
            | termios.CSTOPB
            | getattr(termios, "CRTSCTS", 0)
        )
        attrs[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
        attrs[3] &= ~(
            termios.ECHO
            | termios.ECHONL
            | termios.ICANON
            | termios.ISIG
            | termios.IEXTEN
        )
        attrs[4] = baud
        attrs[5] = baud
        attrs[6][termios.VMIN] = 0
        attrs[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSANOW, attrs)

    def _readline(self, timeout: float) -> str:
        if self._fd is None:
            raise DeviceError("serial port is not open")

        deadline = time.monotonic() + timeout
        buf = bytearray()
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            ready, _, _ = select.select([self._fd], [], [], remaining)
            if not ready:
                break
            chunk = os.read(self._fd, 1)
            if not chunk:
                break
            if chunk == b"\n":
                break
            if chunk != b"\r":
                buf.extend(chunk)
        return buf.decode("utf-8", errors="ignore").strip()

    def send_frame(self, frame: str) -> str:
        if self._fd is None:
            raise DeviceError("serial port is not open")

        data = (frame + "\n").encode("utf-8")
        try:
            view = memoryview(data)
            written = 0
            while written < len(data):
                _, writable, _ = select.select([], [self._fd], [], self.timeout)
                if not writable:
                    raise DeviceError(f"write timeout on '{self.port}'")
                written += os.write(self._fd, view[written:])
        except OSError as exc:
            raise DeviceError(f"failed to write to '{self.port}': {exc}") from exc

        response = self._readline(self.timeout)
        if response == "READY":
            response = self._readline(self.timeout)
        if response != "OK":
            detail = response if response else "no response"
            raise DeviceError(f"device rejected frame '{frame}': {detail}")
        return response

    def close(self) -> None:
        if self._fd is not None:
            try:
                os.close(self._fd)
            finally:
                self._fd = None

    def __enter__(self) -> "SerialDevice":
        self.open()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.close()
