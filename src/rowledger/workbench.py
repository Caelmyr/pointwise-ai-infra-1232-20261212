"""Application service for baggage weight-round settlement."""
from decimal import Decimal

from .billing_ledger import BillingStore, LedgerError
from .claims_gate import claim_ticket
from .round_reconcile import audit, checkpoint
from .segment_intake import SegmentIntake, merge_stored_segments, normalize_segments
from .settlement_batch import plan_settlement
from .weight_accumulator import accumulate_round


POLICIES = ("flight_first", "whole_wait")


class Workbench:
    def __init__(self, path=":memory:"):
        self.store = BillingStore(path)

    def close(self):
        self.store.close()

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()

    def configure(self, round_id, expected_keys, config_version=52,
                  allowance="20", fee_rate="5", policy="whole_wait"):
        if policy not in POLICIES:
            raise ValueError(f"unknown settlement policy {policy!r}")
        return self.store.configure(
            round_id, config_version, allowance, fee_rate,
            expected_keys, policy,
        )

    def ingest(self, rows):
        if not rows:
            return {"stored": 0, "accepted": 0, "duplicates": 0, "isolated": []}
        round_id = rows[0].get("round_id") if isinstance(rows[0], dict) else None
        if not round_id:
            raise ValueError("segments require round_id")
        config = self.store.round_config(round_id)
        intake = normalize_segments(
            rows, round_id=round_id, config_version=config["config_version"]
        )
        merged = merge_stored_segments(
            self.store.segments(round_id), [row.raw for row in intake.segments]
        )
        stored = self.store.put_segments([row.raw for row in merged.segments])
        return {
            "stored": stored,
            "accepted": len(merged.segments),
            "duplicates": intake.duplicates + merged.duplicates,
            "isolated": [row.payload() for row in (*intake.isolated, *merged.isolated)],
        }

    def report(self, round_id):
        config = self.store.round_config(round_id)
        segments = tuple(SegmentView(row) for row in self.store.segments(round_id))
        return accumulate_round(
            round_id, segments, config["expected_keys"],
            config["config_version"], config["allowance"], config["fee_rate"],
        )

    def prepare(self, round_id):
        config = self.store.round_config(round_id)
        policy = config["policy"]
        report = self.report(round_id)
        plan = plan_settlement(report, policy)
        tickets = []
        if policy == "whole_wait":
            ticket = self._prepare_whole(round_id, report, plan)
            if ticket is not None:
                tickets.append(ticket)
            response_ticket = ticket
        else:
            tickets = self._prepare_flights(round_id, report, plan)
            response_ticket = None
        self._persist_state(round_id, policy, report, plan)
        return {
            "report": report.payload(),
            "plan": plan.payload(),
            "ticket": response_ticket,
            "tickets": tickets,
        }

    def _prepare_whole(self, round_id, report, plan):
        if not plan.creates_claim:
            return None
        record = self.store.issue_ticket(
            round_id, plan.kind, "round", plan.scope,
            plan.amount, plan.relation, report.config_version,
            report.fingerprint,
        )
        return record.payload()

    def _prepare_flights(self, round_id, report, plan):
        already_covered = self.store.covered_flights(round_id)
        issued = []
        for claim in plan.claims:
            if claim.flight_id in already_covered:
                # Idempotent re-prepare: never re-pay a settled flight.
                continue
            if self._whole_ticket_exists(round_id):
                raise LedgerError(
                    f"flight {claim.flight_id} already covered by whole ticket"
                )
            record = self.store.issue_ticket(
                round_id, "flight", claim.target, (claim.flight_id,),
                claim.amount, plan.relation, report.config_version,
                claim.fingerprint,
            )
            issued.append(record.payload())
        return issued

    def _whole_ticket_exists(self, round_id):
        return any(
            ticket.kind == "whole" for ticket in self.store.tickets(round_id)
        )

    def _persist_state(self, round_id, policy, report, plan):
        missing = {
            row.flight_id: list(row.missing_keys)
            for row in report.flights if not row.closed
        }
        self.store.save_round_state(
            round_id, policy, plan.action, plan.pending, missing,
            report.config_version, report.fingerprint,
        )

    def state(self, round_id):
        return self.store.round_state(round_id)

    def claim(self, ticket_id, target, version, fingerprint):
        return claim_ticket(self.store, ticket_id, target, version, fingerprint)

    def tickets(self, round_id=None):
        return [row.payload() for row in self.store.tickets(round_id)]

    def audit(self, round_id):
        config = self.store.round_config(round_id)
        report = self.report(round_id)
        plan = plan_settlement(report, config["policy"])
        return audit(self.store, round_id, report, plan).payload()

    def snapshot(self, round_id):
        config = self.store.round_config(round_id)
        report = self.report(round_id)
        plan = plan_settlement(report, config["policy"])
        return checkpoint(self.store, round_id, report, plan, config["policy"])

    def counts(self, round_id):
        return {
            "segments": len(self.store.segments(round_id)),
            "tickets": len(self.store.tickets(round_id)),
            "receipts": len(self.store.receipts(round_id)),
        }


class SegmentView:
    def __init__(self, row):
        self.segment_id = row["segment_id"]
        self.round_id = row["round_id"]
        self.flight_id = row["flight_id"]
        self.weight = Decimal(row["weight"])
        self.revision = int(row["revision"])
        self.config_version = int(row["config_version"])
        self.raw = row
