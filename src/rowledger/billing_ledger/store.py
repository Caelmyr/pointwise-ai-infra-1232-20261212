"""SQLite source of truth for baggage rounds and billing claims."""
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .contracts import LedgerError, ReceiptRecord, TicketRecord


SCHEMA = """
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS rounds (
    round_id TEXT PRIMARY KEY,
    config_version INTEGER NOT NULL,
    allowance TEXT NOT NULL,
    fee_rate TEXT NOT NULL,
    expected_keys TEXT NOT NULL,
    policy TEXT NOT NULL DEFAULT 'whole_wait'
);
CREATE TABLE IF NOT EXISTS segments (
    round_id TEXT NOT NULL,
    segment_id TEXT NOT NULL,
    payload TEXT NOT NULL,
    revision INTEGER NOT NULL,
    PRIMARY KEY(round_id, segment_id)
);
CREATE TABLE IF NOT EXISTS tickets (
    ticket_id TEXT PRIMARY KEY,
    round_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    target TEXT NOT NULL,
    flights TEXT NOT NULL,
    amount TEXT NOT NULL,
    relation TEXT NOT NULL,
    config_version INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    status TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS receipts (
    receipt_id TEXT PRIMARY KEY,
    ticket_id TEXT UNIQUE NOT NULL,
    round_id TEXT NOT NULL,
    target TEXT NOT NULL,
    amount TEXT NOT NULL,
    fingerprint TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS round_state (
    round_id TEXT PRIMARY KEY,
    policy TEXT NOT NULL,
    action TEXT NOT NULL,
    pending_flights TEXT NOT NULL,
    missing_segments TEXT NOT NULL,
    config_version INTEGER NOT NULL,
    fingerprint TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
"""

# Columns added after the first release; applied idempotently on open.
MIGRATIONS = (
    (
        "rounds", "policy",
        "ALTER TABLE rounds ADD COLUMN policy TEXT NOT NULL DEFAULT 'whole_wait'",
    ),
)


class BillingStore:
    def __init__(self, path=":memory:"):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self.connection = sqlite3.connect(path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self.connection.executescript(SCHEMA)
        self._migrate()

    def _migrate(self):
        for table, column, statement in MIGRATIONS:
            columns = {
                row["name"] for row in self.connection.execute(
                    f"PRAGMA table_info({table})"
                )
            }
            if column not in columns:
                self.connection.execute(statement)

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def configure(self, round_id, config_version, allowance, fee_rate,
                  expected_keys, policy="whole_wait"):
        if policy not in ("flight_first", "whole_wait"):
            raise LedgerError("unknown settlement policy")
        expected = {
            str(flight).upper(): sorted({str(key) for key in keys})
            for flight, keys in expected_keys.items()
        }
        encoded = json.dumps(expected, sort_keys=True, separators=(",", ":"))
        with self.connection:
            prior = self.connection.execute(
                "SELECT * FROM rounds WHERE round_id=?", (round_id,)
            ).fetchone()
            if prior is not None:
                same = (
                    prior["config_version"] == int(config_version)
                    and prior["allowance"] == str(allowance)
                    and prior["fee_rate"] == str(fee_rate)
                    and prior["expected_keys"] == encoded
                    and prior["policy"] == str(policy)
                )
                if not same:
                    raise LedgerError("round configuration is frozen")
            else:
                self.connection.execute(
                    "INSERT INTO rounds VALUES(?,?,?,?,?,?)",
                    (round_id, int(config_version), str(allowance),
                     str(fee_rate), encoded, str(policy)),
                )
        return self.round_config(round_id)

    def round_config(self, round_id):
        row = self.connection.execute(
            "SELECT * FROM rounds WHERE round_id=?", (round_id,)
        ).fetchone()
        if row is None:
            raise LedgerError("unknown round")
        keys = [column for column in row.keys()]
        policy = row["policy"] if "policy" in keys else "whole_wait"
        return {
            "round_id": row["round_id"],
            "config_version": row["config_version"],
            "allowance": row["allowance"],
            "fee_rate": row["fee_rate"],
            "policy": policy,
            "expected_keys": {
                flight: tuple(keys)
                for flight, keys in json.loads(row["expected_keys"]).items()
            },
        }

    def put_segments(self, rows):
        count = 0
        with self.connection:
            for payload in rows:
                segment_id = payload["segment_id"]
                round_id = payload["round_id"]
                revision = int(payload["revision"])
                normalized = dict(payload)
                normalized["valid"] = True
                encoded = json.dumps(
                    normalized, ensure_ascii=False, sort_keys=True,
                    separators=(",", ":"),
                )
                prior = self.connection.execute(
                    "SELECT payload,revision FROM segments "
                    "WHERE round_id=? AND segment_id=?", (round_id, segment_id)
                ).fetchone()
                if prior is None or revision > prior["revision"]:
                    self.connection.execute(
                        "INSERT OR REPLACE INTO segments VALUES(?,?,?,?)",
                        (round_id, segment_id, encoded, revision),
                    )
                    count += 1
                elif revision == prior["revision"] and encoded != prior["payload"]:
                    raise LedgerError(
                        f"conflicting segment {segment_id} revision {revision}"
                    )
                elif revision < prior["revision"]:
                    raise LedgerError(
                        f"older segment {segment_id} revision {revision}"
                    )
        return count

    def segments(self, round_id):
        return [
            json.loads(row["payload"])
            for row in self.connection.execute(
                "SELECT payload FROM segments WHERE round_id=? ORDER BY segment_id",
                (round_id,),
            )
        ]

    def issue_ticket(self, round_id, kind, target, flights, amount,
                     relation, version, fingerprint):
        identity = "\0".join([
            round_id, kind, target, json.dumps(sorted(flights)),
            str(amount), relation, str(version), fingerprint,
        ])
        ticket_id = sha256(identity.encode("utf-8")).hexdigest()
        with self.connection:
            prior = self.connection.execute(
                "SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,)
            ).fetchone()
            if prior is None:
                self.connection.execute(
                    "INSERT INTO tickets VALUES(?,?,?,?,?,?,?,?,?,?)",
                    (ticket_id, round_id, kind, target,
                     json.dumps(sorted(flights), separators=(",", ":")),
                     str(amount), relation, int(version), fingerprint, "pending"),
                )
        return self.ticket(ticket_id)

    def ticket(self, ticket_id):
        row = self.connection.execute(
            "SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,)
        ).fetchone()
        if row is None:
            raise LedgerError("unknown ticket")
        return self._ticket(row)

    def tickets(self, round_id=None):
        query = "SELECT * FROM tickets"
        args = ()
        if round_id is not None:
            query += " WHERE round_id=?"
            args = (round_id,)
        query += " ORDER BY rowid"
        return [
            self._ticket(row)
            for row in self.connection.execute(query, args)
        ]

    def settle(self, ticket_id, target, version, fingerprint):
        with self.connection:
            row = self.connection.execute(
                "SELECT * FROM tickets WHERE ticket_id=?", (ticket_id,)
            ).fetchone()
            if row is None:
                raise LedgerError("unknown ticket")
            if row["status"] != "pending":
                raise LedgerError("ticket already settled")
            if row["target"] != str(target):
                raise LedgerError("target scope mismatch")
            if row["config_version"] != int(version):
                raise LedgerError("configuration mismatch")
            if row["fingerprint"] != str(fingerprint):
                raise LedgerError("settlement fingerprint mismatch")
            self.connection.execute(
                "UPDATE tickets SET status='settled' "
                "WHERE ticket_id=? AND status='pending'", (ticket_id,),
            )
            receipt_id = sha256(
                f"{ticket_id}\0{target}".encode("utf-8")
            ).hexdigest()
            self.connection.execute(
                "INSERT INTO receipts VALUES(?,?,?,?,?,?)",
                (receipt_id, ticket_id, row["round_id"], row["target"],
                 row["amount"], row["fingerprint"]),
            )
        return ReceiptRecord(
            receipt_id, ticket_id, row["round_id"], row["target"],
            row["amount"], row["fingerprint"],
        )

    def receipts(self, round_id=None):
        query = "SELECT * FROM receipts"
        args = ()
        if round_id is not None:
            query += " WHERE round_id=?"
            args = (round_id,)
        return [
            ReceiptRecord(row["receipt_id"], row["ticket_id"],
                          row["round_id"], row["target"], row["amount"],
                          row["fingerprint"])
            for row in self.connection.execute(query, args)
        ]

    def save_round_state(self, round_id, policy, action, pending_flights,
                         missing_segments, config_version, fingerprint):
        encoded_pending = json.dumps(
            sorted(pending_flights), separators=(",", ":")
        )
        encoded_missing = json.dumps(
            {flight: sorted(keys) for flight, keys in missing_segments.items()},
            sort_keys=True, separators=(",", ":"),
        )
        with self.connection:
            self.connection.execute(
                "INSERT INTO round_state VALUES(?,?,?,?,?,?,?,"
                "strftime('%Y-%m-%dT%H:%M:%fZ','now')) "
                "ON CONFLICT(round_id) DO UPDATE SET "
                "policy=excluded.policy, action=excluded.action, "
                "pending_flights=excluded.pending_flights, "
                "missing_segments=excluded.missing_segments, "
                "config_version=excluded.config_version, "
                "fingerprint=excluded.fingerprint, updated_at=excluded.updated_at",
                (round_id, str(policy), str(action), encoded_pending,
                 encoded_missing, int(config_version), str(fingerprint)),
            )

    def round_state(self, round_id):
        row = self.connection.execute(
            "SELECT * FROM round_state WHERE round_id=?", (round_id,)
        ).fetchone()
        if row is None:
            return None
        return {
            "round_id": row["round_id"],
            "policy": row["policy"],
            "action": row["action"],
            "pending_flights": json.loads(row["pending_flights"]),
            "missing_segments": json.loads(row["missing_segments"]),
            "config_version": row["config_version"],
            "fingerprint": row["fingerprint"],
            "updated_at": row["updated_at"],
        }

    def covered_flights(self, round_id):
        """Flights already represented by an issued ticket."""
        covered = set()
        for ticket in self.tickets(round_id):
            covered.update(ticket.flights)
        return covered

    @staticmethod
    def _ticket(row):
        return TicketRecord(
            row["ticket_id"], row["round_id"], row["kind"], row["target"],
            tuple(json.loads(row["flights"])), row["amount"],
            row["relation"], row["config_version"], row["fingerprint"],
            row["status"],
        )
