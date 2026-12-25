# Quorum design

An engineer needs to see who can acknowledge a write and why a leader might fail to serve a read.

```mermaid
flowchart LR
  UI[Browser] -->|versioned command| HTTP[server.py]
  HTTP -->|one command at a time| C[cluster.py]
  C -->|votes and append| A[Replica A]
  C -->|votes and append| B[Replica B]
  C -->|votes and append| D[Replica C]
  A --> R[Snapshot and result]
  B --> R
  D --> R
  R --> UI
```

The transport exposes one connected group and zero or more isolated nodes. A replica stores its own term, vote, local leader flag, immutable entries, commit index and applied map. Explicit elections replace random timeouts. The most up-to-date reachable log wins ties in node order. A candidate starts a new reachable term. Each recipient checks term, vote and log freshness. Two votes win. A new leader replicates a current-term barrier and advances its commit index only after two copies agree. Each replica applies its own committed prefix in order. On a join, a higher term displaces a former leader. The authoritative log replaces only a conflicting uncommitted suffix.

Reads require a connected majority in the leader's current term and a committed entry from that term. A follower forwards the read. An isolated replica never serves its cached value through the read API. Each command runs under one process lock. A version token protects against stale tabs and simultaneous actions. The browser updates immediately from the command response, then checks for changes from other tabs.

## Interaction

Harbor's rack selection and Relay's aligned time cursor inform a network of three custom isometric server stacks with matching log rows. At 1440 pixels the topology is on the left, the client is on the right and the log spans the width below. At 390 pixels the client follows the network and the log shows five columns per page. Layered SVG paths show direction. Labels, cut links and the log remain readable without animation. Selection changes the target, and a column click opens the exact entry for each node. The matrix uses absolute indices. Conflicting terms occupy the same column.

Local Geist is used for controls and headings with tabular numbers. A system monospace marks terms and keys. Porcelain #f3f5f7, ink #112131, navy #07131f, ice #87d7ff, mint #85f0c1 and amber #ffb664 distinguish the page, text, scene, follower, leader and isolated state. Color accompanies text. Press feedback uses a short transform. A new selection changes outline and brightness. Pulses illustrate the direction of available replication links. They encode neither traffic nor latency. Reduced motion removes the travel and movement. No third-party scripts or icons.

## Studio pass

Draw three radial memory registers on a pale drafting surface. Animate the commit marks on the corresponding nodes, holding the target labels and log steady. Use local assets and native browser motion. Keep the same action on compact screens and use the final frame for reduced motion.
