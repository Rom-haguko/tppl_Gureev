import csv

from .protocol import is_valid_values


class CsvWriter:
    def __init__(self, filepath, headers, data_queue, stats, config=None):
        self.filepath = filepath
        self.headers = headers
        self.data_queue = data_queue
        self.stats = stats
        self.config = config

    def __call__(self):
        seen = set()
        with open(self.filepath, "w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow(self.headers)
            file.flush()

            while True:
                row = self.data_queue.get()
                if row is None:
                    break
                if self.config is not None and not is_valid_values(row, self.config):
                    continue
                if row in seen:
                    continue
                seen.add(row)
                writer.writerow(row)
                file.flush()
                self.stats.add_saved()
