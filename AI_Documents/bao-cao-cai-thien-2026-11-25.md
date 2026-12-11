# Báo cáo cải thiện SuperFreeTTS — 25/11/2026

Nhánh `fix/resource-management`, nền `26.10.4` (không bump version, không commit/push/tag).

## 1. Thanh tiến trình batch không còn "đứng hình"

**Vấn đề:** widget chỉ vẽ lại khi một chunk xong; chunk chậm (P95 10,5–29,9 s với Kokoro/Supertonic) làm đồng hồ, ETA, tốc độ đứng yên → người dùng tưởng treo.

**Đã làm:**
- `batch_progress_ui.py`
  - Thêm `refresh_stats()` và `_refresh_time_labels()`: tính lại Elapsed/ETA/Speed từ trạng thái đã lưu.
  - Thêm nhãn phụ "Đang tạo đoạn hiện tại · Ns" (en: "Still generating current chunk · Ns"), chỉ hiện khi chunk hiện tại chạy quá 3 giây và còn việc.
  - Dịch toàn bộ nhãn widget sang i18n bằng key có sẵn (`progress_elapsed`, `progress_eta`, `progress_speed`, `progress_phase_*`, `progress_help_esc`); thêm key `progress_chunk_wait` cho en + vi.
- `component_batch_preview.py`
  - `QTimer` 1 giây gọi `refresh_stats()`; tự bật khi hiện màn hình đang chạy, tự tắt khi xong/hủy/đóng.
- Test: `tests/test_progress_heartbeat.py` (15 test) — nhịp đồng hồ, ngưỡng hiện/ẩn nhãn chunk, no-op sau khi hoàn tất, i18n vi, start/stop timer.

## 2. Diễn tập phục hồi backup (finding F09)

`backup_guard.py` trước đây không có test nào. Thêm `tests/test_backup_guard.py` (9 test):
- che backup: thay `create_backup` bằng no-op, dừng timer, ghi marker, lưu profile;
- phục hồi: trả lại hàm gốc, bật timer 5 phút, xóa marker, chạy backup an toàn;
- lồng nhau: chỉ phục hồi sau lượt cuối;
- restore khi chưa disable: không làm gì;
- tự sửa marker sót sau crash (heal + backup ngay);
- lỗi timer/backup không làm kẹt trạng thái.

Diễn tập crash-resume giữa batch đã có sẵn (`tests/test_batch_preview_checkpoint.py::test_preview_resume_after_kill_at_fraction`) nên không viết trùng. Nút "chạy lại thẻ lỗi" cũng đã có (`FailureReportDialog.rerun_button_pressed` → `rerun_failed_notes`).

## 3. Phủ test các lỗ hổng lớn

7 file test mới, 114 test:

| File nguồn | Trước | Sau |
|---|---:|---:|
| `realtime_manager.py` | 19,0% | 91,4% |
| `backup_guard.py` | 20,5% | 94,5% |
| `services/service_piper.py` | 9,5% | 64,8% |
| `component_piper_manager.py` | 0% | 47,8% |
| `component_piper_setup.py` | 0% | 57,1% |
| `component_workflow.py` | 9,6% | 37,3% |
| `batch_progress_ui.py` | 12,7% | 50,8% |

Toàn repo: dòng **50,33% → 54,35%**, nhánh **37,70% → 42,58%**. Test: **909 → 1023 pass, 1 skip**.

Nội dung chính: quản lý tag realtime (tạo/xóa tag, preset front/back, cloze, lỗi preset), adapter Piper (quét model, placeholder, các nhánh lỗi thiếu engine/model, retry IPC, engine busy, batch một phần), worker tải model Piper (kiểm hash voices.json, lọc model, kế hoạch tải, lỗi mạng), luồng cài/gỡ Piper (URL theo nền tảng, tải + giải nén + chmod, lỗi), logic WorkflowDialog (thêm/xóa/đổi thứ tự preset, dropdown, dirty-state, validate trước khi chạy, lưu workflow).

## 4. Gates

- `pytest tests/ -q`: 1023 passed, 1 skipped.
- `ruff check`: sạch.
- `i18n_audit.py --check`: en 405/405, vi 405/405.
- `bandit -ll`: High 0, Medium 0, Low 60 (như cũ).
- `verify_package.py`: OK, 2,19 MB, sha256 `d3766a91e88a2cd98f556071ac29768c916174bd4e9cb6a7f9b98b9bd7880abc`.
- CRLF: `test_line_endings` pass (file sửa giữ CRLF, 0 dòng LF lẻ).

## 5. Còn lại

- `component_batch.py` (13,1%), `component_mms_manager.py` (5,0%), `services/kokoro_runner.py` (5,2%) vẫn mỏng — làm tiếp nếu cần.
- Ghi chú nhỏ: `realtime_manager.render_card_template_extract_tts_tag` khai báo tham số là `RealtimeConfig` nhưng thực tế nhận `RealtimeConfigSide` (caller trong `component_realtime_side.py` truyền side). Chỉ sai type hint, runtime đúng; chưa sửa.
- Chưa commit, chưa bump version, chưa push/tag — chờ duyệt.
