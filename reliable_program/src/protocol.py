import struct


def parse_packet(packet, config):
    if len(packet) != config.packet_size:
        return None
    if sum(packet[:-1]) % 256 != packet[-1]:
        return None
    try:
        return struct.unpack(config.packet_format, packet[:-1])
    except struct.error:
        return None
