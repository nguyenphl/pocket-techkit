import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.dont_write_bytecode = True
import tech_chaos as ch  # noqa: E402

DEBIT = {
	"entry": "handle", "db": {"balance": 100},
	"messages": [{"id": "m1", "amount": 30}, {"id": "m2", "amount": 20}],
	"expect": {"balance": 50},
}
NAIVE_DEBIT = "def handle(msg, db):\n    db.add('balance', -msg['amount'])\n"
# dedupe + hiệu ứng trong cùng 1 transaction -> chịu trùng và crash
GOOD_DEBIT = """def handle(msg, db):
    with db.tx():
        if db.put_if_absent('done:' + msg['id'], True):
            db.add('balance', -msg['amount'])
"""
# bước dedupe và bước hiệu ứng tách rời -> crash giữa 2 bước làm MẤT hiệu ứng
SPLIT_DEBIT = """def handle(msg, db):
    if db.put_if_absent('done:' + msg['id'], True):
        db.add('balance', -msg['amount'])
"""

ORDER = {
	"entry": "place", "relay": "relay", "bus": True, "db": {}, "redeliver": False,
	"messages": [{"id": "o1"}, {"id": "o2"}],
	"events_for": {"prefix": "order:"}, "no_orphans": {"prefix": "order:"},
}
DUAL_WRITE = "def place(msg, db, bus):\n    db.put('order:' + msg['id'], {'s': 'NEW'})\n    bus.publish('order.created', {'order_id': msg['id']})\n"
PUBLISH_FIRST = "def place(msg, db, bus):\n    bus.publish('order.created', {'order_id': msg['id']})\n    db.put('order:' + msg['id'], {'s': 'NEW'})\n"
OUTBOX = """def place(msg, db, bus):
    with db.tx():
        db.put('order:' + msg['id'], {'s': 'NEW'})
        db.put('outbox:' + msg['id'], {'order_id': msg['id'], 'sent': False})

def relay(db, bus):
    for k in db.keys('outbox:'):
        row = db.get(k)
        if not row['sent']:
            bus.publish('order.created', {'order_id': row['order_id']})
            row['sent'] = True
            db.put(k, row)
"""
OUTBOX_MARK_FIRST = OUTBOX.replace("            bus.publish('order.created', {'order_id': row['order_id']})\n            row['sent'] = True\n            db.put(k, row)\n",
	"            row['sent'] = True\n            db.put(k, row)\n            bus.publish('order.created', {'order_id': row['order_id']})\n")


class Chaos(unittest.TestCase):
	def test_naive_consumer_fails_on_duplicate(self):
		ok, msgs = ch.run_chaos(DEBIT, NAIVE_DEBIT)
		self.assertFalse(ok)
		self.assertIn("TRÙNG", "\n".join(msgs))

	def test_good_consumer_passes_everything(self):
		ok, msgs = ch.run_chaos(DEBIT, GOOD_DEBIT)
		self.assertTrue(ok, msgs)
		self.assertIn("kịch bản đạt", msgs[0])

	def test_split_dedupe_loses_effect_on_crash(self):
		ok, msgs = ch.run_chaos(DEBIT, SPLIT_DEBIT)
		self.assertFalse(ok)
		self.assertIn("CRASH", "\n".join(msgs))  # lỗi kinh điển: dedupe ghi rồi mới crash -> mất hiệu ứng

	def test_dual_write_loses_event_and_publish_first_orphans(self):
		ok, msgs = ch.run_chaos(ORDER, DUAL_WRITE)
		self.assertFalse(ok)
		self.assertIn("MẤT", "\n".join(msgs))
		ok, msgs = ch.run_chaos(ORDER, PUBLISH_FIRST)
		self.assertFalse(ok)
		self.assertIn("MỒ CÔI", "\n".join(msgs))

	def test_outbox_relay_passes_and_mark_first_loses_event(self):
		ok, msgs = ch.run_chaos(ORDER, OUTBOX)
		self.assertTrue(ok, msgs)
		ok, msgs = ch.run_chaos(ORDER, OUTBOX_MARK_FIRST)
		self.assertFalse(ok)
		self.assertIn("relay CRASH", "\n".join(msgs))

	def test_version_guard_for_reorder(self):
		spec = {"entry": "handle", "db": {}, "reorder": True,
			"messages": [{"id": "e1", "v": 1, "s": "NEW"}, {"id": "e2", "v": 2, "s": "PAID"}], "expect": {"state": "PAID", "ver": 2}}
		naive = "def handle(msg, db):\n    db.put('state', msg['s'])\n    db.put('ver', msg['v'])\n"
		good = "def handle(msg, db):\n    with db.tx():\n        if msg['v'] > db.get('ver', 0):\n            db.put('state', msg['s'])\n            db.put('ver', msg['v'])\n"
		self.assertFalse(ch.run_chaos(spec, naive)[0])
		self.assertTrue(ch.run_chaos(spec, good)[0])

	def test_faults_filter_limits_injected_failures(self):
		spec = dict(DEBIT, faults=["duplicate"])
		self.assertTrue(ch.run_chaos(spec, SPLIT_DEBIT)[0])  # chỉ bơm giao trùng: bản tách rời vẫn qua
		self.assertFalse(ch.run_chaos(dict(DEBIT, faults=["duplicate"]), NAIVE_DEBIT)[0])
		self.assertFalse(ch.run_chaos(DEBIT, SPLIT_DEBIT)[0])  # đủ họ lỗi: trượt

	def test_allow_errors_lets_poison_message_be_rejected(self):
		spec = {"entry": "handle", "allow_errors": True, "db": {"balance": 100},
			"messages": [{"id": "m1", "amount": 30}, {"id": "m2", "amount": -5}],
			"expect": {"balance": 70, "done:m2": None}}
		naive = "def handle(msg, db):\n    if not db.put_if_absent('done:' + msg['id'], True):\n        return\n    if msg['amount'] <= 0:\n        raise ValueError('bad')\n    db.add('balance', -msg['amount'])\n"
		good = "def handle(msg, db):\n    with db.tx():\n        if msg['amount'] <= 0:\n            raise ValueError('bad')\n        if db.put_if_absent('done:' + msg['id'], True):\n            db.add('balance', -msg['amount'])\n"
		self.assertFalse(ch.run_chaos(spec, naive)[0])
		self.assertTrue(ch.run_chaos(spec, good)[0])
		self.assertFalse(ch.run_chaos(dict(spec, allow_errors=False), good)[0])  # không cho phép lỗi thì ném lỗi = trượt

	def test_user_errors_are_reported_not_raised(self):
		self.assertIn("cú pháp", ch.run_chaos(DEBIT, "def handle(msg db):\n  pass")[1][0])
		self.assertIn("Chưa định nghĩa hàm handle", ch.run_chaos(DEBIT, "x = 1")[1][0])
		self.assertIn("import", ch.run_chaos(DEBIT, "import os\ndef handle(m, d): pass")[1][0])
		ok, msgs = ch.run_chaos(DEBIT, "def handle(msg, db):\n    raise ValueError('boom')\n")
		self.assertFalse(ok)
		self.assertIn("boom", "\n".join(msgs))

	def test_infinite_loop_is_stopped(self):
		ok, msgs = ch.run_chaos(DEBIT, "def handle(msg, db):\n    while True:\n        pass\n")
		self.assertFalse(ok)
		self.assertIn("vòng lặp", "\n".join(msgs))

	def test_bare_except_cannot_swallow_crash(self):
		code = "def handle(msg, db):\n    try:\n        with db.tx():\n            if db.put_if_absent('done:' + msg['id'], True):\n                db.add('balance', -msg['amount'])\n    except Exception:\n        pass\n"
		self.assertTrue(ch.run_chaos(DEBIT, code)[0])  # crash là BaseException, không bị nuốt; giao lại nên đúng

	def test_sandbox_blocks_open_and_leaves_trace_clean(self):
		before = sys.gettrace()
		ok, msgs = ch.run_chaos(DEBIT, "def handle(msg, db):\n    open('/etc/passwd')\n")
		self.assertFalse(ok)
		self.assertEqual(sys.gettrace(), before)

	def test_tx_rollback_on_crash(self):
		sim = ch._Sim({"a": 1})
		db = ch.Db(sim)
		sim.crash_at = 3  # get(1) put(2) commit(3)
		with self.assertRaises(ch.SimCrash):
			with db.tx():
				db.get("a")
				db.put("a", 2)
		self.assertEqual(sim.data["a"], 1)


if __name__ == "__main__":
	unittest.main()
