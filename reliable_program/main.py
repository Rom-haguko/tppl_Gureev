import argparse
import queue
import threading
import time

from src.config import CONNECTIONS_PER_SERVER, HOSTS, SERVERS, HostSelector, ServerStats
from src.requester import Requester
from src.writer import CsvWriter


def parse_args():
    parser = argparse.ArgumentParser(description="Collect measurements from two sensor servers.")
    parser.add_argument(
        "--duration",
        type=float,
        default=60.0,
        help="Collection duration in seconds (default: 60).",
    )
    args = parser.parse_args()
    if args.duration <= 0:
        parser.error("--duration must be positive")
    return args


def run(duration):
    stop_event = threading.Event()
    end_time = time.monotonic() + duration

    stats_by_server = {}
    queues_by_server = {}
    writer_threads = []
    requester_threads = []

    for config in SERVERS:
        stats = ServerStats()
        data_queue = queue.Queue()
        hosts = HostSelector(HOSTS)

        stats_by_server[config.name] = stats
        queues_by_server[config.name] = data_queue

        writer = CsvWriter(config.output_file, config.headers, data_queue, stats, config)
        writer_thread = threading.Thread(target=writer)
        writer_thread.start()
        writer_threads.append(writer_thread)

        for _ in range(CONNECTIONS_PER_SERVER):
            requester = Requester(config, hosts, data_queue, stats, stop_event, end_time)
            thread = threading.Thread(target=requester)
            thread.start()
            requester_threads.append(thread)

    try:
        while not stop_event.is_set():
            remaining = end_time - time.monotonic()
            if remaining <= 0:
                break
            stop_event.wait(min(0.2, remaining))
    except KeyboardInterrupt:
        pass
    finally:
        stop_event.set()
        for thread in requester_threads:
            thread.join()
        for data_queue in queues_by_server.values():
            data_queue.put(None)
        for writer_thread in writer_threads:
            writer_thread.join()

    for config in SERVERS:
        stats = stats_by_server[config.name]
        print(f"{config.name}: received={stats.received}, valid={stats.valid}, saved={stats.saved}")


def main():
    args = parse_args()
    run(args.duration)


if __name__ == "__main__":
    main()
