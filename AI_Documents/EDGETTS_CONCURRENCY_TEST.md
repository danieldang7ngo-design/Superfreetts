# EdgeTTS Concurrency — Test thực tế & Khuyến nghị

> Ngày test: 2026-08-09. Môi trường: Windows, Python 3.12.10, `edge_tts 7.2.7` (bundled trong `external/`).
> Mục đích: tìm mức concurrency tối ưu cho máy dev (dev dùng full speed; users vẫn nhận mặc định an toàn = 3).

---

## 1. Kiến trúc giới hạn EdgeTTS (3 lớp chồng lên nhau)

| Lớp | Vị trí | Giới hạn |
|---|---|---|
| Thread pool | `tts_orchestrator.py:78` (`max_cap = EDGETTS_MAX_WORKERS`) | pool = min(concurrency_workers, EDGETTS_MAX_WORKERS) |
| Gate HTTP toàn cục | `service_edgetts.py:89-96, 313` | tổng request đồng thời ≤ concurrency_workers (BoundedSemaphore) |
| Clamp cứng | `batch_constants.py:44` (`EDGETTS_MAX_WORKERS`) + `service_edgetts.py:164` (UI max) | không bao giờ vượt EDGETTS_MAX_WORKERS |

- **Không có phép nhân** (vd "20 thread × 10 request = 200"): semaphore toàn cục chặn — tổng request EdgeTTS đồng thời luôn ≤ `concurrency_workers`, không phụ thuộc pool size.
- **Lưu ý:** committed source có `EDGETTS_MAX_WORKERS = 3`. Dù `config.json` để `concurrency_workers: 20`, runtime vẫn clamp về **3** trừ khi nâng `EDGETTS_MAX_WORKERS` qua `_local_override.py`.

## 2. Phương pháp test

- Gửi `N` request song song bằng `asyncio.gather(N)`, mỗi request = 1 luồng WebSocket tới Microsoft Edge TTS (đúng code path của `service_edgetts.get_tts_audio_batch`).
- Tăng N dần trong **1 process duy nhất** (không chạy nhiều subagent song song — cùng 1 IP nên load cộng dồn, không gán được lỗi cho mức nào).
- Phân loại lỗi: 429/403 (rate-limit), 503, timeout, no-audio.

## 3. Kết quả test

### 3.1 Text ngắn (~40 ký tự, voice `vi-VN-HoaiMyNeural`)

| Mức | Wall time | Tỉ lệ thành công | Throughput | avg / p90 / p99 latency |
|---|---|---|---|---|
| 1 | 1.33s | 100% | 0.75 req/s | 1.3 / 1.3 / 1.3s |
| 3 | 2.67s | 100% | 1.12 req/s | 2.0 / 2.6 / 2.6s |
| 5 | 4.07s | 100% | 1.23 req/s | 2.8 / 4.0 / 4.0s |
| 10 | 6.51s | 100% | 1.54 req/s | 3.9 / 6.4 / 6.4s |
| 15 | 9.60s | 100% | 1.56 req/s | 5.8 / 9.0 / 9.0s |
| 20 | 13.64s | 100% | 1.47 req/s | 7.8 / 13.1 / 13.1s |
| 30 | 33.19s | 100% | 0.90 req/s | 12.0 / 21.0 / 21.0s |
| 50 | 30.57s | 100% | 1.64 req/s | 16.4 / 26.7 / 26.7s |
| 60 | 33.9s | 100% | 1.77 req/s | 18.0 / 30.5 / 33.2s |
| 80 | 43.3s | 100% | 1.85 req/s | 23.2 / 39.0 / 42.8s |
| **100** | **53.5s** | **100%** | **1.87 req/s** | **29.0 / 48.5 / 53.1s** |
| 150 | 81.3s | 100% | 1.84 req/s | 41.6 / 69.4 / 78.6s |
| 200 | 109.1s | 100% | 1.83 req/s | 57.2 / 98.1 / 107.1s |
| 300 | 188.6s | **89%** (268/300, 32 timeout) | 1.42 req/s | 113.2 / 161.2 / 173.1s |

### 3.2 Text dài (~200 ký tự, tiếng Việt có dấu)

| Mức | Wall time | Tỉ lệ thành công | Throughput | avg / p90 / p99 latency |
|---|---|---|---|---|
| 20 | 65.1s | 100% | 0.31 req/s | 45.5 / 58.7 / 60.3s |
| 50 | 103.3s | 100% | 0.48 req/s | 42.7 / 77.8 / 92.1s |
| **100** | **141.7s** | **100%** | **0.71 req/s** | **70.4 / 106.7 / 126.5s** |

## 4. Phân tích

1. **Microsoft không rate-limit (không 429/403)** kể cả ở 300 concurrent — nhưng **serialize theo IP**: càng nhiều request song song, mỗi request chờ càng lâu; throughput bão hòa ~1.8 req/s (text ngắn).
2. **Điểm vỡ là timeout 180s** (`EDGETTS_TASK_TIMEOUT_SECONDS` trong addon), không phải rate-limit. Ở 300: p99 = 173s chạm trần → 32/300 fail. Ở 200: p99 = 107s → an toàn.
3. **Đỉnh hiệu quả = 100 concurrent**:
   - Text ngắn: throughput cao nhất 1.87 req/s.
   - Text dài: vẫn đang tăng (0.71 req/s) nhưng p99 = 126.5s — dưới 180s, còn dư địa.
   - Từ 100 → 200: throughput KHÔNG tăng (bão hòa), chỉ latency tệ hơn.

## 5. Cấu hình đã áp dụng (dev machine)

- `superfreetts_addon/_local_override.py` (mới, **gitignored** — không ship trong `.ankiaddon`):
  ```python
  EDGETTS_MAX_WORKERS = 100
  ```
- `config.json`: `configuration.service_config.EdgeTTS.concurrency_workers = 100` (trước là 20).
- **Verify:** cả 3 lớp clamp đều ra 100 (pool `engine_config['EdgeTTS']` = 100, service gate = 100).

### Cách đổi mức
- Muốn an toàn hơn: sửa `_local_override.py` → `EDGETTS_MAX_WORKERS = 50` (+ set `config.json` = 50).
- Muốn về mặc định: xóa `_local_override.py`, set `config.json` = 3.
- **KHÔNG dùng 2 script `set_edge_workers_20.py` / `set_edge_workers_3.py`** — chúng sửa trực tiếp `batch_constants.py` (làm dirty source). `_local_override.py` là cơ chế chuẩn (đã có sẵn trong `batch_constants.py:45-46`).

## 6. Khuyến nghị cho batch 2800 items

- **Chọn mức 100** (đang cấu hình): throughput đỉnh, 100% thành công, p99 vẫn dưới timeout 180s.
- Ước tính thời gian:
  - Toàn bộ text ngắn (~40 ký tự): 2800 ÷ 1.87 ≈ **25 phút**.
  - Toàn bộ text dài (~200 ký tự): 2800 ÷ 0.71 ≈ **66 phút**.
  - Hỗn hợp thực tế (flashcard): **~30-45 phút**.
- Tăng lên 200 KHÔNG nhanh hơn (bão hòa), chỉ tăng rủi ro latency. 300 là không nên (timeout).
- Nếu text chủ yếu dài >150 ký tự, có thể cân nhắc 60-80 để giữ p99 an toàn hơn; nhưng 100 vẫn hợp lệ vì đã có retry (mặc định 3 lần, backoff 5s).

## 7. Rủi ro

- Chạy 100+ concurrent đồng nghĩa chấp nhận rủi ro bị Microsoft giới hạn/ban IP nếu burst kéo dài — đây là lý do committed source giữ mặc định 3 cho users.
- `build_share.py` khi build `.ankiaddon` sẽ tự reset `config.json` về defaults và không đóng gói `_local_override.py` (gitignored) → users luôn nhận mức an toàn.

---

## Do lai 2026-12

> Do lại sau khi sửa retry/permit (branch `fix/resource-management`). Số liệu cũ ở trên (2026-08-09, `edge_tts 7.2.7`, Windows) không còn dùng để quyết định: Microsoft đã trả 429 ngay cả ở mức 3.

- **Ngày:** 2026-12-09, 21:16–21:24 (+07).
- **Máy:** AMD Ryzen 7 5800H, Linux cachyos 7.3.8-1, Python 3.14.10 (`.venv`).
- **Addon:** 26.10.4 (chưa bump), `EDGETTS_MAX_WORKERS = 3` (không đổi trong source, không tạo `_local_override.py`).
- **Client:** vendored `edge_tts 7.3.1` (`external/edge_tts`).
- **Voice:** `vi-VN-HoaiMyNeural`; corpus 24 từ + 6 câu đuôi, seed 1337 (text ngắn có dấu).
- **Lệnh chạy (đúng nguyên văn):**
  ```
  .venv/bin/python scripts/bench_edgetts_throughput.py --arms 3,6,12 --requests 300 \
      --voice vi-VN-HoaiMyNeural --out /tmp/bench_edgetts.json --warmup 10 --gap 60
  ```
  Mỗi arm: 10 request warmup (không tính), 300 request đo, nghỉ 60 s giữa các arm. Bench gọi thẳng `Communicate.stream()` như addon, không qua cooldown/retry của service.

| Arm (workers) | n | p50 (ms) | p95 (ms) | max (ms) | req/s | ok | rate_limited | closed_before_audio | timeout | max_concurrency |
|---|---|---|---|---|---|---|---|---|---|---|
| 3 | 300 | 866.1 | 1355.6 | 4382.6 | 3.428 | 253 | 47 | 0 | 0 | 3 |
| 6 | 300 | 947.1 | 1377.9 | 10634.6 | 6.283 | 233 | 66 | 0 | 0 | 6 |
| 12 | 300 | 970.1 | 1294.6 | 3162.0 | 12.758 | 220 | 80 | 0 | 0 | 12 |

Ghi chú: arm 6 còn 1 bucket `connectivity` (1 request), không có `closed_before_audio`/`timeout` trong cả 3 arm.

### Ngưỡng (so với cap 3)

| Tiêu chí | Ngưỡng | Cap 6 | Cap 12 |
|---|---|---|---|
| Throughput | ≥ 1.5× cap 3 (≥ 5.142 req/s) | 6.283 → **đạt** (1.83×) | 12.758 → **đạt** (3.72×) |
| p95 | ≤ 1.25× cap 3 (≤ 1694.5 ms) | 1377.9 → **đạt** (1.02×) | 1294.6 → **đạt** (0.95×) |
| 429/403 | phải bằng 0 | 66 → **KHÔNG đạt** | 80 → **KHÔNG đạt** |

### Kết luận: **giu cap 3**

Ngưỡng "zero 429/403" fail ở **cả ba** arm, kể cả baseline cap 3 (47/300 ≈ 15.7%). Cap 6 và cap 12 vượt hai ngưỡng còn lại, nhưng điều kiện là đồng thời (AND), nên không đủ căn cứ để nâng cap. Đây cũng là lý do không tạo `superfreetts_addon/_local_override.py`.

- Ước tính cho 3 030 request ở cap 3: 3030 ÷ 3.428 ≈ **884 s (~14.7 phút)** — **CHUA KIEM CHUNG**: con số này bỏ qua retry, 429 backoff và phần second pass, nên thời gian thực của batch sẽ dài hơn.
- Việc 429 xuất hiện ở mức 3 cho thấy giới hạn phía Microsoft hiện thấp hơn lần đo 2026-08; cơ chế retry riêng lẻ (không khóa batch) là cần thiết, không phải tối ưu hóa.


## Pacer 2026-12-10

> Đo để quyết định có bật mặc định `pacing_enabled` hay không. Gate (AND, cả hai lần đo): **429 ≤ 10 %** và **wall(có retry) của arm `on` ≤ 1,15 × arm `off`** cùng lần, `ok(on) ≥ ok(off)`, `timeout` / `closed_before_audio` không tăng.

- **Ngày:** 2026-12-10, 21:06–21:36 (+07).
- **Máy:** AMD Ryzen 7 5800H, Linux cachyos 7.3.8-1, Python 3.14.10 (`.venv`).
- **Addon:** 26.10.4 (chưa bump), `EDGETTS_MAX_WORKERS = 3` (không đổi), vendored `edge_tts 7.3.1`.
- **Voice:** `vi-VN-HoaiMyNeural`, seed 1337. Mỗi arm 300 request đo, 3 worker, `--retry-429 3`.
- **Chuẩn bị:** `--self-test` **PASS** lúc 21:06 (4 tuần tự + 8 ở cap 3, có 1 × 429) — server đang trả lời.
- **Lệnh (đúng nguyên văn):**
  ```
  .venv/bin/python scripts/bench_edgetts_throughput.py --workers 3 --requests 300 \
      --retry-429 3 --pacer off --out /tmp/pacer_A_off.json
  sleep 120
  .venv/bin/python scripts/bench_edgetts_throughput.py --workers 3 --requests 300 \
      --retry-429 3 --pacer on  --out /tmp/pacer_A_on.json
  ```
  Lần 2 đảo thứ tự (`on` trước, `off` sau) để triệt tiêu trôi budget theo giờ.

Bench retry 429 đúng công thức của service (`min(15, attempt*5*uniform(0,75..1,25))`); trước bản này bench không retry nên 429 chỉ tốn ~150 ms và arm bị chặn trông "nhanh" nhất.

| Lần đo | Giờ | Arm | attempts | 429 | 429 % | ok | wall (s) | p50 (ms) | p95 (ms) | pacer rate cuối | pacer waits |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 21:08 | off | 350 | không ghi* | — | 299 | **201,39** | 732,9 | 1131,9 | — | 0 |
| 1 | 21:13 | on | 333 | không ghi* | — | 300 | **395,32** | 3493,1 | 3955,8 | 0,8 | 301 |
| 2 | 21:26 | on | 331 | 31 | 9,4 | 299 | **361,26** | 3126,3 | 4027,4 | 0,8 | 295 |
| 2 | 21:34 | off | 321 | 21 | 6,5 | 299 | **120,17** | 694,0 | 990,5 | — | 0 |

\* Lần đo 1 chạy trước khi bench biết đếm 429 xuyên retry (`buckets` chỉ còn bucket cuối, 429 đã được retry che). Wall của lần 1 vẫn dùng được; số 429 lấy từ lần đo 2.

- Bucket `connectivity`: arm `on` lần 1 **không có** (`/tmp/pacer_A_on.json`: `buckets = {"ok": 300}`); ba arm còn lại đúng 1 (`299 ok + 1 connectivity`). **Không** arm nào có `timeout`, `closed_before_audio`, `auth_403`.
- `max_ms`: 10 642,9 ms (A_off), 4 407,4 ms (A_on), 13 216,7 ms (B_on), 10 902,7 ms (B_off). Outlier >10 s chỉ ở A_off/B_on/B_off; A_on chỉ 4,4 s. Một request chậm, không lan sang request khác.

### Kết luận: **KHÔNG SHIP — giữ `pacing_enabled = False`**

| Tiêu chí | Ngưỡng | Lần 1 | Lần 2 |
|---|---|---|---|
| 429 / attempts | ≤ 10 % | không đo được | 9,4 % → **đạt** |
| wall (on) | ≤ 1,15 × off | 395,32 / 201,39 = **1,96×** → **KHÔNG đạt** | 361,26 / 120,17 = **3,01×** → **KHÔNG đạt** |
| ok (on) ≥ ok (off) | ≥ | 300 ≥ 299 → đạt | 299 ≥ 299 → đạt |
| timeout / closed_before_audio | không tăng | 0/0 → đạt | 0/0 → đạt |

Pacer có tác dụng đúng như thiết kế — nó bóp rate xuống sàn `MIN_RATE = 0,8` req/s và chờ tổng 668–763 s — nhưng **không hạ được 429**: arm `on` ở lần 2 vẫn 9,4 % trong khi arm `off` ngay sau đó chỉ 6,5 %. Nghĩa là trần 429 ở đây không phải tốc độ gửi mà là budget theo key/IP (xem CHUA KIEM CHUNG #6), nên giảm tốc chỉ kéo dài wall (2–3×) mà không mua được gì.

Hệ quả: `pacing_enabled` mặc định **False** trong `advanced_configuration_options` (`service_edgetts.py`), module `superfreetts_addon/edgetts_pacer.py` **giữ lại** (bench còn dùng, lần sau chỉ cần bật cờ). Người dùng có thể tự bật trong Advanced; đo lại với batch thật trước khi nghĩ tới việc đổi default.

## Tái dùng kết nối — kết quả đo

Kết luận: **không ship trong đợt này** (item "dùng lại kết nối" như đề bài gốc).

- `Communicate.__stream()` mở `ClientSession` cho từng lượt, và `ClientResponse.close()` gọi `self._connection.close()` (`external/aiohttp/client_reqrep.py:594-605`) chứ không trả socket về pool ⇒ một `connector` dùng chung chỉ tiết kiệm DNS + tạo object.
- Đo trên máy này: DNS `getaddrinfo` median **0,38 ms**; tạo `ClientSession` + `TCPConnector` median **0,02 ms** ⇒ **≈ 0,4 ms/request**, tức ~0,05 % của p50 ~850 ms. Dưới ngưỡng 5 % rất xa ⇒ loại.
- Trần của mọi phương án bỏ handshake là **54,0 ms** (median TCP+TLS 5 lần; lần đầu 143,2 ms), tức ~6 % p50 — không phải 12–30 %.
- Multi-turn (nhiều lượt SSML trên một WebSocket) **chạy được**: 3 lượt/1 socket, 241 / 233 / 231 ms, `close_code=None`. Nhưng một chunk EdgeTTS chỉ có 3 text (`batch_orchestrator.py:707`) và mỗi call chạy trong event loop riêng (`run_async_safe` → `asyncio.run`) ⇒ socket không sống qua chunk. Muốn có lợi phải đổi chunk 3 → 12 (B5-A): 9 handshake × 54 ms / 3 worker ≈ 162 ms mỗi chunk 12 text ⇒ **≈ 4,6 %** trên 880 s — vẫn dưới ngưỡng 5 % ⇒ để đợt sau, cần fork vendor + đổi chunking.
