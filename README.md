# Quorum

![Quorum interface](docs/desktop.jpg)

Explore a three-replica key-value store under a network partition. The store executes real reads and writes in a single local process. The network is simulated. Three independent in-memory logs and applied maps vanish on restart. Only enter non-sensitive examples. All tabs on this machine share one session.

Read the [plan](PLAN.md) and [architecture](DESIGN.md).

## Run

From this directory with Python 3.11 or later, run `python3 -B -m unittest discover -v` for isolated tests. Run `python3 -B server.py` and open [Quorum](http://127.0.0.1:3043/). Stop with Control-C. No packages, credentials or external services are required.

## Experiment

1. Start in a fresh session with A leading. Submit a write for the suggested key with value `canary`. Read the key. All three logs should agree.
2. Isolate A. Try writing `old` to A. The entry remains uncommitted. A read must fail, even though A still holds its earlier value.
3. Choose **Elect leader**. B and C vote and commit a term barrier. Select B and write `stable`.
4. Choose **Heal all**. The term barrier replaces A's conflicting suffix. Select A and read the key. A forwards the read to B. Check the value, committed index and repair event.
5. Isolate two replicas. Without a majority, an election cannot succeed. Heal the cluster again.

**Reset** discards this shared session after confirmation. Each node holds at most 128 entries including election barriers. The activity list retains 24 observations. If a reply is lost, reload to check the log before retrying. A failed quorum acknowledgement leaves the write outcome uncertain. A later majority may adopt it before a new election.

## Local API

`GET /api/state` returns the current session token, per-node roles, terms, log entries, commit indices, applied values and recent events. This debug view can expose pending entries. Use the read operation for a quorum-confirmed answer.

Send `POST /api/command` as JSON with `version` copied from the last response and `op` set to one of these values.

| Operation | Additional fields | Behavior |
| --- | --- | --- |
| put | node, key, value | Forward to the reachable leader or stage on an isolated former leader |
| get | node, key | Confirm leader authority with a majority before returning an applied value |
| isolate | node | Disconnect the node in both directions |
| join | node | Reconnect one node |
| heal | None | Restore all links |
| elect | None | Run an election in the connected majority |
| reset | None | Discard all entries and initialize a new term |

Node names are A, B and C. Keys are 1 to 32 ASCII letters, digits, underscores, dots or hyphens. Values contain 1 to 80 printable characters with at least one non-space. Responses include the updated snapshot and result. A missing key is a successful read with `found` false. A stale session returns 409 and the current snapshot. Invalid requests return 400, foreign origins 403, exhausted log capacity 507 and missing authority 503. No request is automatically retried.

The design follows the log matching, majority and election rules from [Raft](https://raft.github.io/raft.pdf). This teaching implementation omits stable storage, physical failover, variable message delays, background timers, membership changes, compaction and multi-client deduplication. [Geist font license](web/geist.LICENSE.txt).

## Browser verification

[Desktop capture](docs/desktop.jpg) · [390-pixel layout](docs/phone.jpg)
