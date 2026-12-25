import math
import struct


def is_valid_values(row, config):
    for value, (low, high) in zip(row[1:], config.value_bounds):
        if not math.isfinite(value) or not (low <= value <= high):
            return False
    return True


def parse_packet(packet, config):
    if len(packet) != config.packet_size:
        return None
    if sum(packet[:-1]) % 256 != packet[-1]:
        return None
    try:
        row = struct.unpack(config.packet_format, packet[:-1])
    except struct.error:
        return None
    return row
