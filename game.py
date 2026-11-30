"""Logika game suit, sengaja dipisah dari UI supaya mudah diuji."""
from __future__ import annotations

import re
import secrets
from dataclasses import dataclass, field

MOVES = {'batu': '✊', 'gunting': '✌️', 'kertas': '✋'}
BEATS = {'batu': 'gunting', 'gunting': 'kertas', 'kertas': 'batu'}

CODE_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'  # tanpa O/0 dan I/1
CODE_PATTERN = re.compile(f'[{CODE_ALPHABET}]{{6}}')
MAX_ROOMS = 500  # batas kasar supaya memori server tidak bisa diisi tanpa henti


def judge(a: str, b: str) -> int:
    """1 jika a menang, -1 jika b menang, 0 jika seri."""
    if a == b:
        return 0
    return 1 if BEATS[a] == b else -1


def new_code() -> str:
    return ''.join(secrets.choice(CODE_ALPHABET) for _ in range(6))


@dataclass
class Room:
    players: list[str] = field(default_factory=list)
    scores: dict[str, int] = field(default_factory=dict)
    choices: dict[str, str] = field(default_factory=dict)  # ronde berjalan (rahasia)
    last_result: dict[str, str] | None = None  # pilihan ronde terakhir yang sudah dibuka
    round_no: int = 1
    version: int = 0  # naik setiap ada perubahan, dipakai UI untuk refresh

    def join(self, pid: str) -> bool:
        if pid in self.players:
            return True
        if len(self.players) >= 2:
            return False
        self.players.append(pid)
        self.scores[pid] = 0
        self.version += 1
        return True

    def leave(self, pid: str) -> None:
        if pid not in self.players:
            return
        self.players.remove(pid)
        # lawan berganti = pertandingan baru
        self.scores = {p: 0 for p in self.players}
        self.choices.clear()
        self.last_result = None
        self.round_no += 1
        self.version += 1

    def opponent(self, pid: str) -> str | None:
        return next((p for p in self.players if p != pid), None)

    def choose(self, pid: str, move: str, round_no: int) -> bool:
        """Simpan pilihan. Semua validasi dilakukan di server."""
        if (
            move not in MOVES
            or pid not in self.players
            or len(self.players) != 2
            or pid in self.choices  # tidak boleh ganti pilihan
            or round_no != self.round_no  # klik basi dari ronde sebelumnya
        ):
            return False
        self.choices[pid] = move
        if len(self.choices) == 2:
            self._finish_round()
        self.version += 1
        return True

    def _finish_round(self) -> None:
        a, b = self.players
        outcome = judge(self.choices[a], self.choices[b])
        if outcome:
            self.scores[a if outcome == 1 else b] += 1
        self.last_result = dict(self.choices)
        self.choices.clear()
        self.round_no += 1


rooms: dict[str, Room] = {}


def join_room(code: str, pid: str) -> Room | None:
    """Masuk ke room (dibuat bila belum ada). None jika penuh."""
    room = rooms.get(code)
    if room is None:
        if len(rooms) >= MAX_ROOMS:
            return None
        room = rooms[code] = Room()
    return room if room.join(pid) else None


def leave_room(code: str, pid: str) -> None:
    room = rooms.get(code)
    if room is None:
        return
    room.leave(pid)
    if not room.players:
        del rooms[code]
