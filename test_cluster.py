import random
import unittest

from cluster import Cluster, Entry, LIMIT, NAMES, Node


class ElectionTests(unittest.TestCase):
    def test_no_two_votes_per_term(self):
        voter = Node("A")
        first, second = Node("B", term=2), Node("C", term=2)
        self.assertTrue(voter.ballot(first))
        self.assertTrue(voter.ballot(first))
        self.assertFalse(voter.ballot(second))
        second.term += 1
        self.assertTrue(voter.ballot(second))
        self.assertFalse(voter.ballot(first))

    def test_freshness_before_length(self):
        voter = Node("A", term=2, log=[Entry(2)])
        candidate = Node("B", term=3, log=[Entry(1), Entry(1)])
        self.assertFalse(voter.ballot(candidate))
        self.assertEqual(voter.term, 3)

    def test_never_overwrite_committed_entries(self):
        node = Node("A", commit=1, log=[Entry(1)])
        with self.assertRaises(RuntimeError):
            node.accept(Node("B", term=3, log=[Entry(2)]))
        self.assertEqual(node.log, [Entry(1)])


class ConsensusTests(unittest.TestCase):
    def setUp(self):
        self.cluster = Cluster()
        self.a, self.b, self.c = self.cluster.nodes.values()

    def send(self, op, node="A", value="canary", key="release"):
        return self.cluster.command(dict(version=self.cluster.version, op=op,
                                         node=node, value=value, key=key))

    def test_follower_forwards_and_overwrites(self):
        self.assertFalse(self.send("get", "B")["found"])
        self.assertEqual(self.send("put", "C")["index"], 2)
        self.send("put", "B", "green")
        self.assertEqual(self.send("get", "A")["value"], "green")
        for node in self.cluster.nodes.values():
            self.assertEqual(node.commit, 3)
            self.assertEqual(node.values, {"release": "green"})
        self.assertIsNot(self.a.values, self.b.values)
        self.assertIsNot(self.a.log, self.b.log)

    def test_partition_conflict_and_repair(self):
        self.send("put")
        self.send("isolate")
        self.assertEqual(self.send("put", value="old")["status"], 503)
        self.assertEqual(self.a.values["release"], "canary")
        self.assertEqual(len(self.a.log), self.a.commit + 1)
        self.assertNotIn("value", self.send("get"))
        self.assertEqual(self.send("get", "B")["status"], 503)
        self.send("elect")
        self.assertEqual(self.cluster.authority(), self.b)
        self.assertEqual(self.send("get", "C")["value"], "canary")
        self.send("put", "B", "stable")
        self.assertEqual(self.send("get", "A")["status"], 503)
        result = self.send("heal")
        self.assertEqual((result["removed"], result["added"]), (1, 2))
        self.assertFalse(self.a.leader)
        self.assertEqual(self.a.log, self.c.log)
        self.assertEqual(self.send("get")["value"], "stable")

    def test_no_majority_no_commits(self):
        self.send("isolate", "B")
        self.send("isolate", "C")
        self.assertEqual(self.send("elect")["status"], 503)
        self.assertEqual(self.send("put")["status"], 503)
        self.assertEqual(self.send("get")["status"], 503)
        self.assertEqual(self.a.commit, 1)
        self.send("join", "B")
        self.assertEqual(self.a.commit, 2)
        self.assertEqual(self.send("get", "B")["value"], "canary")

    def test_outdated_leader_needs_election(self):
        self.send("isolate", "A")
        self.send("elect")
        self.send("put", "B", "stable")
        self.send("isolate", "B")
        self.send("join", "A")
        self.assertIsNone(self.cluster.authority())
        self.assertEqual(self.send("get")["status"], 503)
        self.send("elect")
        self.assertEqual(self.cluster.authority(), self.c)
        self.assertEqual(self.send("get")["value"], "stable")

    def test_replay_rejected_even_after_reset(self):
        command = dict(version=self.cluster.version, op="put", node="A", key="k", value="v")
        self.cluster.command(command)
        self.assertEqual(self.cluster.command(command)["status"], 409)
        self.assertEqual(self.a.commit, 2)
        self.send("reset")
        self.assertEqual(self.cluster.command(command)["status"], 409)
        self.assertFalse(self.send("get", key="k")["found"])

    def test_reject_invalid_inputs_without_mutation(self):
        before = self.cluster.snapshot()
        for fields in [dict(key=""), dict(key="a b"), dict(value=" "),
                       dict(value="x"*81), dict(value="a\nb"), dict(value=None),
                       dict(node=[]), dict(op="other")]:
            with self.assertRaises(ValueError):
                self.send(**{"op": "put", **fields})
        self.assertEqual(before, self.cluster.snapshot())

    def test_bounded_state(self):
        for _ in range(LIMIT-1):
            self.send("put")
        self.assertEqual(self.send("put")["status"], 507)
        self.assertEqual(self.send("elect")["status"], 507)
        self.assertEqual(len(self.cluster.events), 24)
        self.assertEqual(self.send("get")["value"], "canary")

    def test_prefix_safety_across_fault_sequences(self):
        choices = random.Random(6400)
        committed = []
        for i in range(800):
            action = choices.choice(["isolate", "join", "heal", "elect", "put", "get"])
            result = self.send(action, choices.choice(NAMES), str(i))
            for node in self.cluster.nodes.values():
                prefix = node.log[:node.commit]
                shared = min(len(prefix), len(committed))
                self.assertEqual(prefix[:shared], committed[:shared])
                if len(prefix) > len(committed):
                    committed = list(prefix)
                self.assertEqual(node.values, {e.key: e.value for e in prefix if e.key})
            if action == "get" and result["status"] == 200:
                self.assertEqual(result["value"], next((e.value for e in reversed(committed) if e.key), None))
