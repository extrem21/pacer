"""Talks to the containers: sends jobs to workers and collects the agents' readings."""

import json
import os
import selectors
import socket
import time
from dataclasses import dataclass, field

# Docker Desktop lets containers reach the host's loopback address. On Linux, set this
# to the address of the Docker bridge.
HOST = os.environ.get("PACER_BIND", "127.0.0.1")
WORKER_PORT = int(os.environ.get("WORKER_PORT", "7401"))
AGENT_PORT = int(os.environ.get("AGENT_PORT", "7402"))


@dataclass
class Stalls:
    """Microseconds that work spent waiting, summed over an agent's readings."""

    interval: int = 0
    cpu: int = 0
    memory: int = 0
    io: int = 0


@dataclass(frozen=True)
class Done:
    machine_id: int
    job_id: int
    seconds: float  # measured inside the container


@dataclass
class _Peer:
    connection: socket.socket
    is_agent: bool
    name: str = ""
    buffer: bytes = field(default=b"")


def _listen(port: int) -> socket.socket:
    listener = socket.create_server((HOST, port))
    listener.setblocking(False)
    return listener


class Fleet:
    def __init__(self) -> None:
        self._selector = selectors.DefaultSelector()
        for port, is_agent in ((WORKER_PORT, False), (AGENT_PORT, True)):
            self._selector.register(_listen(port), selectors.EVENT_READ, is_agent)
        self._workers: dict[str, _Peer] = {}
        self.names: list[str] = []  # container names; a machine's id is its place here
        self.stalls: dict[int, Stalls] = {}

    def wait_for_machines(self, count: int, seconds: float = 60) -> None:
        deadline = time.monotonic() + seconds
        while len(self._workers) < count:
            if time.monotonic() > deadline:
                raise TimeoutError(f"only {len(self._workers)} of {count} machines connected")
            self.poll(0.2)
        self.names = sorted(self._workers)
        self.reset_stalls()

    def reset_stalls(self) -> None:
        self.stalls = {i: Stalls() for i in range(len(self.names))}

    def run(self, machine_id: int, job_id: int, slices: int) -> None:
        peer = self._workers[self.names[machine_id]]
        peer.connection.sendall(f"RUN {job_id} {slices}\n".encode())

    def poll(self, timeout: float) -> list[Done]:
        """Wait for news, then return the jobs that have finished."""
        done: list[Done] = []
        for key, _ in self._selector.select(timeout):
            if not isinstance(key.data, _Peer):
                assert isinstance(key.fileobj, socket.socket)
                connection, _ = key.fileobj.accept()
                # Send each small message at once instead of waiting to fill a packet.
                connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self._selector.register(
                    connection, selectors.EVENT_READ, _Peer(connection, bool(key.data))
                )
                continue
            peer = key.data
            try:
                chunk = peer.connection.recv(65536)
            except ConnectionResetError:
                chunk = b""
            if not chunk:
                self._selector.unregister(peer.connection)
                peer.connection.close()
                if not peer.is_agent and peer.name in self.names:
                    raise ConnectionError(f"machine {peer.name} went away")
                self._workers.pop(peer.name, None)
                continue
            # TCP is a stream: a read may hold several messages, or part of one.
            *lines, peer.buffer = (peer.buffer + chunk).split(b"\n")
            for line in lines:
                if peer.is_agent:
                    self._reading(json.loads(line))
                else:
                    self._message(peer, line.decode().split(), done)
        return done

    def _message(self, peer: _Peer, words: list[str], done: list[Done]) -> None:
        if words[0] == "HELLO":
            peer.name = words[1]
            self._workers[peer.name] = peer
        elif words[0] == "DONE" and peer.name in self.names:
            done.append(Done(self.names.index(peer.name), int(words[1]), float(words[2])))

    def _reading(self, reading: dict[str, int | str]) -> None:
        if reading["machine"] not in self.names:
            return
        stalls = self.stalls[self.names.index(str(reading["machine"]))]
        stalls.interval += int(reading["interval_us"])
        stalls.cpu += int(reading["cpu_us"])
        stalls.memory += int(reading["memory_us"])
        stalls.io += int(reading["io_us"])
