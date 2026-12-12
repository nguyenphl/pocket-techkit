# pocket-techkit

Engine GTK3 480×272 dùng chung cho 3 app ôn phỏng vấn Senior/Staff trên Pocket CHIP: `pocket-postgres`, `pocket-mongo`, `pocket-dotnet`. Mỗi app chỉ cung cấp 1 file dữ liệu `SPEC`; engine lo giao diện, lịch ôn, chấm điểm.

## Mục tiêu sư phạm
Biết định nghĩa thì chưa đủ để "bật ra như senior". Engine ép 4 thứ: **tự nhớ ra** (không nhìn đáp án), **tự giải thích bằng lời mình**, **gặp lại đúng lúc sắp quên**, **bị thử dưới áp lực thời gian**.

## 10 chế độ
| # | Chế độ | Làm gì |
|---|---|---|
| 1 | Lộ trình | Bài học 3 cấp: bản chất → code → bẫy → chốt phỏng vấn |
| 2 | Bài ngắn 60s | 1 khái niệm + ẩn dụ + câu chốt PV |
| 3 | Bất ngờ 25s | Sự cố production có đồng hồ; sai/hết giờ vào lịch ôn |
| 4 | Bài dài (Case) | Case study end-to-end: triệu chứng → chẩn đoán → gốc rễ → phương án → rollout |
| 5 | Test & PV | Quiz; tự luận gõ câu trả lời rồi **tự chấm** (máy chỉ gợi ý theo từ khoá) |
| 6 | Fact & Tip | Mẹo nhỏ hay quên |
| 7 | Why-Not | Thẻ "hỏi ngược": **gõ tự giải thích trước**, rồi xem đáp án, rồi chọn Nhớ rõ / Mơ hồ / Quên |
| 8 | Luyện dạng đề | Cày liền 1 dạng đề (Oversell, Lock Ordering, ESR, Outbox…) |
| 9 | Lab viết code | Gõ code/SQL, judge chấm; Postgres có bài **chạy thật** trong sqlite3; lab **chaos** (xem dưới) mô phỏng lỗi phân tán |
| 10 | Ôn hôm nay | SRS Leitner **thống nhất** mọi loại câu; tab *Điểm yếu* theo chủ đề; tab *Mock PV* tính giờ |

## SRS & điểm yếu
- Mọi lần làm bài (quiz, sự cố, dạng đề, why-not, PV, lab) đều ghi vào cùng 1 lịch Leitner: hộp 1/3/7/14/30 ngày. Đúng → lên hộp; Mơ hồ → xuống 1 hộp, mai gặp lại; Sai/Quên → về hộp 0, gặp lại ngay trong ngày.
- Mỗi mục thuộc 1 *chủ đề* (8 chủ đề/app). Tab *Điểm yếu* xếp chủ đề theo điểm (đúng + 0.5×mơ hồ) từ thấp lên cao, chủ đề chưa luyện xếp sau; bấm "Luyện chủ đề này" để cày đúng chỗ yếu.
- Tiến độ lưu ở `~/.local/share/<app_id>/state.json`.

## Chaos judge (`tech_chaos.py`)
Với bài toán microservice, lỗi chỉ lộ khi chạy trong điều kiện xấu. Lab `chaos` cho bạn viết 1 hàm Python tối giản (consumer, hoặc hàm tạo đơn + Outbox relay); bộ mô phỏng broker/DB in-memory chạy nó qua hàng chục kịch bản: **giao trùng**, **crash trước thao tác thứ k rồi giao lại**, **relay crash**, **giao đảo thứ tự/đến trễ**, rồi kiểm bất biến cuối (số dư, "đơn đã commit phải có sự kiện", "không có sự kiện mồ côi"). Thất bại được báo cụ thể: *"CRASH trước thao tác thứ 2 khi xử lý m1 → balance = 80, mong đợi 50"*. Schema: `CONTENT_SCHEMA.md`.

## Quy trình học gợi ý (20–30 phút/ngày)
1. **Ôn hôm nay** (10 mục): làm hết các câu đến hạn trước khi học bài mới.
2. **1 bài Lộ trình hoặc 1 Case dài** mới; đọc xong *đóng lại* và tự nói to 60 giây vì sao + khi nào không dùng.
3. **5 thẻ Why-Not**: gõ tự giải thích trước khi xem. Thành thật khi tự chấm — đây là nơi kiến thức thật sự hình thành.
4. **1 Lab** (cuối tuần: 3 lab).
5. **Mock PV mỗi tuần 1 lần**; sau đó vào tab *Điểm yếu* cày chủ đề thấp nhất.

## Cấu trúc code
- `tech_learn.py` — UI GTK.
- `tech_chaos.py` — bộ mô phỏng lỗi phân tán + judge cho lab `chaos`.
- `tech_core.py` — logic thuần, không GTK: SRS, điểm yếu, chấm rubric, judge lab, chọn đề mock.
- `lint_content.py` — cổng chất lượng nội dung (schema, trùng id, **đáp án đúng không được là option dài nhất >40%**, từ khoá rubric chung chung, lab: lời giải phải qua judge và đề mồi phải trượt).
- `CONTENT_SCHEMA.md` — hợp đồng nội dung cho người/agent viết bài.
- `tests/` — `test_core.py` (logic), `test_ui_flow.py` (chạy luồng UI bằng stub GTK, không cần màn hình; `TEST_SPEC=<file_data.py>` để chạy trên dữ liệu thật).
- `deploy_all.sh` — scp + install lên CHIP (chỉ chạy khi chủ dự án đồng ý).

## Kiểm tra trước khi deploy
```sh
cd pocket-techkit
python3 -I -m unittest discover -s tests -p 'test_core.py'
for p in ../pocket-postgres/pg_data.py ../pocket-mongo/mongo_data.py ../pocket-dotnet/dotnet_data.py; do
  python3 -I lint_content.py $p && TEST_SPEC=$p python3 -I tests/test_ui_flow.py
done
```
