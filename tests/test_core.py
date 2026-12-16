import json
import unittest
from unittest.mock import MagicMock, patch
from auth import Accounts, hash_password
from chat_service import ChatService
from memory import MongoMemoryStore, select_context, MAX_FACTS


class FakeMemory:
    def __init__(self):
        self.values = {"alice": ["I study Python.", "I like green tea."], "bob": ["I study Java."]}

    def list(self, username):
        return self.values.get(username, []).copy()

    def add(self, username, fact):
        self.values.setdefault(username, []).append(fact)

    def clear(self, username):
        self.values.pop(username, None)


class TestSecurityAndMemory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.accounts = Accounts(json.dumps({"alice": hash_password("alice-new-demo-password"), "bob": hash_password("bob-new-demo-password")}))

    def setUp(self):
        self.store = FakeMemory()
        self.generator = MagicMock()
        self.generator.generate.return_value = "Answer"
        self.service = ChatService(self.accounts, self.store, self.generator)

    def test_login(self):
        self.assertTrue(self.accounts.authenticate("alice", "alice-new-demo-password"))
        self.assertFalse(self.accounts.authenticate("alice", "wrong"))
        self.assertFalse(self.accounts.authenticate("bob", "alice-new-demo-password"))
        self.assertFalse(self.accounts.authenticate("Alice", "alice-new-demo-password"))
        self.assertFalse(self.accounts.authenticate("missing", "anything"))

    def test_malformed_credentials_rejected(self):
        for value in ["{}", '{"alice":"plaintext"}', '{"Alice":"plaintext"}', "[]"]:
            with self.assertRaises(ValueError):
                Accounts(value)

    def test_no_unauthenticated_access(self):
        for username in [None, "", "unknown", {"$ne": ""}]:
            with self.assertRaises(PermissionError):
                self.service.send(username, "hello", [])
        self.generator.generate.assert_not_called()

    def test_context_isolated_by_identity(self):
        result = self.service.send("alice", "Help me with Python", [])
        self.assertEqual(result.memory_count, 1)
        self.generator.generate.assert_called_once_with("Help me with Python", ["I study Python."], [])
        self.service.send("bob", "Help me with Python", [])
        self.generator.generate.assert_called_with("Help me with Python", [], [])

    def test_opt_in_and_delete(self):
        self.service.send("alice", "I like chess.", [], remember=False)
        self.assertNotIn("I like chess.", self.store.values["alice"])
        self.assertTrue(self.service.send("alice", "I like chess.", [], remember=True).saved)
        self.assertIn("I like chess.", self.service.list_memory("alice"))
        self.service.clear_memory("bob")
        self.assertEqual(self.service.list_memory("bob"), [])
        self.assertIn("I like chess.", self.service.list_memory("alice"))

    def test_bounds(self):
        for text in ["", " " * 10, "x" * 4001]:
            with self.assertRaises(ValueError):
                self.service.send("alice", text, [])
        with self.assertRaises(ValueError):
            self.service.send("alice", "x" * 501, [], remember=True)
        hist = [{"role":"user","content": "a"*4000} for _ in range(20)]
        hist += [{"role": "system", "content": "untrusted system"}]
        bounded = self.service.bounded_history(hist)
        self.assertLessEqual(len(bounded), 12)
        self.assertTrue(all(len(x["content"]) <= 2000 and x["role"] == "user" for x in bounded))

    def test_no_save_on_model_failure(self):
        self.generator.generate.side_effect = RuntimeError("AI unavailable")
        with self.assertRaises(RuntimeError):
            self.service.send("alice", "Remember this", [], remember=True)
        self.assertNotIn("Remember this", self.store.values["alice"])

    def test_memory_read_failure_is_generic(self):
        self.store.list = MagicMock(side_effect=Exception("internal credential"))
        with self.assertRaisesRegex(RuntimeError, "^Memory service is unavailable"):
            self.service.send("alice", "Python", [])
        self.generator.generate.assert_not_called()

    def test_context_rank_and_limit(self):
        data = ["Python", "Python and SQL", "SQL", "Python and SQL", "unrelated"]
        self.assertEqual(select_context("python sql", data, 2), ["Python and SQL", "Python and SQL"])
        self.assertEqual(select_context("unknown", data), [])
        self.assertEqual(len(select_context("python", ["Python"] * 50, 50)), 5)

    def test_mongo_queries_scoped_and_bounded(self):
        col = MagicMock()
        col.find_one.return_value = {"facts": ["only alice"]}
        db = MongoMemoryStore(col)
        self.assertEqual(db.list("alice"), ["only alice"])
        col.find_one.assert_called_once_with({"_id":"alice"}, {"facts":1})
        db.add("bob", "fact")
        col.update_one.assert_called_once_with({"_id":"bob"}, {"$push":{"facts":{"$each":["fact"],"$slice":-MAX_FACTS}}}, upsert=True)
        db.clear("bob")
        col.delete_one.assert_called_once_with({"_id":"bob"})
        with self.assertRaises(ValueError):
            db.clear({"$ne":""})


if __name__ == "__main__":
    unittest.main()
