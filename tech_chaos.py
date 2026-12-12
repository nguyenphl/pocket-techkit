#!/usr/bin/python3
"""Chaos judge: chạy hàm của người học dưới lỗi phân tán mô phỏng rồi kiểm trạng thái cuối.

Người học viết Python tối giản (ý tưởng y hệt C#). Bộ mô phỏng giao message theo kiểu at-least-once và cố tình:
  - giao TRÙNG 1 message (ack bị mất),
  - CRASH ngay trước thao tác thứ k (DB/bus) rồi giao lại,
  - giao ĐẢO THỨ TỰ / giao TRỄ (nếu lab cho phép),
  - (mode pipeline) crash giữa "ghi DB" và "publish", relay chạy lại nhiều lần.
Không phụ thuộc GTK. Mã người học chạy với builtins bị hạn chế + giới hạn số dòng thực thi.

Spec `chaos` của lab:
  entry:     tên hàm cần định nghĩa. handle(msg, db)  hoặc, nếu "bus": True, handle(msg, db, bus)
  relay:     (tuỳ chọn) tên hàm relay(db, bus) chạy sau khi xử lý hết message (Outbox relay)
  db:        trạng thái DB ban đầu {key: value}
  messages:  [dict, ...] (mỗi dict nên có "id")
  redeliver: mặc định True (broker giao lại khi lỗi/crash). Đặt False cho luồng request/HTTP: crash thì KHÔNG ai thử lại
  allow_errors: True nếu việc handler ném lỗi (vd message độc bị từ chối) là hợp lệ và không tính là trượt
  faults:    (tuỳ chọn) họ lỗi được bơm: "duplicate", "crash", "relay_crash", "reorder". Mặc định: tất cả
  reorder:   True nếu thứ tự giao không được đảm bảo (cần thêm "reorder" trong faults nếu faults được liệt kê)
  expect:    {key: value} trạng thái DB cuối cùng bắt buộc
  expect_published: [giá_trị...] mỗi giá trị phải xuất hiện >=1 lần ở payload[published_key]
  published_key:    mặc định "order_id"
  no_orphans: {"prefix": "order:"}  mọi sự kiện đã publish phải có dữ liệu DB tương ứng prefix+id
  events_for: {"prefix": "order:"}  mọi bản ghi DB đã commit (key bắt đầu bằng prefix) phải có >=1 sự kiện publish
"""

import builtins
import copy
import sys
import time

API_HELP = (
	"Môi trường mô phỏng (Python tối giản, ý tưởng y hệt C#). Hàm của bạn sẽ bị chạy nhiều lần dưới lỗi: giao trùng, "
	"crash giữa chừng rồi giao lại, đảo thứ tự.\n"
	"db.get(k, mặc_định) · db.put(k, v) · db.add(k, delta) → giá trị mới · db.put_if_absent(k, v) → True/False · "
	"db.delete(k) · db.keys(tiền_tố)\n"
	"with db.tx(): … nguyên tử (crash giữa chừng thì huỷ cả khối) · bus.publish(topic, dict) KHÔNG nằm trong transaction DB."
)

STEP_LIMIT = 100000
TIME_LIMIT = 2.0
MAX_ATTEMPTS = 3
MAX_SCENARIOS = 60
_DEL = object()

_SAFE_NAMES = (
	"abs all any bool dict enumerate filter float int isinstance len list map max min range reversed round set sorted str sum tuple zip "
	"Exception ValueError KeyError RuntimeError TypeError True False None"
).split()


class SimCrash(BaseException):
	"""Tiến trình chết đột ngột (BaseException để `except Exception` của người học không nuốt được)."""


class StepLimit(BaseException):
	pass


class _Sim:
	def __init__(self, init):
		self.data = copy.deepcopy(init or {})
		self.published = []
		self.ops = 0
		self.crash_at = None
		self.tx = None

	def tick(self):
		self.ops += 1
		if self.crash_at is not None and self.ops == self.crash_at:
			raise SimCrash()


class _TxCtx:
	def __init__(self, sim):
		self.s = sim

	def __enter__(self):
		if self.s.tx is not None:
			raise RuntimeError("không hỗ trợ transaction lồng nhau")
		self.s.tx = {}
		return self

	def __exit__(self, et, ev, tb):
		ov, self.s.tx = self.s.tx, None
		if et is None:
			self.s.tick()  # crash ngay trước commit -> ov bị bỏ -> rollback
			for k, v in ov.items():
				if v is _DEL:
					self.s.data.pop(k, None)
				else:
					self.s.data[k] = v
		return False


class Db:
	def __init__(self, sim):
		self._s = sim

	def _read(self, k, default):
		s = self._s
		if s.tx is not None and k in s.tx:
			v = s.tx[k]
			return default if v is _DEL else copy.deepcopy(v)
		return copy.deepcopy(s.data[k]) if k in s.data else default

	def _write(self, k, v):
		s = self._s
		if s.tx is not None:
			s.tx[k] = v
		elif v is _DEL:
			s.data.pop(k, None)
		else:
			s.data[k] = v

	def get(self, k, default=None):
		self._s.tick()
		return self._read(k, default)

	def put(self, k, v):
		self._s.tick()
		self._write(k, copy.deepcopy(v))

	def add(self, k, delta):
		self._s.tick()
		nv = (self._read(k, 0) or 0) + delta
		self._write(k, nv)
		return nv

	def put_if_absent(self, k, v):
		self._s.tick()
		if self._read(k, _DEL) is not _DEL:
			return False
		self._write(k, copy.deepcopy(v))
		return True

	def delete(self, k):
		self._s.tick()
		self._write(k, _DEL)

	def keys(self, prefix=""):
		self._s.tick()
		s = self._s
		ks = set(s.data)
		if s.tx:
			for k, v in s.tx.items():
				(ks.discard if v is _DEL else ks.add)(k)
		return sorted(k for k in ks if k.startswith(prefix))

	def tx(self):
		return _TxCtx(self._s)


class Bus:
	def __init__(self, sim):
		self._s = sim

	def publish(self, topic, payload):
		self._s.tick()
		self._s.published.append((topic, copy.deepcopy(payload)))


# ---------------------------------------------------------------- chạy mã người học
def _load(text, names):
	safe = {n: getattr(builtins, n) for n in _SAFE_NAMES if hasattr(builtins, n)}
	safe["print"] = lambda *a, **k: None
	ns = {"__builtins__": safe}
	try:
		exec(compile(text, "<lab>", "exec"), ns)
	except SyntaxError as e:
		return None, "Lỗi cú pháp dòng %s: %s" % (e.lineno, e.msg)
	except ImportError:
		return None, "Không dùng import trong môi trường mô phỏng."
	except Exception as e:
		return None, "Lỗi khi nạp code: %s: %s" % (type(e).__name__, e)
	fns = {}
	for n in names:
		if callable(ns.get(n)):
			fns[n] = ns[n]
		elif n == names[0]:
			return None, "Chưa định nghĩa hàm %s." % n
	return fns, None  # relay là tuỳ chọn: không viết = không có relay


def _call(fn, args, sim, crash_at):
	"""Trả 'ok' | 'crash' | 'loop' | 'error: …'."""
	sim.ops = 0
	sim.crash_at = crash_at
	sim.tx = None
	deadline = time.time() + TIME_LIMIT
	n = [0]

	def tracer(frame, event, arg):
		if event == "line":
			n[0] += 1
			if n[0] > STEP_LIMIT or (n[0] % 500 == 0 and time.time() > deadline):
				raise StepLimit()
		return tracer

	old = sys.gettrace()
	try:
		sys.settrace(tracer)
		fn(*args)
		return "ok"
	except SimCrash:
		return "crash"
	except StepLimit:
		return "loop"
	except Exception as e:  # lỗi thật của hàm người học
		return "error: %s: %s" % (type(e).__name__, e)
	finally:
		sys.settrace(old)
		sim.tx = None
		sim.crash_at = None


def _deliver(fns, chaos, sim, db, bus, msg, crash_at, notes):
	"""At-least-once: lỗi/crash -> giao lại (tối đa MAX_ATTEMPTS). Trả True nếu cuối cùng được ack."""
	entry = fns[chaos["entry"]]
	for attempt in range(MAX_ATTEMPTS if chaos.get("redeliver", True) else 1):
		args = (copy.deepcopy(msg), db, bus) if chaos.get("bus") else (copy.deepcopy(msg), db)
		res = _call(entry, args, sim, crash_at if attempt == 0 else None)
		if res == "ok":
			return True
		if res == "loop":
			notes.append("hàm chạy quá lâu/vòng lặp vô hạn")
			return False
		if res.startswith("error"):
			notes.append(res)
	return False


def _run_relay(fns, chaos, sim, db, bus, crash_at, notes):
	fn = fns[chaos["relay"]]
	res = _call(fn, (db, bus), sim, crash_at)
	if res == "loop":
		notes.append("relay chạy quá lâu/vòng lặp vô hạn")
	elif res.startswith("error"):
		notes.append("relay " + res)
	return res


def _check(chaos, sim):
	problems = []
	for k, v in (chaos.get("expect") or {}).items():
		got = sim.data.get(k)
		if got != v:
			problems.append("%s = %r, mong đợi %r" % (k, got, v))
	key = chaos.get("published_key", "order_id")
	ids = [p.get(key) for _, p in sim.published if isinstance(p, dict)]
	if chaos.get("expect_published") is not None:
		missing = [x for x in chaos["expect_published"] if x not in ids]
		if missing:
			problems.append("sự kiện bị MẤT cho %s (đã ghi DB nhưng không được publish)" % missing)
	ef = chaos.get("events_for")
	if ef:
		pre = ef["prefix"]
		lost = sorted(k[len(pre):] for k in sim.data if k.startswith(pre) and k[len(pre):] not in [str(i) for i in ids])
		if lost:
			problems.append("sự kiện bị MẤT cho %s (đã commit vào DB nhưng không được publish)" % lost)
	orphan = chaos.get("no_orphans")
	if orphan:
		bad = sorted({i for i in ids if i is not None and (orphan["prefix"] + str(i)) not in sim.data})
		if bad:
			problems.append("sự kiện MỒ CÔI %s (đã publish nhưng DB không có dữ liệu)" % bad)
	return problems


def _has_relay(fns, chaos):
	return bool(chaos.get("relay")) and chaos["relay"] in fns


def _scenario(fns, chaos, plan, relays=()):
	"""plan: [(msg_index, crash_at|None)]; relays: [crash_at|None]. Trả (problems, notes, ops_per_msg)."""
	sim = _Sim(chaos.get("db"))
	db, bus = Db(sim), Bus(sim)
	msgs, notes, ops = chaos["messages"], [], {}
	for i, crash_at in plan:
		_deliver(fns, chaos, sim, db, bus, msgs[i], crash_at, notes)
		ops.setdefault(i, sim.ops if crash_at is None else ops.get(i, 0))
	for crash_at in relays:
		if _has_relay(fns, chaos):
			_run_relay(fns, chaos, sim, db, bus, crash_at, notes)
	return _check(chaos, sim), notes, ops


def _scenarios(fns, chaos):
	msgs = chaos["messages"]
	n = len(msgs)
	order = list(range(n))
	has_relay = _has_relay(fns, chaos)
	faults = chaos.get("faults")

	def want(name):
		return faults is None or name in faults

	base_relays = [None, None] if has_relay else []
	_, _, ops = _scenario(fns, chaos, [(i, None) for i in order], base_relays)
	out = [("chạy bình thường, mỗi message giao 1 lần", [(i, None) for i in order], base_relays)]
	for i in order if want("duplicate") else []:
		mid = msgs[i].get("id", i)
		plan = [(j, None) for j in order[: i + 1]] + [(i, None)] + [(j, None) for j in order[i + 1:]]
		out.append(("message %s bị giao TRÙNG (ack bị mất)" % mid, plan, base_relays))
	for i in order if want("crash") else []:
		mid = msgs[i].get("id", i)
		for k in range(1, ops.get(i, 0) + 1):
			plan = [(j, k if j == i else None) for j in order]  # _deliver tự giao lại sau crash
			out.append(("CRASH trước thao tác thứ %d khi xử lý message %s, rồi giao lại" % (k, mid), plan, base_relays))
	if has_relay and want("relay_crash"):
		ops_relay = _relay_ops(fns, chaos)
		for k in range(1, ops_relay + 1):
			out.append(("relay CRASH trước thao tác thứ %d, rồi chạy lại" % k, [(i, None) for i in order], [k, None, None]))
	if n >= 2 and chaos.get("reorder") and want("reorder"):
		out.append(("giao ĐẢO THỨ TỰ", [(i, None) for i in reversed(order)], base_relays))
		out.append(("message %s đến TRỄ (sau các message khác)" % msgs[0].get("id", 0), [(i, None) for i in order[1:]] + [(0, None)], base_relays))
		out.append(("giao trùng message %s sau khi đã xử lý các message khác" % msgs[0].get("id", 0), [(i, None) for i in order] + [(0, None)], base_relays))
	return out[:MAX_SCENARIOS]


def _relay_ops(fns, chaos):
	sim = _Sim(chaos.get("db"))
	db, bus = Db(sim), Bus(sim)
	notes = []
	for m in chaos["messages"]:
		_deliver(fns, chaos, sim, db, bus, m, None, notes)
	_run_relay(fns, chaos, sim, db, bus, None, notes)
	return sim.ops


def run_chaos(chaos, text):
	"""Trả (ok, [thông điệp]). Chạy toàn bộ kịch bản lỗi và báo kịch bản trượt đầu tiên."""
	names = [chaos["entry"]] + ([chaos["relay"]] if chaos.get("relay") else [])
	fns, err = _load(text, names)
	if err:
		return False, [err]
	scen = _scenarios(fns, chaos)
	fails = []
	for desc, plan, relays in scen:
		problems, notes, _ = _scenario(fns, chaos, plan, relays)
		if chaos.get("allow_errors"):
			notes = [x for x in notes if not (x.startswith("error") or x.startswith("relay error"))]
		if problems or notes:
			fails.append((desc, problems + (["lỗi: " + "; ".join(sorted(set(notes)))] if notes else [])))
	head = "Chaos: %d/%d kịch bản đạt." % (len(scen) - len(fails), len(scen))
	if not fails:
		return True, [head + " Hàm chịu được giao trùng, crash và đảo thứ tự."]
	lines = [head]
	for desc, problems in fails[:3]:
		lines.append("✗ %s → %s" % (desc, " | ".join(problems)))
	if len(fails) > 3:
		lines.append("… và %d kịch bản trượt khác." % (len(fails) - 3))
	return False, lines
