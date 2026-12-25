import re
from dataclasses import asdict, dataclass, field
from uuid import uuid4


LIMIT = 128
MAJORITY = 2
NAMES = "ABC"


@dataclass(frozen=True)
class Entry:
    term: int
    key: str | None = None
    value: str | None = None


@dataclass
class Node:
    name: str
    term: int = 0
    vote: str | None = None
    leader: bool = False
    isolated: bool = False
    log: list[Entry] = field(default_factory=list)
    commit: int = 0
    values: dict[str, str] = field(default_factory=dict)

    def freshness(self):
        return (self.log[-1].term if self.log else 0, len(self.log))

    def observe(self, term):
        if term > self.term:
            self.term = term
            self.vote = None
            self.leader = False

    def ballot(self, candidate):
        self.observe(candidate.term)
        if (candidate.term != self.term or self.vote not in (None, candidate.name)
                or candidate.freshness() < self.freshness()):
            return False
        self.vote = candidate.name
        return True

    def accept(self, leader):
        self.observe(leader.term)
        if self.term != leader.term:
            return None
        match = 0
        for left, right in zip(self.log, leader.log):
            if left != right:
                break
            match += 1
        if match < self.commit:
            raise RuntimeError("Committed prefix mismatch")
        removed = len(self.log) - match
        added = len(leader.log) - match
        self.log[match:] = leader.log[match:]
        return removed, added

    def apply(self, index):
        for entry in self.log[self.commit:index]:
            if entry.key is not None:
                self.values[entry.key] = entry.value
        self.commit = index


class Cluster:
    def __init__(self):
        self.nodes = {name: Node(name) for name in NAMES}
        self.events = []
        self.sequence = 0
        self.elect()

    def record(self, op, detail, status=200, **fields):
        self.version = uuid4().hex
        self.sequence += 1
        event = dict(step=self.sequence, op=op, detail=detail, status=status, **fields)
        self.events = [event, *self.events[:23]]
        return event

    def group(self):
        return [n for n in self.nodes.values() if not n.isolated]

    def authority(self):
        group = self.group()
        if len(group) < MAJORITY:
            return None
        term = max(n.term for n in group)
        return next((n for n in group if n.leader and n.term == term), None)

    def sync(self, leader):
        copies = [leader]
        removed = added = 0
        for follower in self.group():
            if follower is leader:
                continue
            diff = follower.accept(leader)
            if diff is not None:
                removed += diff[0]
                added += diff[1]
                copies.append(follower)
        if len(copies) >= MAJORITY and leader.log[-1].term == leader.term:
            for node in copies:
                node.apply(len(leader.log))
        return removed, added

    def elect(self):
        group = self.group()
        if len(group) < MAJORITY:
            return self.record("Election", "No majority. Reconnect at least two nodes.", 503)
        candidate = max(group, key=Node.freshness)
        if len(candidate.log) >= LIMIT:
            return self.full()
        candidate.observe(max(n.term for n in group) + 1)
        votes = sum(n.ballot(candidate) for n in group)
        if votes < MAJORITY:
            return self.record("Election", "No candidate secured a majority.", 503)
        candidate.leader = True
        candidate.log.append(Entry(candidate.term))
        removed, _ = self.sync(candidate)
        return self.record("Election", f"{candidate.name} won {votes} votes in term {candidate.term}. "
                           f"Barrier committed at index {candidate.commit}.", removed=removed)

    def network(self, op, target):
        for node in self.nodes.values():
            if op == "heal" or node is target:
                node.isolated = op == "isolate"
        group = self.group()
        if group:
            term = max(n.term for n in group)
            for node in group:
                node.observe(term)
        action = "All links restored" if op == "heal" else f"{target.name} " + ("isolated" if target.isolated else "reconnected")
        leader = self.authority()
        if not leader:
            hint = "Elect a new leader." if len(group) >= MAJORITY else "No majority. Heal a link."
            return self.record("Network", f"{action}. {hint}")
        removed, added = self.sync(leader)
        detail = f"{action}. {leader.name} leads {len(group)} nodes."
        if removed or added:
            detail += f" Log repair copied {added} and discarded {removed} uncommitted."
        return self.record("Network", detail, removed=removed, added=added)

    def full(self):
        return self.record("Capacity", f"The log reached {LIMIT} entries. Reset to begin again.", 507)

    def client(self, op, target, key, value):
        leader = self.authority()
        if not leader or target.isolated:
            if op == "put" and target.leader:
                if len(target.log) >= LIMIT:
                    return self.full()
                target.log.append(Entry(target.term, key, value))
                return self.record("Pending", f"{target.name} staged {key} at index {len(target.log)}. "
                                   "No majority acknowledged it. Outcome uncertain.", 503)
            return self.record("Blocked", f"{target.name} cannot confirm a leader with two votes. "
                               "No read or write was served.", 503)
        route = leader.name if target is leader else f"{target.name} forwarded to {leader.name}"
        if op == "put":
            if len(leader.log) >= LIMIT:
                return self.full()
            leader.log.append(Entry(leader.term, key, value))
            self.sync(leader)
            return self.record("Write", f"{route}. Committed {key} at index {leader.commit} "
                               f"on {len(self.group())} replicas.", index=leader.commit)
        self.sync(leader)
        found = key in leader.values
        detail = f"{route}. " + (f"Read {key} at index {leader.commit}." if found else f"Key {key} does not exist.")
        return self.record("Read", detail, found=found, value=leader.values.get(key), index=leader.commit)

    def command(self, payload):
        if not isinstance(payload, dict) or not isinstance(payload.get("version"), str):
            raise ValueError("Expected a versioned JSON object.")
        if payload["version"] != self.version:
            return dict(status=409, op="Conflict", detail="The session changed. Review the updated state and try again.")
        op = payload.get("op")
        if op == "reset":
            self.__init__()
            return self.events[0]
        if op == "elect":
            return self.elect()
        if op == "heal":
            return self.network(op, None)
        name = payload.get("node")
        if not isinstance(name, str) or name not in self.nodes:
            raise ValueError("Choose A, B or C.")
        target = self.nodes[name]
        if op in ("join", "isolate"):
            return self.network(op, target)
        if op not in ("get", "put"):
            raise ValueError("Unknown command.")
        key, value = payload.get("key"), payload.get("value")
        if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{1,32}", key):
            raise ValueError("Use 1 to 32 letters, numbers, dots, hyphens or underscores for the key.")
        if op == "put" and (not isinstance(value, str) or not 1 <= len(value) <= 80
                            or not value.strip() or not value.isprintable()):
            raise ValueError("Use 1 to 80 printable characters for the value.")
        return self.client(op, target, key, value)

    def snapshot(self):
        leader = self.authority()
        return dict(version=self.version, nodes=[asdict(n) for n in self.nodes.values()],
                    events=list(self.events), leader=leader.name if leader else None)
