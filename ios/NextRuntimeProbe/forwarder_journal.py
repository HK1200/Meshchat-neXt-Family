# SPDX-License-Identifier: 0BSD
"""Bounded forwarding work saved in the inbox's own SQLite transaction.

Queue methods never commit the caller's transaction. Delivery stages commit
before the router sees a packet; restart retries retain its signed identifier.
"""

import hashlib
import time

MAX_PACKET = 11_000_000
MAX_BYTES = 50_000_000
MAX_PENDING = 100
MAX_COMPLETED = 512


class QueueFullError(ValueError):
    """The optional forwarding queue has reached its storage bound."""


class ForwardJournal:
    def __init__(self, database):
        self.db = database
        self.db.execute("""CREATE TABLE IF NOT EXISTS next_forwarding_work (
            key TEXT PRIMARY KEY, input_hash TEXT NOT NULL,
            input_packet BLOB, input_public_key BLOB,
            target TEXT NOT NULL, reply INTEGER NOT NULL,
            output_packet BLOB, output_hash TEXT, recipient_key BLOB,
            status TEXT NOT NULL, attempts INTEGER NOT NULL DEFAULT 0,
            retry_at REAL NOT NULL DEFAULT 0, error TEXT NOT NULL DEFAULT '',
            finished_at REAL)""")
        self.db.commit()

    def rows(self, *, pending_only=True, packets=True):
        columns = (
            "*" if packets else "key, target, reply, status, attempts, retry_at, error"
        )
        cursor = self.db.execute(
            "SELECT "
            + columns
            + " FROM next_forwarding_work"
            + (" WHERE status = 'pending'" if pending_only else "")
            + " ORDER BY rowid"
        )
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row)) for row in cursor.fetchall()]

    def get(self, key):
        cursor = self.db.execute(
            "SELECT * FROM next_forwarding_work WHERE key = ? AND status = 'pending'",
            (key,),
        )
        row = cursor.fetchone()
        return (
            dict(zip([column[0] for column in cursor.description], row))
            if row is not None
            else None
        )

    def enqueue(self, message_hash, packet, public_key, plans):
        if (
            not isinstance(packet, bytes)
            or not 96 < len(packet) <= MAX_PACKET
            or not isinstance(public_key, bytes)
            or len(public_key) != 64
        ):
            raise ValueError("The signed forwarding packet is invalid or too large")
        rows = []
        for target, reply in dict.fromkeys(plans):
            key = hashlib.sha256(
                bytes.fromhex(message_hash) + bytes.fromhex(target) + bytes([reply])
            ).hexdigest()
            if not self.db.execute(
                "SELECT 1 FROM next_forwarding_work WHERE key = ?", (key,)
            ).fetchone():
                rows.append((key, message_hash, packet, public_key, target, int(reply)))
        count, size = self.db.execute("""SELECT COUNT(*), COALESCE(SUM(
            length(input_packet) + COALESCE(length(output_packet), 0)), 0)
            FROM next_forwarding_work WHERE status = 'pending'""").fetchone()
        if (
            count + len(rows) > MAX_PENDING
            or size + len(packet) * len(rows) > MAX_BYTES
        ):
            raise QueueFullError(
                "The forwarding queue is full. The original remains in the inbox."
            )
        self.db.executemany(
            """INSERT INTO next_forwarding_work
            (key, input_hash, input_packet, input_public_key, target, reply, status)
            VALUES (?, ?, ?, ?, ?, ?, 'pending')""",
            rows,
        )
        return len(rows)

    def record_capacity_failure(self, message_hash, plans, error):
        # Retain only small failure metadata, never exceed the packet budget.
        for target, reply in dict.fromkeys(plans):
            key = hashlib.sha256(
                bytes.fromhex(message_hash) + bytes.fromhex(target) + bytes([reply])
            ).hexdigest()
            self.db.execute(
                """INSERT OR IGNORE INTO next_forwarding_work
                (key, input_hash, target, reply, status, error, finished_at)
                VALUES (?, ?, ?, ?, 'failed', ?, ?)""",
                (key, message_hash, target, int(reply), error[:200], time.time()),
            )
        self.prune_completed()

    def prune_completed(self):
        self.db.execute(
            """DELETE FROM next_forwarding_work WHERE key IN (
            SELECT key FROM next_forwarding_work WHERE status != 'pending'
            ORDER BY finished_at DESC LIMIT -1 OFFSET ?)""",
            (MAX_COMPLETED,),
        )

    def stage(self, key, message, recipient_key):
        packet = message.packed
        if not isinstance(packet, bytes) or not 96 < len(packet) <= MAX_PACKET:
            raise ValueError("The forwarded packet is too large")
        size = self.db.execute("""SELECT COALESCE(SUM(length(input_packet)
            + COALESCE(length(output_packet), 0)), 0)
            FROM next_forwarding_work WHERE status = 'pending'""").fetchone()[0]
        previous = self.db.execute(
            "SELECT output_packet, output_hash FROM next_forwarding_work WHERE key = ? AND status = 'pending'",
            (key,),
        ).fetchone()
        if previous is None:
            return False
        if previous[0] is not None:
            if previous[1] != message.hash.hex():
                raise ValueError("The saved forwarding identifier cannot change")
            return True
        if size + len(packet) > MAX_BYTES:
            raise ValueError(
                "The forwarding queue is full. The original remains in the inbox."
            )
        self.db.execute(
            """UPDATE next_forwarding_work SET output_packet = ?,
            output_hash = ?, recipient_key = ? WHERE key = ? AND status = 'pending'""",
            (packet, message.hash.hex(), recipient_key, key),
        )
        return True

    def finish(self, key, status, *, error=""):
        if status not in ("delivered", "cancelled", "failed"):
            raise ValueError("Invalid forwarding result")
        changed = self.db.execute(
            """UPDATE next_forwarding_work SET status = ?,
            input_packet = NULL, input_public_key = NULL, output_packet = NULL,
            recipient_key = NULL, finished_at = ?, error = ? WHERE key = ? AND status = 'pending'""",
            (status, time.time(), error[:200], key),
        ).rowcount
        self.prune_completed()
        return changed == 1

    def retry(self, key, error):
        self.db.execute(
            """UPDATE next_forwarding_work SET attempts = attempts + 1,
            retry_at = ? + MIN(300, 2 << MIN(attempts, 7)), error = ?
            WHERE key = ? AND status = 'pending'""",
            (time.time(), error[:200], key),
        )
