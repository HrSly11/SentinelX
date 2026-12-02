"""Pure (database-free) correlation logic: grouping, rule evaluation, scoring and de-overlapping.

Keeping this module free of I/O makes the detection logic fully unit-testable.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Any

from app.core.enums import SEVERITY_WEIGHTS, max_severity

SOURCE_LABELS = {"vpn": "VPN", "edr": "EDR", "firewall": "Firewall", "active_directory": "Active Directory",
                 "other": "Otra"}
KEY_LABELS = {"src_ip": "la IP", "username": "el usuario", "hostname": "el equipo"}


@dataclass(frozen=True)
class EventView:
    """Minimal event projection used by the evaluator."""

    id: int
    source_type: str
    event_type: str
    severity: str
    occurred_at: datetime
    src_ip: str | None = None
    username: str | None = None
    hostname: str | None = None
    ioc_match: bool = False

    def key(self, group_by: str) -> str | None:
        return {"src_ip": self.src_ip, "username": self.username, "hostname": self.hostname}.get(group_by)


@dataclass(frozen=True)
class RuleView:
    """Minimal rule projection used by the evaluator."""

    id: int
    name: str
    group_by: str
    window_minutes: int
    min_source_types: int
    required_source_types: tuple[str, ...]
    conditions: tuple[dict[str, Any], ...]
    min_events: int
    base_severity: str
    base_score: int
    suppression_minutes: int


@dataclass
class Match:
    """A rule satisfied by a cluster of events of one group."""

    rule: RuleView
    group_key_type: str
    group_key_value: str
    events: list[EventView]
    risk_score: int
    severity: str
    also_matched: list[str] = field(default_factory=list)

    @property
    def event_ids(self) -> set[int]:
        return {e.id for e in self.events}

    @property
    def source_types(self) -> list[str]:
        return sorted({e.source_type for e in self.events})

    @property
    def window_start(self) -> datetime:
        return min(e.occurred_at for e in self.events)

    @property
    def window_end(self) -> datetime:
        return max(e.occurred_at for e in self.events)

    def summary(self) -> str:
        sources = ", ".join(SOURCE_LABELS.get(s, s) for s in self.source_types)
        text = (f"{self.rule.name}: {len(self.events)} eventos de {len(self.source_types)} fuentes ({sources}) "
                f"asociados a {KEY_LABELS.get(self.group_key_type, 'la entidad')} {self.group_key_value} entre "
                f"{self.window_start:%Y-%m-%d %H:%M} y {self.window_end:%H:%M} UTC.")
        if self.also_matched:
            text += " También coincide con: " + "; ".join(sorted(set(self.also_matched))) + "."
        return text


def severity_band(score: int) -> str:
    """Map a 0-100 risk score to a severity band."""
    if score >= 85:
        return "critical"
    if score >= 65:
        return "high"
    if score >= 40:
        return "medium"
    return "low"


def compute_risk(rule: RuleView, events: list[EventView]) -> tuple[int, str]:
    """Risk score and final severity.

    ``score = base + Σ(weight of the highest severity per source type) + 5·(source types − 2) + 15·IoC``.
    Using the per-source maximum (instead of every event) prevents high-volume noise from inflating risk.
    """
    per_source: dict[str, int] = defaultdict(int)
    for e in events:
        per_source[e.source_type] = max(per_source[e.source_type], SEVERITY_WEIGHTS.get(e.severity, 0))
    diversity = 5 * max(len(per_source) - 2, 0)
    ioc_bonus = 15 if any(e.ioc_match for e in events) else 0
    score = min(100, rule.base_score + sum(per_source.values()) + diversity + ioc_bonus)
    return score, max_severity(rule.base_severity, severity_band(score))


def group_events(events: list[EventView], group_by: str, allow_ips: set[str],
                 allow_users: set[str]) -> dict[str, list[EventView]]:
    """Group events by entity value, excluding allow-listed entities."""
    groups: dict[str, list[EventView]] = defaultdict(list)
    for e in events:
        value = e.key(group_by)
        if not value:
            continue
        if group_by == "src_ip" and value in allow_ips:
            continue
        if group_by == "username" and value.lower() in allow_users:
            continue
        groups[value].append(e)
    for items in groups.values():
        items.sort(key=lambda ev: (ev.occurred_at, ev.id))
    return dict(groups)


def _satisfies(rule: RuleView, cluster: list[EventView]) -> bool:
    if len(cluster) < rule.min_events:
        return False
    types = {e.source_type for e in cluster}
    if len(types) < rule.min_source_types:
        return False
    if any(rt not in types for rt in rule.required_source_types):
        return False
    for cond in rule.conditions:
        wanted = set(cond.get("event_types") or [])
        count = sum(1 for e in cluster if e.source_type == cond.get("source_type") and e.event_type in wanted)
        if count < int(cond.get("min_count", 1)):
            return False
    return True


def _relevant(rule: RuleView, cluster: list[EventView]) -> list[EventView]:
    """Events that explain the match: condition events when conditions exist, otherwise the whole cluster."""
    if not rule.conditions:
        return cluster
    picked = [e for e in cluster if any(e.source_type == c.get("source_type")
                                        and e.event_type in set(c.get("event_types") or []) for c in rule.conditions)]
    return picked or cluster


def evaluate_group(rule: RuleView, value: str, events: list[EventView]) -> list[Match]:
    """Find non-overlapping time clusters (width ``rule.window_minutes``) that satisfy ``rule``."""
    width = timedelta(minutes=rule.window_minutes)
    matches: list[Match] = []
    i = 0
    n = len(events)
    while i < n:
        start = events[i].occurred_at
        cluster = [e for e in events[i:] if e.occurred_at - start <= width]
        if _satisfies(rule, cluster):
            relevant = _relevant(rule, cluster)
            score, severity = compute_risk(rule, relevant)
            matches.append(Match(rule=rule, group_key_type=rule.group_by, group_key_value=value, events=relevant,
                                 risk_score=score, severity=severity))
            last = cluster[-1]
            i = next((k for k in range(i, n) if events[k].occurred_at > last.occurred_at), n)
        else:
            i += 1
    return matches


def evaluate(rules: list[RuleView], events: list[EventView], allow_ips: set[str] | None = None,
             allow_users: set[str] | None = None,
             groups_override: dict[tuple[str, str], list[EventView]] | None = None) -> list[Match]:
    """Evaluate all rules and return de-overlapped matches ordered by risk.

    A match whose events overlap 50% or more with a higher-risk match is folded into it
    (recorded in ``also_matched``) to avoid duplicate alerts for the same campaign.
    """
    allow_ips = allow_ips or set()
    allow_users = {u.lower() for u in (allow_users or set())}
    raw: list[Match] = []
    cache: dict[str, dict[str, list[EventView]]] = {}
    for rule in rules:
        if groups_override is not None:
            groups = {v: evs for (k, v), evs in groups_override.items() if k == rule.group_by}
        else:
            if rule.group_by not in cache:
                cache[rule.group_by] = group_events(events, rule.group_by, allow_ips, allow_users)
            groups = cache[rule.group_by]
        for value, items in groups.items():
            raw.extend(evaluate_group(rule, value, items))
    return deoverlap(raw)


def deoverlap(matches: list[Match]) -> list[Match]:
    """Keep the strongest match per overlapping event set."""
    accepted: list[Match] = []
    for m in sorted(matches, key=lambda x: (-x.risk_score, -len(x.events), x.rule.id)):
        ids = m.event_ids
        host = next((a for a in accepted if len(ids & a.event_ids) >= 0.5 * len(ids)), None)
        if host is None:
            accepted.append(m)
        else:
            host.also_matched.append(m.rule.name)
    return accepted
