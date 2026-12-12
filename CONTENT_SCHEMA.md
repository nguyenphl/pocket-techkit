# CONTENT_SCHEMA — hợp đồng nội dung cho pocket-postgres / pocket-mongo / pocket-dotnet

Mỗi app có 1 file `SPEC` (`pg_data.py`, `mongo_data.py`, `dotnet_data.py`). Bài dài nằm ở `*_cases.py` (`DEEPS`), lab ở `*_labs.py` (`LABS`); file data nối chúng vào `SPEC` ở cuối file.
Kiểm tra bằng: `python3 -I /Users/blockbase/workspace/pocket-techkit/lint_content.py <file_data.py>` (phải ra `0 lỗi`).

## Quy ước chung
- Tiếng Việt, giữ nguyên thuật ngữ kỹ thuật tiếng Anh. Chỉ văn bản thuần: engine tự escape Pango, **không dùng markdown `**…**`**, không emoji. Dấu backtick `` ` `` được phép để bọc code/identifier.
- Indent bằng **tab** như code hiện có. Màn hình 480×272: mỗi đoạn ngắn, câu cụ thể, tránh tường chữ.
- **Không bịa số liệu kỹ thuật.** Số đo/benchmark chỉ dùng khi là cơ chế có thật hoặc ghi rõ "ví dụ minh hoạ". Tính năng phụ thuộc phiên bản (PG 15+/16+/17+, MongoDB 7/8, .NET 8/9/10…) phải nêu phiên bản và phải chắc chắn; không chắc thì dùng Context7 tra tài liệu hoặc bỏ ra.
- Mỗi mục phải có `id` duy nhất toàn SPEC (prefix gợi ý: quiz `qz_`, twist `tw_`, drill `…dr_`, whynot `wn_`, interview `iv_`, deep `cs_`, lab `lb_`). **Không đổi id đã có** (người học đã có tiến độ gắn id).
- `topic` của mọi mục phải nằm trong `SPEC["topics"]` (8 chủ đề, đã khai ở cuối file data). Mỗi chủ đề nên có >=4 mục ôn lặp.

## Trắc nghiệm (quizzes / twists / topic_drills[].questions)
- Đúng 4 options, `answer` là index đáp án đúng (đang để 0 là được — engine tự xáo trộn khi hiển thị).
- **Chống lộ đáp án qua độ dài** (lỗi lớn nhất của bản cũ): đáp án đúng là option dài nhất chỉ được **<=35%** trong mỗi pool, và không option nào dài hơn >1.5 lần các option còn lại. Cách làm: distractor phải **cụ thể, kỹ thuật, dài tương đương, nghe có lý** (lỗi hiểu nhầm phổ biến thật sự, ví dụ "tăng work_mem" cho vấn đề lock), không dùng distractor 1 dòng cụt ngủn hay phi lý.
- Distractor nên là *sai lầm thật mà dev hay mắc*, không phải câu đùa. `explain` giải thích cả vì sao đáp án đúng, và nếu hay nhầm thì vì sao distractor chính sai.
- twist: `{id, topic, scenario, options, answer, why, interview_say}`; quiz: `{id, topic, q, options, answer, explain}`; drill question: `{id, q, [code], options, answer, explain}`, pack drill có thêm `topic`.

## whynots
`{id, topic, tag, q, physics, senior, exception}` — giữ nguyên nội dung cũ, chỉ bổ sung `id` + `topic`.

## interviews (tự luận, chấm rubric)
`{id, topic, q, rubric: [[nhãn ý, [từ khoá…]], …], model_answer}`
- 3–5 ý trong rubric. Mỗi ý **>=4 từ khoá cụ thể** (tên cơ chế/lệnh/thuật ngữ: `xmin`, `SKIP LOCKED`, `fillfactor`, `ESR`…). Một ý đạt khi người học gõ trúng **>=2 từ khoá khác nhau**, nên hãy liệt kê đủ cách gọi/đồng nghĩa (VN lẫn EN) để câu trả lời đúng không bị chấm hụt.
- **Cấm từ khoá chung chung** (`mới`, `chọn`, `chặn`, `giữ`, `trả`, `đọc`, `lock`, `next`, `sort`…): lint sẽ báo lỗi. Từ khoá tiếng Việt có dấu phải là cụm >=2 từ hoặc >=6 ký tự.
- `model_answer` >=250 ký tự, nói được thành lời trong ~60–90 giây: nêu cơ chế -> hậu quả -> cách xử lý -> trade-off/ngoại lệ.
- Câu hỏi nên là câu Senior/Staff hay gặp, dạng tình huống ("bạn sẽ điều tra thế nào…", "thiết kế … sao cho …"), không phải định nghĩa suông.

## deeps (bài dài / case study)
`{id, topic, level, title, sections: [[tiêu đề, nội dung], …], diagram, code, qa_q, qa_a}`
- **>=5 sections, tổng >=2200 ký tự (mục tiêu 3000–4500)**, theo mạch case thật: Bối cảnh & số liệu triệu chứng -> Chẩn đoán (đọc cái gì, lệnh nào) -> Nguyên nhân gốc (cơ chế vật lý) -> Phương án A/B/C kèm trade-off -> Cách làm được chọn + vì sao -> Rollout/rollback/đo lại -> Bài học & bẫy khi phỏng vấn.
- `diagram`: ASCII art đọc được trong 60 ký tự chiều ngang. `code`: đoạn code/SQL/lệnh chạy được, đúng cú pháp. `qa_q`/`qa_a`: câu hỏi follow-up khó của interviewer và câu trả lời Staff.
- Mỗi case phải **khác** các case đang có (tránh lặp chủ đề) và gắn 1 `topic`. `level` ∈ `basic|mid|adv` (bài dài chủ yếu `adv`/`mid`).

## labs (viết code, có judge)
```python
{
 "id": "lb_xxx", "topic": "...", "level": "mid", "title": "ngắn gọn",
 "task": "Đề bài: ngữ cảnh + yêu cầu cụ thể (tên bảng/cột/hàm), 2–5 dòng",
 "starter": "code mồi có lỗi/thiếu (phải KHÔNG qua judge)",
 "hints": ["gợi ý 1 (nhẹ)", "gợi ý 2 (gần lộ đáp án)"],
 "solution": "lời giải mẫu (PHẢI qua judge)",
 "explain": "vì sao lời giải đúng, bẫy mà starter mắc phải",
 "checks": {"must": [[regex, "mô tả điều thiếu"], ...], "forbid": [[regex, "mô tả điều cần bỏ"], ...]},
 # CHỈ cho Postgres, tuỳ chọn — chạy thử thật trong sqlite3 (in-memory):
 "sql_run": {"setup": "CREATE TABLE ...; INSERT ...;", "expect": [[...], ...], "ordered": False,
             "post": "SELECT ... (tuỳ chọn: chạy câu của người học như script rồi SELECT trạng thái)",
             "min_sqlite": (3, 25)},   # nếu dùng window function (>=3.25), FILTER (>=3.30), upsert (>=3.24)
}
```
- Judge regex chạy với cờ `IGNORECASE|DOTALL`, trên toàn bộ text người học gõ. Viết regex **khoan dung với khoảng trắng/xuống dòng** (`\s+`, `\s*`) và nhiều cách viết tương đương; kiểm đúng *ý nghĩa* (ví dụ có điều kiện `stock >= qty` trong WHERE), không bắt chép đúng từng chữ. `forbid` dùng cho anti-pattern (`SELECT \*`, `.Result`, `Task.Run` trong request, `NOT IN (SELECT`…).
- Lint tự kiểm: `solution` phải qua judge, `starter` phải trượt. Người học gõ trên bàn phím mini: đề **ngắn** (lời giải <=12 dòng).
- `sql_run` (chỉ PG): chỉ dùng cú pháp sqlite chạy được, nhưng bài vẫn dạy ý tưởng Postgres (NOT EXISTS vs NOT IN+NULL, keyset pagination, window/top-N per group, recursive CTE, UPSERT `ON CONFLICT`, atomic `UPDATE … WHERE stock >= n`…). Với bài có `sql_run`, vẫn thêm `checks` để bắt đúng *kỹ thuật* chứ không chỉ đúng kết quả. Với `post`: người học gõ lệnh ghi (UPDATE/INSERT), judge chạy rồi SELECT `post` để so sánh.
- Mongo/.NET: chỉ dùng `checks` (regex), đề kiểu "sửa/viết 1–10 dòng": mongosh (`findOneAndUpdate`, index ESR, pipeline), C# (`await`, `ExecuteUpdateAsync`, `OrderBy` trước khi lock, `CancellationToken`, `[LoggerMessage]`…).

## Mức độ mục tiêu mỗi app
quizzes >= 24 · twists >= 14 · interviews >= 10 · whynots 35 (giữ) · drills giữ nguyên (chỉ sửa distractor + thêm pack `topic`) · deeps >= 8 tổng (có sẵn 1–2, thêm >=7 vào `*_cases.py`) · labs >= 12 trong `*_labs.py`.

## labs kiểu `chaos` (chaos judge — mô phỏng lỗi phân tán)
Người học viết **Python tối giản** (ý tưởng y hệt C#) cho 1 hàm xử lý; `tech_chaos.py` chạy hàm đó qua nhiều kịch bản lỗi rồi kiểm trạng thái cuối. Dùng thay `checks`/`sql_run` khi muốn người học *thấy* lỗi (trùng message, crash giữa chừng, đảo thứ tự, dual-write).
```python
"chaos": {
  "entry": "handle",                    # hàm người học phải định nghĩa: handle(msg, db)  hoặc handle(msg, db, bus) nếu "bus": True
  "relay": "relay",                     # (tuỳ chọn) relay(db, bus): Outbox relay chạy sau khi xử lý xong; người học không viết thì coi như không có
  "bus": True,                          # truyền thêm bus (bus.publish(topic, dict)) vào entry
  "redeliver": True,                    # True (mặc định) = broker giao lại khi lỗi/crash (consumer). False = luồng HTTP/request: crash thì không ai thử lại
  "reorder": True,                      # True = thứ tự giao không được đảm bảo
  "allow_errors": True,                 # (tuỳ chọn) handler được phép ném lỗi có chủ đích (message độc bị từ chối); mặc định ném lỗi = trượt
  "faults": ["duplicate"],              # (tuỳ chọn) chỉ bơm các họ lỗi này: duplicate | crash | relay_crash | reorder. Mặc định: tất cả. Dùng cho bậc thang: lab dễ chỉ duplicate, lab khó thêm crash
  "db": {"balance": 100},               # trạng thái DB đầu
  "messages": [{"id": "m1", "amount": 30}],
  "expect": {"balance": 70},            # trạng thái DB cuối bắt buộc (key vắng mặt = None)
  "events_for": {"prefix": "order:"},   # mọi bản ghi DB đã commit key bắt đầu bằng prefix phải có >=1 sự kiện publish (payload[published_key], mặc định "order_id")
  "no_orphans": {"prefix": "order:"},   # mọi sự kiện publish phải có bản ghi DB tương ứng
  "expect_published": ["o1"],           # (tuỳ chọn) danh sách id bắt buộc xuất hiện
}
```
- API cho người học (tự hiển thị trong UI): `db.get(k, mặc_định)`, `db.put`, `db.add(k, delta)`→mới, `db.put_if_absent`→bool, `db.delete`, `db.keys(prefix)`, `with db.tx():` (nguyên tử; crash trước commit thì huỷ), `bus.publish(topic, dict)` (KHÔNG nằm trong tx).
- Bộ mô phỏng tự sinh kịch bản: bình thường · mỗi message giao TRÙNG · CRASH trước thao tác thứ k của mỗi message rồi giao lại · (có relay) relay crash rồi chạy lại · (reorder) giao đảo thứ tự / đến trễ / trùng muộn. Ghi DB, đọc DB và publish đều tính là 1 thao tác có thể crash.
- `starter` phải là bản **ngây thơ trông có vẻ đúng** (trượt ít nhất 1 kịch bản); `solution` phải qua mọi kịch bản. Lint tự kiểm. Lab nên bẫy đúng 1 lỗi kinh điển (dedupe tách rời hiệu ứng, dual-write, publish-trước-commit, relay đánh dấu-trước-khi-gửi, thiếu version guard…).
- Chỉ dùng builtins cơ bản; không import, không file/mạng. Giới hạn 100k dòng/lần chạy.
