from __future__ import annotations

import socket


def build_magic_packet(mac_address: str) -> bytes:
    clean_mac = mac_address.replace(":", "").replace("-", "").strip()
    if len(clean_mac) != 12:
        raise ValueError(f"Invalid MAC address: {mac_address}")
    return b"\xff" * 6 + bytes.fromhex(clean_mac) * 16


def send_wol(
    mac_address: str,
    broadcast_ip: str = "255.255.255.255",
    port: int = 9,
) -> None:
    magic_packet = build_magic_packet(mac_address)
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.sendto(magic_packet, (broadcast_ip, port))
