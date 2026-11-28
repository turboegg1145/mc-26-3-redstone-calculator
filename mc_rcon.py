#!/usr/bin/env python3
"""Minimal zero-dependency Minecraft RCON client + test helper."""
import socket
import struct
import time


class MCRcon:
    def __init__(self, host="127.0.0.1", port=25575, password="redstone263", timeout=180.0):
        self.host = host
        self.port = port
        self.password = password
        self.timeout = timeout
        self.sock = None
        self.req_id = 1

    def connect(self, retries=30, delay=1.0):
        last_err = None
        for _ in range(retries):
            try:
                s = socket.create_connection((self.host, self.port), timeout=self.timeout)
                self.sock = s
                self._send_packet(3, self.password)
                resp_id, resp_type, _ = self._recv_packet()
                if resp_id == -1:
                    raise RuntimeError("RCON authentication failed")
                return self
            except Exception as e:
                last_err = e
                time.sleep(delay)
        raise RuntimeError(f"Could not connect to RCON: {last_err}")

    def close(self):
        if self.sock:
            self.sock.close()
            self.sock = None

    def __enter__(self):
        return self.connect()

    def __exit__(self, *args):
        self.close()

    def _send_packet(self, pkt_type: int, payload: str) -> int:
        rid = self.req_id
        self.req_id += 1
        data = payload.encode("utf-8")
        pkt = struct.pack("<ii", rid, pkt_type) + data + b"\x00\x00"
        self.sock.sendall(struct.pack("<i", len(pkt)) + pkt)
        return rid

    def _recv_exact(self, n: int) -> bytes:
        buf = bytearray()
        while len(buf) < n:
            chunk = self.sock.recv(n - len(buf))
            if not chunk:
                raise ConnectionError("RCON socket closed")
            buf.extend(chunk)
        return bytes(buf)

    def _recv_packet(self):
        (length,) = struct.unpack("<i", self._recv_exact(4))
        body = self._recv_exact(length)
        rid, rtype = struct.unpack("<ii", body[:8])
        payload = body[8:-2].decode("utf-8", errors="replace")
        return rid, rtype, payload

    def cmd(self, command: str) -> str:
        rid = self._send_packet(2, command)
        while True:
            resp_id, _, payload = self._recv_packet()
            if resp_id == rid:
                return payload

    def tick_sprint(self, ticks: int):
        """Fast-forward game ticks and wait until sprint finishes."""
        self.cmd(f"tick sprint {ticks}t")
        # Poll tick query until sprint completes (no longer sprinting)
        for _ in range(2400):
            res = self.cmd("tick query")
            if "sprinting" not in res.lower():
                return res
            time.sleep(0.25)
        return self.cmd("tick query")

    def read_lamp(self, x: int, y: int, z: int) -> int:
        res = self.cmd(f"execute if block {x} {y} {z} minecraft:redstone_lamp[lit=true]")
        return 1 if "Test passed" in res else 0

    def read_block_matches(self, x: int, y: int, z: int, pred: str) -> bool:
        res = self.cmd(f"execute if block {x} {y} {z} {pred}")
        return "Test passed" in res


if __name__ == "__main__":
    with MCRcon() as r:
        print("Connected! Version / tick query:")
        print(r.cmd("tick query"))
        print(r.cmd("gamerule maxCommandChainLength 1000000"))
