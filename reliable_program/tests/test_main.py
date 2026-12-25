import csv
import queue
import socket
import struct
import tempfile
import threading
import time
import unittest
from pathlib import Path

from src.config import AUTH_KEY, AUTH_OK, SERVERS, HostSelector, ServerConfig, ServerStats
from src.protocol import is_valid_values, parse_packet
from src.requester import Requester
from src.writer import CsvWriter


def build_packet(fmt, *values):
    payload = struct.pack(fmt, *values)
    checksum = sum(payload) % 256
    return payload + bytes([checksum])


class ProtocolTests(unittest.TestCase):
    def test_valid_temp_pressure_packet(self):
        config = SERVERS[0]
        packet = build_packet(config.packet_format, 1765358400123456, 21.5, 1013)
        row = parse_packet(packet, config)
        self.assertIsNotNone(row)
        self.assertEqual(row[0], 1765358400123456)
        self.assertAlmostEqual(row[1], 21.5, places=4)
        self.assertEqual(row[2], 1013)

    def test_valid_accel_packet(self):
        config = SERVERS[1]
        packet = build_packet(config.packet_format, 1765358400123456, -10, 0, 42)
        row = parse_packet(packet, config)
        self.assertEqual(row, (1765358400123456, -10, 0, 42))

    def test_invalid_checksum_rejected(self):
        config = SERVERS[0]
        packet = bytearray(build_packet(config.packet_format, 1000, 20.0, 1000))
        packet[-1] = (packet[-1] + 1) % 256
        self.assertIsNone(parse_packet(bytes(packet), config))

    def test_invalid_length_rejected(self):
        config = SERVERS[1]
        self.assertIsNone(parse_packet(b"short", config))

    def test_out_of_range_values_parsed_but_filtered_on_save(self):
        temp_pkt = build_packet(SERVERS[0].packet_format, 1000, 999.99, -500)
        accel_pkt = build_packet(SERVERS[1].packet_format, 1000, 5000, 0, 0)
        temp_row = parse_packet(temp_pkt, SERVERS[0])
        accel_row = parse_packet(accel_pkt, SERVERS[1])
        self.assertIsNotNone(temp_row)
        self.assertIsNotNone(accel_row)
        self.assertFalse(is_valid_values(temp_row, SERVERS[0]))
        self.assertFalse(is_valid_values(accel_row, SERVERS[1]))


class HostSelectorTests(unittest.TestCase):
    def test_switches_and_wraps_around(self):
        selector = HostSelector(("host1", "host2"))
        self.assertEqual(selector.current(), "host1")
        selector.switch("host1")
        self.assertEqual(selector.current(), "host2")
        selector.switch("host1")
        self.assertEqual(selector.current(), "host2")
        selector.switch("host2")
        self.assertEqual(selector.current(), "host1")


class CsvWriterTests(unittest.TestCase):
    def test_deduplicates_and_writes_csv(self):
        data_queue = queue.Queue()
        stats = ServerStats()
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "out.csv"
            writer = CsvWriter(path, ("timestamp_us", "x", "y", "z"), data_queue, stats, SERVERS[1])
            thread = threading.Thread(target=writer)
            thread.start()

            data_queue.put((1, 10, 20, 30))
            data_queue.put((1, 10, 20, 30))
            data_queue.put((3, 5000, 0, 0))
            data_queue.put((2, 11, 21, 31))
            data_queue.put(None)
            thread.join(timeout=2)

            with open(path, newline="", encoding="utf-8") as file:
                rows = list(csv.reader(file))

        self.assertEqual(stats.saved, 2)
        self.assertEqual(
            rows,
            [
                ["timestamp_us", "x", "y", "z"],
                ["1", "10", "20", "30"],
                ["2", "11", "21", "31"],
            ],
        )


class RequesterTests(unittest.TestCase):
    def _run_with_server(self, handle_client, settle=0.0):
        server_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        server_sock.bind(("127.0.0.1", 0))
        port = server_sock.getsockname()[1]
        server_sock.listen(1)

        def serve():
            try:
                conn, _ = server_sock.accept()
                with conn:
                    if conn.recv(64) != AUTH_KEY:
                        return
                    conn.sendall(AUTH_OK)
                    handle_client(conn)
            finally:
                server_sock.close()

        server_thread = threading.Thread(target=serve, daemon=True)
        server_thread.start()

        config = ServerConfig("test", port, ">Qiii", 21, "unused.csv", ("timestamp_us", "x", "y", "z"))
        data_queue = queue.Queue()
        stats = ServerStats()
        stop_event = threading.Event()
        requester = Requester(
            config,
            HostSelector(("127.0.0.1",)),
            data_queue,
            stats,
            stop_event,
            time.monotonic() + 1.0,
        )

        client_thread = threading.Thread(target=requester)
        client_thread.start()
        row = data_queue.get(timeout=2)
        if settle:
            time.sleep(settle)
        stop_event.set()
        client_thread.join(timeout=2)
        server_thread.join(timeout=2)
        return row, stats

    def test_collects_valid_and_skips_bad_packets(self):
        valid_pkt = build_packet(">Qiii", 123456, 1, 2, 3)
        bad_pkt = valid_pkt[:-1] + bytes([(valid_pkt[-1] + 1) % 256])

        def handle(conn):
            for pkt in (valid_pkt, bad_pkt):
                if conn.recv(64) != b"get":
                    break
                conn.sendall(pkt)

        row, stats = self._run_with_server(handle, settle=0.1)
        self.assertEqual(row, (123456, 1, 2, 3))
        self.assertGreaterEqual(stats.received, 2)
        self.assertEqual(stats.valid, 1)

    def test_reassembles_fragmented_packet(self):
        valid_pkt = build_packet(">Qiii", 654321, 4, 5, 6)

        def handle(conn):
            if conn.recv(64) == b"get":
                conn.sendall(valid_pkt[:9])
                time.sleep(0.05)
                conn.sendall(valid_pkt[9:])

        row, stats = self._run_with_server(handle)
        self.assertEqual(row, (654321, 4, 5, 6))
        self.assertEqual(stats.valid, 1)


if __name__ == "__main__":
    unittest.main()
