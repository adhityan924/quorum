# Quorum implementation plan

Can a client safely read a value from a node that still believes it leads after losing its links?

1. Build three replicas with individual votes, terms, logs and applied maps. Model isolation explicitly. Run deterministic elections on demand and commit a barrier before serving reads.
2. Add a serialized loopback command interface. Reject stale actions, malformed data and foreign origins. Never operate on an external database.
3. Link the topology, request inspector, log matrix and event history to one snapshot. Show a pending entry separately from an applied value.
4. Test ordinary reads, writes and replacement, stale actions, minority reads, competing suffixes, two failures, rejoining and bounds. Check desktop, mobile and keyboard behavior in the browser separately.

Out of scope are multi-machine deployment, production durability, real network partitions and wall-clock performance claims.

## Verification record

The local suite passed 14 tests. A seeded sequence of 800 operations compared committed prefixes, applied values and successful reads during network changes. Separate HTTP handler tests exercised polling, stale requests, input validation, host checks and asset availability through memory streams. These tests establish no browser or network timing results. The manual experiment in README.md covers the browser path.

## Studio pass

Draw three radial memory registers on a pale drafting surface. Animate the commit marks on the corresponding nodes, holding the target labels and log steady. Verify an action, compact layout and original offline checks.
