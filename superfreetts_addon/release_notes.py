from dataclasses import dataclass
import re
from typing import Dict, List, Optional, Tuple


@dataclass(frozen=True)
class ReleaseNoteEntry:
    version: str
    title: Dict[str, str]
    bullets: Dict[str, List[str]]


RELEASE_NOTES: List[ReleaseNoteEntry] = [
    ReleaseNoteEntry(
        version="26.12.4",
        title={
            "en": "Code reorganized by feature",
            "vi": "Dọn lại mã nguồn, chia theo tính năng",
            "ko": "코드를 기능별로 정리했습니다",
            "ja": "ソースコードを機能ごとに整理しました",
            "zh-CN": "源代码已按功能重新整理",
            "zh-TW": "原始碼已依功能重新整理",
            "sv": "Koden är omorganiserad efter funktion",
        },
        bullets={
            "en": [
                "The add-on's source code is now grouped into folders by feature (audio, batch, engines, UI and so on), which makes it easier to maintain. Nothing about how the add-on works has changed.",
                "A new architecture guide for developers explains where to add or remove a feature.",
                "The test suite was reorganized the same way and duplicate tests were removed; all 1,149 remaining tests pass.",
                "Updating does not change your settings, presets, or voice preferences.",
            ],
            "vi": [
                "Mã nguồn của add-on giờ được chia vào từng thư mục theo tính năng (âm thanh, batch, engine, giao diện...), dễ bảo trì hơn. Cách add-on hoạt động không thay đổi gì.",
                "Có thêm tài liệu kiến trúc dành cho người phát triển, chỉ rõ cần thêm hoặc gỡ một tính năng ở đâu.",
                "Bộ test cũng được chia lại tương tự và bỏ các test trùng; toàn bộ 1.149 test còn lại đều qua.",
                "Cập nhật không làm thay đổi cấu hình, preset hay tuỳ chọn giọng của bạn.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.12.3",
        title={
            "en": "Voices Microsoft delisted work again",
            "vi": "Giọng đã bị Microsoft gỡ lại dùng được",
            "ko": "MS가 목록에서 뺀 음성이 다시 작동합니다",
            "ja": "配信停止になった音声が再び使えます",
            "zh-CN": "已被下架的语音重新可用",
            "zh-TW": "已被下架的語音重新可用",
            "sv": "Röst borttagen av Microsoft fungerar igen",
        },
        bullets={
            "en": [
                "EdgeTTS voices that Microsoft removed from its published list (for example `en-GB-SoniaNeural`) are rebuilt from the stored voice_key, so batches stop failing with Voice not found.",
                "Sub-region and script voices work too, such as `zh-CN-liaoning-XiaobeiNeural` and `iu-Latn-CA-SiqiniqNeural`, including presets whose voice_key is a dict.",
                "A rebuilt voice is labelled gender Any, keeps the speed/pitch/volume options, and the voice-selection dialog shows and selects it.",
            ],
            "vi": [
                "Giọng EdgeTTS đã bị Microsoft gỡ khỏi danh sách (ví dụ `en-GB-SoniaNeural`) được dựng lại từ voice_key đã lưu, nên batch không còn báo Voice not found.",
                "Giọng tiểu vùng và theo hệ chữ cũng chạy, như `zh-CN-liaoning-XiaobeiNeural` và `iu-Latn-CA-SiqiniqNeural`, kể cả preset có voice_key dạng dict.",
                "Giọng dựng lại được gán giới tính Any, giữ tuỳ chọn speed/pitch/volume, và hộp thoại chọn giọng hiện đúng giọng đó.",
            ],
            "ko": [
                "MS가 공개 목록에서 삭제한 EdgeTTS 음성(예: `en-GB-SoniaNeural`)을 저장된 voice_key로 다시 만들어, 더 이상 Voice not found 오류가 나지 않습니다.",
                "`zh-CN-liaoning-XiaobeiNeural`, `iu-Latn-CA-SiqiniqNeural`처럼 하위 지역·문자 음성도 되살아나며, voice_key가 dict인 프리셋도 동작합니다.",
                "복원된 음성은 성별 Any로 표시되고 speed/pitch/volume 옵션을 그대로 가지며, 음성 선택 창에서도 그 음성이 보이고 선택됩니다.",
            ],
            "ja": [
                "Microsoft が公開リストから削除した EdgeTTS 音声（例: `en-GB-SoniaNeural`）を保存済みの voice_key から復元するため、Voice not found で失敗しなくなります。",
                "`zh-CN-liaoning-XiaobeiNeural` や `iu-Latn-CA-SiqiniqNeural` のような下位地域・表記体系の音声にも対応し、voice_key が dict のプリセットも使えます。",
                "復元した音声は性別 Any として扱われ、speed/pitch/volume のオプションを保ち、音声選択ダイアログにも表示されて選択されます。",
            ],
            "zh-CN": [
                "微软已从公开列表移除的 EdgeTTS 语音（例如 `en-GB-SoniaNeural`）会用已保存的 voice_key 重新构建，批量任务不再报 Voice not found。",
                "`zh-CN-liaoning-XiaobeiNeural`、`iu-Latn-CA-SiqiniqNeural` 等次区域和文字语音同样可用，voice_key 为 dict 的预设也能工作。",
                "重建的语音标为性别 Any，保留 speed/pitch/volume 选项，语音选择对话框会显示并选中该语音。",
            ],
            "zh-TW": [
                "微軟已從公開清單移除的 EdgeTTS 語音（例如 `en-GB-SoniaNeural`）會用已儲存的 voice_key 重新建立，批次工作不再回報 Voice not found。",
                "`zh-CN-liaoning-XiaobeiNeural`、`iu-Latn-CA-SiqiniqNeural` 等次區域與文字語音同樣可用，voice_key 為 dict 的預設也能運作。",
                "重建的語音標記為性別 Any，保留 speed/pitch/volume 選項，語音選擇對話框會顯示並選取該語音。",
            ],
            "sv": [
                "EdgeTTS-röster som Microsoft tagit bort från sin lista (till exempel `en-GB-SoniaNeural`) byggs upp igen från det sparade voice_key, så batchar slutar misslyckas med Voice not found.",
                "Röster för underregioner och skriftsystem fungerar också, som `zh-CN-liaoning-XiaobeiNeural` och `iu-Latn-CA-SiqiniqNeural`, även när voice_key är en dict.",
                "En återuppbyggd röst får kön Any, behåller speed/pitch/volume och visas och väljs i röstväljaren.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.12.2",
        title={
            "en": "Cleaner code, same add-on",
            "vi": "Code gọn hơn, add-on không đổi",
            "ko": "코드는 더 깔끔하게, 애드온은 그대로",
            "ja": "コードはすっきり、アドオンはそのまま",
            "zh-CN": "代码更简洁，插件行为不变",
            "zh-TW": "程式碼更精簡，外掛行為不變",
            "sv": "Renare kod, samma tällägg",
        },
        bullets={
            "en": [
                "Code cleanup under the hood: unused bundled libraries and dead code were removed. Nothing about how the add-on works has changed, and all 1,098 tests still pass.",
                "The download attached to this release is still the 26.12.1 package, unchanged. This release mainly tidies the source code so the add-on stays easier to maintain.",
                "If you already use 26.12.1, you can keep using it as it is.",
            ],
            "vi": [
                "Dọn code bên trong: đã loại bỏ các thư viện đóng gói không còn dùng và code chết. Cách add-on hoạt động không thay đổi gì, và cả 1.098 test vẫn qua.",
                "File tải kèm bản này vẫn là gói 26.12.1, không thay đổi. Bản này chủ yếu dọn mã nguồn để sau này bảo trì dễ hơn.",
                "Nếu bạn đang dùng 26.12.1 thì cứ dùng tiếp như cũ.",
            ],
            "ko": [
                "내부 코드 정리: 더 이상 쓰지 않는 번들 라이브러리와 죽은 코드를 제거했습니다. 애드온 작동 방식은 전혀 바뀌지 않았고, 1,098개 테스트도 모두 통과합니다.",
                "이 릴리스에 첨부된 다운로드 파일은 그대로 26.12.1 패키지입니다. 이번 릴리스는 주로 소스 코드를 정리해 유지보수를 쉬운 데 목적이 있습니다.",
                "이미 26.12.1을 쓰고 있다면 그대로 계속 쓰셔도 됩니다.",
            ],
            "ja": [
                "内部コードの整理: 使われなくなった同梱ライブラリと不要なコードを削除しました。アドオンの動作は何も変わらず、1,098 件のテストもすべて通っています。",
                "このリリースに添付されているダウンロードは、変わらず 26.12.1 のパッケージです。今回は主にソースコードを整理し、今後の保守をしやすくするためのリリースです。",
                "すでに 26.12.1 をお使いなら、そのまま使い続けて問題ありません。",
            ],
            "zh-CN": [
                "内部代码清理：移除了不再使用的内置库和无用代码。插件的工作方式没有任何变化，1,098 个测试全部通过。",
                "此版本附带的下载文件仍是 26.12.1 的安装包，没有变化。本次发布主要是整理源代码，让后续维护更轻松。",
                "如果你已经在用 26.12.1，可以继续照常使用。",
            ],
            "zh-TW": [
                "內部程式碼清理：移除不再使用的內建程式庫與無用程式碼。外掛的運作方式完全沒有改變，1,098 個測試全部通過。",
                "此版本附帶的下載檔案仍是 26.12.1 的安裝包，沒有變動。本次發佈主要是整理原始碼，讓後續維護更輕鬆。",
                "如果你已经在使用 26.12.1，可以繼續照常使用。",
            ],
            "sv": [
                "Kodstädning under huven: oanvända medföljande bibliotek och död kod har tagits bort. Tillägget fungerar precis som förut och alla 1 098 tester går fortfarande igenom.",
                "Nedladdningen som hör till den här versionen är fortfarande paketet 26.12.1, oförändrat. Den här versionen städar mest källkoden så att tillägget blir lättare att underhålla.",
                "Om du redan använder 26.12.1 kan du fortsätta med den som den är.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.12.1",
        title={
            "en": "Audio that completes, a bar that moves, and how to avoid throttling",
            "vi": "Audio trọn vẹn, thanh tiến trình chạy thật, và cách tránh bị giới hạn tốc độ",
            "ko": "오디오가 끝까지 생성되고 진행 표시줄이 움직입니다. 속도 제한을 피하는 방법도 함께.",
            "ja": "音声が最後まで生成され、進行バーが動きます。制限を避けるコツも。",
            "zh-CN": "音频完整生成、进度条真正移动，以及如何避免被限流",
            "zh-TW": "音訊完整產生、進度條真正移動，以及如何避免被限流",
            "sv": "Ljud som blir klart, en mätare som rör sig och hur du undviker strypning",
        },
        bullets={
            "en": [
                "Missing or cut-off audio is caught and retried: a connection that goes quiet is now given up after 60 seconds instead of hanging, and a half-received audio file is fetched again instead of being kept as a broken mp3 for good.",
                "A throttled request no longer stops the batch: one too-many-requests answer from Microsoft used to pause every worker for a minute; now only that request waits and retries.",
                "The progress bar moves: it used to stand still and jump to the end. Elapsed time, ETA and speed now update every second, the bar fills as each card finishes, and a line tells you when the chunk being generated is simply slow.",
                "Throttling (HTTP 429) is Microsoft's budget per internet connection, not our speed. We measured it: pacing ourselves made runs 2-3 times slower and did not produce fewer 429s, so the add-on does not slow itself down, it retries.",
                "What helps: generate about 100 cards per run, then wait about 5 minutes before the next run. If a run starts to crawl, stop, wait 10-15 minutes and continue. Ten 100-card runs finish faster overall than one 1000-card run: our 100-card runs took 49 s, 58 s, 76 s and 84 s, with 9.1 %, 11.5 %, 15.4 % and 21.4 % of requests throttled.",
                "To be honest: a pause makes throttling less likely, it does not remove it. We still measured 18.5 % after a 21-hour break. Because the add-on retries on its own, a throttled request costs time, not audio: one 119-card run with 18.5 % throttled still finished in 96.8 s.",
                "Runtime logs now sit in user_files/log/ next to usage_log.json, so they survive an add-on update, and Anki no longer prints a red traceback when you quit.",
            ],
            "vi": [
                "Audio thiếu hoặc bị cắt giờ được phát hiện và thử lại: kết nối im lặng được bỏ sau 60 giây thay vì treo, và file audio nhận được một nửa sẽ được tải lại thay vì bị giữ làm mp3 hỏng mãi mãi.",
                "Một request bị giới hạn tốc độ không còn làm đứng cả batch: trước đây chỉ một câu trả lời quá nhiều request của Microsoft là mọi luồng dừng cả phút; giờ chỉ request đó chờ và thử lại.",
                "Thanh tiến trình chạy thật: trước đây nó đứng im rồi nhảy tới cuối. Thời gian đã chạy, thời gian còn lại và tốc độ giờ cập nhật mỗi giây, thanh tiến trình tô theo từng thẻ xong, và có dòng báo khi đoạn đang tạo chỉ là chậm.",
                "Bị giới hạn tốc độ (HTTP 429) là hạn mức của Microsoft theo địa chỉ IP, không phải do tốc độ của mình. Bọn mình đã đo: tự làm chậm lại khiến mỗi lần chạy chậm gấp 2-3 lần mà không giảm số 429, nên add-on không tự hãm tốc mà thử lại.",
                "Cách chạy hiệu quả: tạo khoảng 100 thẻ mỗi lần, rồi chờ khoảng 5 phút trước lần sau. Nếu một lần chạy bắt đầu chậm bất thường, dừng lại, chờ 10-15 phút rồi làm tiếp. Mười lần chạy 100 thẻ nhanh hơn một lần chạy 1000 thẻ: các lần 100 thẻ của bọn mình mất 49 giây, 58 giây, 76 giây và 84 giây, với 9,1 %, 11,5 %, 15,4 % và 21,4 % request bị giới hạn.",
                "Nói thật: nghỉ giúp giảm khả năng bị giới hạn chứ không xoá bỏ. Bọn mình vẫn đo được 18,5 % sau khi nghỉ 21 tiếng. Vì add-on tự thử lại, request bị giới hạn chỉ tốn thời gian chứ không mất audio: một lần chạy 119 thẻ với 18,5 % bị giới hạn vẫn xong sau 96,8 giây.",
                "Log chạy giờ nằm trong user_files/log/ cạnh usage_log.json nên không mất khi cập nhật add-on, và Anki không còn in traceback đỏ khi bạn thoát.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.10.4",
        title={
            "en": "EdgeTTS is back, and presets keep their voice",
            "vi": "EdgeTTS hoạt động trở lại, preset giữ đúng giọng",
            "ko": "EdgeTTS가 다시 작동하고 프리셋이 음성을 유지합니다",
            "ja": "EdgeTTS が復活し、プリセットの声が保持されます",
            "zh-CN": "EdgeTTS 恢复可用，预设会保留所选声音",
            "zh-TW": "EdgeTTS 恢復可用，預設會保留所選聲音",
            "sv": "EdgeTTS fungerar igen och förvalen behåller sin röst",
        },
        bullets={
            "en": [
                "EdgeTTS speaks again: Microsoft retired the old WebSocket host, so 26.10.4 connects to api.msedgeservices.com (fixes the HTTP 403 error).",
                "Preset voices are saved again: an empty voice_id repairs itself, the chosen voice survives a service being switched off temporarily, and Piper voices report the correct language code (fixes \"No Voice has been set\").",
                "Closing Anki now stops local engines at once: all four process pools shut down in under 0.5 s, and a watchdog ends an orphaned child process after 10 s.",
                "Fewer silent failures: 43 bare `except: pass` blocks were removed, and a service that fails to import is retried up to 3 times.",
                "Cleaner and better tested: dead modules removed, gui_utils.py cut from 2,602 to 1,079 lines with all seven themes unchanged, and the suite grew from 493 to 909 passing tests.",
            ],
            "vi": [
                "EdgeTTS nói lại được: Microsoft đã ngừng host WebSocket cũ, nên 26.10.4 kết nối tới api.msedgeservices.com (sửa lỗi HTTP 403).",
                "Preset lưu được giọng trở lại: voice_id rỗng tự phục hồi, giọng đã chọn không mất khi dịch vụ tạm tắt, giọng Piper báo đúng mã ngôn ngữ (sửa lỗi \"No Voice has been set\").",
                "Tắt Anki là engine cục bộ dừng ngay: cả 4 process pool đóng trong dưới 0,5 giây, watchdog kết thúc tiến trình con mồ côi sau 10 giây.",
                "Ít lỗi bị bỏ qua hơn: đã xoá 43 chỗ `except: pass`, module dịch vụ import lỗi được thử lại tối đa 3 lần.",
                "Gọn và được kiểm thử tốt hơn: bỏ module chết, gui_utils.py từ 2.602 còn 1.079 dòng với cả 7 giao diện giữ nguyên, bộ test tăng từ 493 lên 909 test pass.",
            ],
            "ko": [
                "EdgeTTS가 다시 작동합니다. Microsoft가 기존 WebSocket 호스트를 종료해 26.10.4는 api.msedgeservices.com에 연결합니다(HTTP 403 오류 수정).",
                "프리셋 음성이 다시 저장됩니다. 빈 voice_id는 자동 복구되고, 서비스를 잠시 꺼도 선택한 음성이 유지되며, Piper 음성은 올바른 언어 코드를 표시합니다(\"No Voice has been set\" 수정).",
                "Anki를 닫으면 로컬 엔진이 즉시 멈춥니다. 4개 프로세스 풀이 0.5초 이내에 종료되고, watchdog이 10초 후 고아 자식 프로세스를 끝냅니다.",
                "조용한 실패가 줄었습니다. 43개의 `except: pass`를 제거했고, 서비스 import 실패 시 최대 3회 재시도합니다.",
                "더 가볍고 테스트가 강해졌습니다. 죽은 모듈을 제거하고 gui_utils.py를 2,602줄에서 1,079줄로 줄였으며 7개 테마는 그대로이고, 테스트는 493개에서 909개 통과로 늘었습니다.",
            ],
            "ja": [
                "EdgeTTS が再び話します。Microsoft が従来の WebSocket ホストを終了したため、26.10.4 は api.msedgeservices.com に接続します(HTTP 403 エラーを修正)。",
                "プリセットの声が再び保存されます。空の voice_id は自動修復され、サービスを一時的に無効にしても選択した声が保持され、Piper の声は正しい言語コードを報告します(\"No Voice has been set\" を修正)。",
                "Anki を閉じるとローカルエンジンが即座に停止します。4 つのプロセスプールが 0.5 秒以内に終了し、watchdog が 10 秒後に孤立した子プロセスを終了します。",
                "サイレント失敗が減りました。43 か所の `except: pass` を削除し、サービスの import 失敗は最大 3 回再試行します。",
                "より軽く、テストも強化されました。不要なモジュールを削除し、gui_utils.py を 2,602 行から 1,079 行に削減(7 テーマは不変)、テストは 493 件から 909 件合格に増えました。",
            ],
            "zh-CN": [
                "EdgeTTS 恢复发声：Microsoft 已停用旧的 WebSocket 主机，26.10.4 改为连接 api.msedgeservices.com（修复 HTTP 403 错误）。",
                "预设重新能保存声音：空的 voice_id 会自动修复，服务临时关闭时已选声音仍保留，Piper 声音报告正确的语言代码（修复“No Voice has been set”）。",
                "关闭 Anki 时本地引擎立即停止：4 个进程池在 0.5 秒内关闭，看门狗在 10 秒后结束孤立的子进程。",
                "更少静默失败：移除 43 处 `except: pass`，服务模块导入失败最多重试 3 次。",
                "更精简、测试更充分：删除无用模块，gui_utils.py 从 2,602 行减到 1,079 行（7 套主题不变），测试从 493 个增加到 909 个通过。",
            ],
            "zh-TW": [
                "EdgeTTS 恢復發聲：Microsoft 已停用舊的 WebSocket 主機，26.10.4 改為連線 api.msedgeservices.com（修正 HTTP 403 錯誤）。",
                "預設集重新能儲存聲音：空的 voice_id 會自動修復，服務暫時關閉時已選聲音仍保留，Piper 聲音回報正確的語言代碼（修正「No Voice has been set」）。",
                "關閉 Anki 時本機引擎立即停止：4 個進程池在 0.5 秒內關閉，看門狗在 10 秒後結束孤立的子進程。",
                "更少無聲失敗：移除 43 處 `except: pass`，服務模組匯入失敗最多重試 3 次。",
                "更精簡、測試更完整：刪除無用模組，gui_utils.py 從 2,602 行減到 1,079 行（7 套主題不變），測試從 493 個增加到 909 個通過。",
            ],
            "sv": [
                "EdgeTTS talar igen: Microsoft har stängt den gamla WebSocket-värden, så 26.10.4 ansluter till api.msedgeservices.com (åtgärdar HTTP 403).",
                "Förval sparar rösten igen: ett tomt voice_id repareras automatiskt, den valda rösten finns kvar när en tjänst tillfälligt stängs av, och Piper-röster rapporterar rätt språkkod (åtgärdar \"No Voice has been set\").",
                "När Anki stängs stoppas lokala motorer direkt: alla fyra processpooler stängs på under 0,5 s och en watchdog avslutar en övergiven barnprocess efter 10 s.",
                "Färre tysta fel: 43 ställen med `except: pass` togs bort och en tjänst som misslyckas med import försöker igen upp till 3 gånger.",
                "Renare och bättre testat: döda moduler borttagna, gui_utils.py kortad från 2 602 till 1 079 rader med alla sju teman oförändrade, och sviten växte från 493 till 909 godkända tester.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.10.3",
        title={
            "en": "Safer updates, a much smaller download, clearer messages",
            "vi": "Cập nhật an toàn hơn, nhẹ hơn, thông báo rõ hơn",
            "ko": "더 안전한 업데이트, 더 작은 다운로드, 더 명확한 안내",
            "zh-CN": "更新更安全、下载更小、提示更清晰",
            "zh-TW": "更新更安全、下載更小、提示更清楚",
            "ja": "安全な更新、軽いダウンロード、わかりやすい表示",
            "sv": "Säkrare uppdateringar, mindre nedladdning, tydligare meddelanden",
        },
        bullets={
            "en": [
                        "Updating no longer resets your setup: presets, workflows, mapping rules and worker counts are kept, and a copy of the old config is saved first.",
                        "Cancel keeps what is done: notes that already finished are saved, and the rest are no longer marked as errors.",
                        "Much smaller download: about 2 MB instead of 84 MB, because engines and voice models are fetched only when you use them.",
                        "Every button and message now has English and Vietnamese text, so no raw labels are shown anymore.",
                        "A batch that stops responding now stops cleanly and tells you, instead of hanging silently.",
                        "The log file no longer grows forever: it rotates at 5 MB and keeps 3 older copies.",
                        "Cleaner internals (smaller batch functions, fewer hidden errors), so problems are easier to find and fix.",
            ],
            "vi": [
                        "Cập nhật không còn làm mất cài đặt: preset, workflow, quy tắc gán và số luồng được giữ nguyên, đồng thời có bản sao lưu cấu hình cũ trước khi đổi.",
                        "Bấm Huỷ vẫn giữ phần đã xong: các note đã tạo xong được lưu, phần còn lại không bị đánh dấu lỗi nữa.",
                        "File tải về nhẹ hơn nhiều: khoảng 2 MB thay vì 84 MB, vì engine và model giọng chỉ được tải khi bạn dùng.",
                        "Mọi nút và thông báo đều có tiếng Anh và tiếng Việt, không còn hiện chữ thô.",
                        "Batch bị treo sẽ dừng gọn và báo rõ, không treo im lặng nữa.",
                        "File log không phình mãi: tự xoay vòng ở 5 MB và giữ 3 bản cũ.",
                        "Bên trong gọn hơn (hàm batch nhỏ hơn, ít lỗi bị bỏ qua), nên dễ tìm và sửa lỗi hơn.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.10.2",
        title={
            "en": "Stability, security, and packaging hardening",
            "vi": "Ổn định, bảo mật và đóng gói chắc chắn hơn",
            "ko": "안정성, 보안 및 패키징 강화",
            "zh-CN": "稳定性、安全性与打包强化",
            "zh-TW": "穩定性、安全性與封裝強化",
            "ja": "安定性・セキュリティ・パッケージングの強化",
            "sv": "Stabilitet, säkerhet och paketering",
        },
        bullets={
            "en": [
                "Fixed a startup ImportError caused by an obsolete ONNX service; fresh installs now load cleanly.",
                "RAM-aware local engine concurrency now works without psutil by reading OS memory information directly, and logs one [RAM] decision per launch.",
                "EdgeTTS defaults to 3 workers (down from 100), preventing rate limits and excessive memory use; higher values are capped at 3.",
                "Downloads now use timeouts, size checks, SHA-256 verification for Python/Piper, and a safe single-connection fallback when range requests are unsupported.",
                "Installer archives are extracted with path-traversal, symlink, and zip-bomb protection; the voice cache uses JSON/SHA-256 instead of pickle.",
                "Batch processing waits up to 3 minutes for slow tasks instead of failing after 60 seconds; all seven UI languages remain available with English fallback.",
                "Local engine requests now time out (60/120/150s) with one kill-and-retry instead of hanging; a busy engine reports immediately instead of queueing silently.",
                "Batch progress is checkpointed by note ID with atomic writes, so a crash resumes without skipping or repeating notes; re-applying the same audio no longer duplicates [sound:...] tags.",
                "Batch Preview (the live batch flow) now resumes after a crash: reopen the batch, press Generate, and already-applied notes are skipped.",
                "A CPU thread budget keeps local engines within the machine's logical CPUs; manual worker overrides are warned about but never silently lowered.",
                "Audio is saved in the engine's native format (offline engines: WAV, EdgeTTS: MP3); MP3 is produced by conversion only when you pick it and a converter exists -- already-correct files are never re-encoded.",
                "OGG is retired: new files are MP3/WAV only; old OGG preferences and voice options fall back to WAV, and existing OGG cache files are still read.",
            ],
            "vi": [
                "Sửa lỗi ImportError khi khởi động do dịch vụ ONNX cũ; cài mới giờ tải sạch.",
                "Giới hạn song song engine cục bộ theo RAM giờ hoạt động không cần psutil bằng cách đọc thông tin bộ nhớ hệ điều hành trực tiếp, và ghi một quyết định [RAM] mỗi lần khởi động.",
                "EdgeTTS mặc định 3 worker (giảm từ 100), tránh giới hạn tốc độ và tốn RAM; giá trị cấu hình cao hơn sẽ được giới hạn ở 3.",
                "Tải xuống giờ có timeout, kiểm tra kích thước, xác minh SHA-256 cho Python/Piper và tự chuyển sang tải một kết nối khi máy chủ không hỗ trợ range.",
                "Khoảng nén cài đặt được giải nén an toàn (chống path traversal, symlink, zip bomb); bộ nhớ đệm giọng dùng JSON/SHA-256 thay vì pickle.",
                "Xử lý hàng loạt chờ tối đa 3 phút cho tác vụ chậm thay vì lỗi sau 60 giây; cả 7 ngôn ngữ giao diện vẫn hiển thị với fallback tiếng Anh.",
                "Request tới engine cục bộ giờ có deadline (60/120/150 giây) kèm đúng một lần kill-and-retry thay vì treo; engine bận sẽ báo ngay thay vì xếp hàng im lặng.",
                "Tiến độ batch được checkpoint theo note ID với ghi nguyên tử, nên crash có thể resume mà không bỏ sót hay lặp note; áp lại cùng một file audio không còn nhân đôi thẻ [sound:...].",
                "Batch Preview (luồng batch đang chạy thật) giờ resume được sau crash: mở lại batch, bấm Tạo audio, các note đã áp sẽ được bỏ qua.",
                "Ngân sách thread CPU giữ các engine cục bộ trong số CPU logic của máy; worker do người dùng đặt sẽ được cảnh báo nhưng không bị tự hạ.",
                "Audio được lưu đúng định dạng engine tạo ra (engine offline: WAV, EdgeTTS: MP3); chỉ convert sang MP3 khi bạn chọn MP3 và có bộ chuyển -- file đã đúng định dạng không bao giờ bị encode lại.",
                "OGG đã nghỉ hưu: file mới chỉ còn MP3/WAV; preference OGG cũ và voice option OGG được chuyển về WAV, file cache OGG cũ vẫn đọc được.",
            ],
            "ko": [
                "더 이상 사용하지 않는 ONNX 서비스로 인한 시작 ImportError를 수정했습니다. 새 설치가 정상적으로 로드됩니다.",
                "로컬 엔진 동시 실행을 RAM에 맞게 제한하는 기능이 psutil 없이 OS 메모리 정보를 직접 읽어 동작하며, 실행할 때마다 [RAM] 결정을 한 번 기록합니다.",
                "EdgeTTS 기본 워커를 100개에서 3개로 줄여 속도 제한과 과도한 메모리 사용을 방지합니다. 3보다 큰 값은 3으로 제한됩니다.",
                "다운로드에 타임아웃, 크기 확인, Python/Piper용 SHA-256 검증, 범위 요청 미지원 시 안전한 단일 연결 폴백을 추가했습니다.",
                "설치 압축 파일을 경로 탐색, 심볼릭 링크, zip 폭탄으로부터 안전하게 풉니다. 음성 캐시는 pickle 대신 JSON/SHA-256을 사용합니다.",
                "배치 처리는 느린 작업을 60초 후 실패시키지 않고 최대 3분까지 기다립니다. 7개 UI 언어는 모두 영어 폴백과 함께 유지됩니다.",
            ],
            "zh-CN": [
                "修复了因废弃 ONNX 服务导致的启动 ImportError；全新安装现在可正常加载。",
                "本地引擎并发现在无需 psutil，直接读取操作系统内存信息来按 RAM 限制，并在每次启动时记录一条 [RAM] 决策。",
                "EdgeTTS 默认工作线程从 100 降至 3，避免限流和内存占用过高；高于 3 的值将被限制为 3。",
                "下载现在带超时、大小校验、Python/Piper 的 SHA-256 验证，并在服务器不支持范围请求时安全回退到单连接。",
                "安装包解压具备路径穿越、符号链接和 zip 炸弹防护；语音缓存改用 JSON/SHA-256，不再使用 pickle。",
                "批处理对慢任务最多等待 3 分钟，而不是 60 秒后失败；全部 7 种界面语言继续提供，并回退到英语。",
            ],
            "zh-TW": [
                "修正因廢棄 ONNX 服務導致的啟動 ImportError；全新安裝現在可正常載入。",
                "本機引擎並行現在無需 psutil，直接讀取作業系統記憶體資訊來依 RAM 限制，並在每次啟動時記錄一筆 [RAM] 決策。",
                "EdgeTTS 預設工作執行緒從 100 降至 3，避免限流和記憶體占用過高；高於 3 的值將被限制為 3。",
                "下載現在具備逾時、大小檢查、Python/Piper 的 SHA-256 驗證，並在伺服器不支援範圍請求時安全回退至單一連線。",
                "安裝封裝解壓具備路徑穿越、符號連結和 zip 炸彈防護；語音快取改用 JSON/SHA-256，不再使用 pickle。",
                "批次處理對慢速工作最多等待 3 分鐘，而不是 60 秒後失敗；全部 7 種介面語言繼續提供，並回退至英語。",
            ],
            "ja": [
                "廃止されたONNXサービスによる起動時のImportErrorを修正しました。新規インストールでも正常に読み込まれます。",
                "ローカルエンジンの同時実行をRAMに応じて制限する機能が、psutilなしでOSのメモリ情報を直接読み取って動作し、起動ごとに[RAM]の判断を1回記録します。",
                "EdgeTTSの既定ワーカーを100から3に減らし、レート制限や過剰なメモリ使用を防ぎます。3を超える値は3に制限されます。",
                "ダウンロードにタイムアウト、サイズ確認、Python/PiperのSHA-256検証、範囲リクエスト非対応時の安全な単一接続フォールバックを追加しました。",
                "インストーラーアーカイブはパストラバーサル、シンボリックリンク、zip爆弾から保護して展開します。音声キャッシュはpickleではなくJSON/SHA-256を使用します。",
                "バッチ処理は遅いタスクを60秒で失敗させず最大3分待機します。7つのUI言語はすべて英語フォールバック付きで利用できます。",
            ],
            "sv": [
                "Ett ImportError vid start orsakat av en föråldrad ONNX-tjänst har åtgärdats; nya installationer laddas nu korrekt.",
                "RAM-anpassad samtidighet för lokala motorer fungerar nu utan psutil genom att läsa operativsystemets minnesinformation direkt, och loggar ett [RAM]-beslut per start.",
                "EdgeTTS använder nu 3 arbetare som standard (ned från 100), vilket förhindrar hastighetsbegränsningar och hög minnesanvändning; värden över 3 begränsas till 3.",
                "Nedladdningar har nu timeouts, storlekskontroll, SHA-256-verifiering för Python/Piper och en säker återgång till en anslutning när servern inte stöder range-förfrågningar.",
                "Installerarens arkiv packas upp med skydd mot path traversal, symlänkar och zip-bomber; röstcachen använder JSON/SHA-256 i stället för pickle.",
                "Batchbearbetning väntar upp till 3 minuter på långsamma uppgifter i stället för att misslyckas efter 60 sekunder; alla sju gränssnittsspråk finns kvar med engelsk fallback.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.10.1",
        title={
            "en": "Linux engine fixes, EdgeTTS 7.3.1, and text-processing correction",
            "vi": "Sửa engine trên Linux, EdgeTTS 7.3.1 và sửa xử lý văn bản",
            "ko": "Linux 엔진 수정, EdgeTTS 7.3.1 및 텍스트 처리 교정",
            "zh-CN": "Linux 引擎修复、EdgeTTS 7.3.1 和文本处理修正",
            "zh-TW": "Linux 引擎修復、EdgeTTS 7.3.1 和文字處理修正",
            "ja": "Linuxエンジン修正、EdgeTTS 7.3.1、テキスト処理の修正",
            "sv": "Linux-motorfixar, EdgeTTS 7.3.1 och textbehandlingskorrigering",
        },
        bullets={
            "en": [
                "Linux engine setup fixes: Piper downloads show progress, correct --espeak_data flag, Supertonic streaming install with pinned cache, bundled espeak-ng preferred, MMS honors the configured engine path.",
                "EdgeTTS upgraded from 7.2.7 to 7.3.1 (upstream rany2/edge-tts); all voices and settings keep working.",
                "The 'remove symbols' step now only strips characters with no reading value (/ \\ | - _ * ` ~ ^); meaningful characters (& % $ # @ + =), punctuation and brackets are kept.",
                "Default interface language for fresh installs is now English.",
            ],
            "vi": [
                "Sửa cài đặt engine trên Linux: tải Piper hiện tiến trình, đúng cờ --espeak_data, cài Supertonic dạng stream với cache cố định, ưu tiên espeak-ng đi kèm, MMS dùng đúng đường dẫn engine đã cấu hình.",
                "Nâng EdgeTTS từ 7.2.7 lên 7.3.1 (theo repo gốc rany2/edge-tts); mọi giọng và cài đặt vẫn hoạt động.",
                "Bước 'xoá ký tự' giờ chỉ xoá ký tự không có giá trị đọc (/ \\ | - _ * ` ~ ^); giữ ký tự có nghĩa (& % $ # @ + =), dấu câu và ngoặc.",
                "Ngôn ngữ giao diện mặc định cho cài mới giờ là tiếng Anh.",
            ],
            "ko": [
                "Linux 엔진 설치 수정: Piper 다운로드 진행률 표시, 올바른 --espeak_data 플래그, 고정 캐시를 사용한 Supertonic 스트리밍 설치, 동봉된 espeak-ng 우선 사용, MMS가 설정된 엔진 경로를 준수.",
                "EdgeTTS를 7.2.7에서 7.3.1로 업그레이드(원본 rany2/edge-tts); 모든 음성과 설정이 그대로 동작합니다.",
                "'기호 제거' 단계는 이제 읽을 가치가 없는 문자(/ \\ | - _ * ` ~ ^)만 제거하고, 의미 있는 문자(& % $ # @ + =), 구두점, 괄호는 유지합니다.",
                "새로 설치할 때 기본 인터페이스 언어가 이제 영어입니다.",
            ],
            "zh-CN": [
                "Linux 引擎安装修复：Piper 下载显示进度、正确的 --espeak_data 标志、使用固定缓存的 Supertonic 流式安装、优先使用自带的 espeak-ng、MMS 遵循已配置的引擎路径。",
                "EdgeTTS 从 7.2.7 升级到 7.3.1（上游 rany2/edge-tts）；所有声音和设置不受影响。",
                "“移除符号”步骤现在只移除没有朗读价值的字符（/ \\ | - _ * ` ~ ^），保留有意义的字符（& % $ # @ + =）、标点和括号。",
                "全新安装的默认界面语言现为英语。",
            ],
            "zh-TW": [
                "Linux 引擎安裝修復：Piper 下載顯示進度、正確的 --espeak_data 旗標、使用固定快取的 Supertonic 串流安裝、優先使用隨附的 espeak-ng、MMS 遵循已設定的引擎路徑。",
                "EdgeTTS 從 7.2.7 升級到 7.3.1（上游 rany2/edge-tts）；所有聲音與設定不受影響。",
                "「移除符號」步驟現在只移除沒有朗讀價值的字元（/ \\ | - _ * ` ~ ^），保留有意義的字元（& % $ # @ + =）、標點與括號。",
                "全新安裝的預設介面語言現為英文。",
            ],
            "ja": [
                "Linuxエンジンのセットアップ修正：Piperダウンロードの進捗表示、正しい--espeak_dataフラグ、固定キャッシュでのSupertonicストリーミングインストール、同梱espeak-ngの優先使用、MMSが設定済みエンジンパスを尊重。",
                "EdgeTTSを7.2.7から7.3.1にアップグレード（上流rany2/edge-tts）；すべての音声と設定はそのまま動作します。",
                "「記号を削除」ステップは読み上げる価値のない文字（/ \\ | - _ * ` ~ ^）のみ削除し、意味のある文字（& % $ # @ + =）、句読点、括弧は保持します。",
                "新規インストールの既定インターフェース言語が英語になりました。",
            ],
            "sv": [
                "Linux-motorfixar: Piper-nedladdningar visar förlopp, korrekt --espeak_data-flagga, Supertonic strömmande installation med fast cache, medföljande espeak-ng prioriteras, MMS respekterar den konfigurerade motorsökvägen.",
                "EdgeTTS uppgraderad från 7.2.7 till 7.3.1 (uppströms rany2/edge-tts); alla röster och inställningar fungerar som tidigare.",
                "Steget 'ta bort symboler' tar nu bara bort tecken utan läsvärde (/ \\ | - _ * ` ~ ^); meningsfulla tecken (& % $ # @ + =), skiljetecken och parenteser behålls.",
                "Standardspråk för nya installationer är nu engelska.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.9.1",
        title={
            "en": "Engines no longer read punctuation like slash, dash or underscore",
            "vi": "Engine không còn đọc các ký tự như gạch chéo, dấu gạch ngang hay gạch dưới",
            "ko": "슬래시, 대시, 밑줄 같은 구두점을 더 이상 읽지 않습니다",
            "zh-CN": "引擎不再朗读斜杠、破折号或下划线等标点",
            "zh-TW": "引擎不再朗讀斜線、破折號或底線等標點",
            "ja": "スラッシュ、ダッシュ、アンダースコアなどの記号を読み上げなくなります",
            "sv": "Motorerna läser inte längre upp skiljetecken som snedstreck, bindestreck eller understreck",
        },
        bullets={
            "en": [
                "All engines now skip punctuation characters with no reading value (such as / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ `, and more) so they are never pronounced out loud.",
                "Comma (,) and dot (.) are kept, because they are natural pausing characters that engines should respect.",
                "Added natively to every engine through the shared text-processing pipeline (new \"Remove symbols...\" option in Text Processing), so no per-engine changes are needed.",
            ],
            "vi": [
                "Tất cả engine giờ bỏ qua các ký tự không có giá trị đọc (như / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ `, v.v.) để chúng không bao giờ bị đọc thành tiếng.",
                "Dấu phẩy (,) và dấu chấm (.) được giữ lại, vì chúng là ký tự ngắt nghỉ tự nhiên mà engine nên tôn trọng.",
                "Được thêm natively cho mọi engine qua pipeline xử lý văn bản dùng chung (tuỳ chọn mới \"Xoá ký tự...\" trong Xử lý Văn bản), không cần sửa từng engine.",
            ],
            "ko": [
                "모든 엔진이 읽을 가치가 없는 구두점(예: / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ ` 등)을 건너뛰어 절대 소리 내어 읽지 않습니다.",
                "쉼표(,)와 마침표(.)는 엔진이 존중해야 하는 자연스러운 일시정지 문자이므로 유지됩니다.",
                "공유 텍스트 처리 파이프라인(텍스트 처리의 새 \"기호 제거...\" 옵션)을 통해 모든 엔진에 기본 제공되므로 엔진별 변경이 필요 없습니다.",
            ],
            "zh-CN": [
                "所有引擎现在都会跳过没有朗读价值的标点符号（如 / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ ` 等），绝不会将其读出。",
                "逗号（,）和句点（.）会被保留，因为它们是引擎应尊重的自然停顿字符。",
                "通过共享的文本处理流水线（文本处理中的新“移除符号...”选项）为每个引擎原生添加，无需逐引擎修改。",
            ],
            "zh-TW": [
                "所有引擎現在都會跳過沒有朗讀價值的標點符號（如 / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ ` 等），絕不會將其讀出。",
                "逗號（,）和句點（.）會被保留，因為它們是引擎應尊重的自然停頓字元。",
                "透過共用的文字處理管線（文字處理中的新「移除符號...」選項）為每個引擎原生加入，無需逐引擎修改。",
            ],
            "ja": [
                "すべてのエンジンが読み上げる価値のない記号（例: / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ ` など）をスキップし、絶対に読み上げません。",
                "カンマ（,）とドット（.）はエンジンが尊重すべき自然な間の文字なので保持されます。",
                "共有のテキスト処理パイプライン（テキスト処理の新しい「記号を削除...」オプション）を通じてすべてのエンジンにネイティブに追加されるため、エンジンごとの変更は不要です。",
            ],
            "sv": [
                "Alla motorer hoppar nu över skiljetecken utan läsvärde (t.ex. / | \\ - _ ; : ' \" [ ] { } ( ) * & ^ % $ # @ ! ~ ` m.fl.) så de aldrig läses upp.",
                "Komma (,) och punkt (.) behålls, eftersom de är naturliga paus-tecken som motorerna bör respektera.",
                "Lagt till nativt för alla motorer via den delade textbehandlings-pipelinen (nytt \"Ta bort symboler...\"-alternativ i Textbehandling) — inga per-motor-ändringar behövs.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.9.0",
        title={
            "en": "Native Linux support for Supertonic & Piper, plus RAM stability",
            "vi": "Hỗ trợ Linux gốc cho Supertonic & Piper, ổn định RAM hơn",
            "ko": "Supertonic·Piper 리눅스 네이티브 지원 및 RAM 안정성",
            "zh-CN": "Supertonic 和 Piper 的原生 Linux 支持及内存稳定性",
            "zh-TW": "Supertonic 和 Piper 的原生 Linux 支援及記憶體穩定性",
            "ja": "Supertonic と Piper のネイティブLinux対応とRAM安定性",
            "sv": "Inbyggt Linux-stöd för Supertonic & Piper, plus RAM-stabilitet",
        },
        bullets={
            "en": [
                "Native Linux support: Supertonic and Piper now run directly on Linux (x86_64) using a dedicated virtual environment and native binaries — no WINE needed for these engines.",
                "Supertonic install fixed on Arch/CachyOS: the setup now creates an isolated venv (bypassing the PEP 668 'externally managed' system Python) and installs pip + supertonic inside it.",
                "'Python not found' Piper error fixed: Setup now points the engine to the correct Python interpreter instead of the engine folder.",
                "Linux native Piper binary: Piper Setup downloads and uses the Linux piper binary (with espeak-ng + onnxruntime) on x86_64 instead of the Windows .exe.",
                "RAM stability: the neural engine process pool now closes stdout/stderr pipes and waits on shutdown, closes the debug log handle even if spawn fails, and the MMS/sherpa model cache is bounded to prevent unbounded memory growth.",
                "Cross-platform hardening: opening log/model folders now uses xdg-open on Linux/macOS instead of the Windows-only os.startfile.",
            ],
            "vi": [
                "Hỗ trợ Linux gốc: Supertonic và Piper giờ chạy trực tiếp trên Linux (x86_64) bằng môi trường ảo chuyên dụng và binary gốc — không cần WINE cho các engine này.",
                "Sửa lỗi cài Supertonic trên Arch/CachyOS: quá trình cài đặt giờ tạo venv riêng (bỏ qua PEP 668 'externally managed' trên Python hệ thống) và cài pip + supertonic bên trong venv đó.",
                "Sửa lỗi 'Không tìm thấy Python' của Piper: Setup giờ trỏ engine tới đúng trình thông dịch Python thay vì thư mục engine.",
                "Piper binary gốc cho Linux: Piper Setup tải và dùng binary piper Linux (kèm espeak-ng + onnxruntime) trên x86_64 thay vì file .exe của Windows.",
                "Ổn định RAM: process pool của engine nơ-ron giờ đóng luồng stdout/stderr và chờ khi tắt, đóng handle log ngay cả khi spawn lỗi, và bộ nhớ đệm model MMS/sherpa được giới hạn để tránh tăng bộ nhớ không kiểm soát.",
                "Củng cố đa nền tảng: mở thư mục log/model giờ dùng xdg-open trên Linux/macOS thay vì os.startfile (chỉ có trên Windows).",
            ],
            "ko": [
                "네이티브 Linux 지원: Supertonic와 Piper가 전용 가상 환경과 네이티브 바이너리로 Linux(x86_64)에서 직접 실행됩니다. 이 엔진에는 WINE이 필요 없습니다.",
                "Arch/CachyOS에서 Supertonic 설치 수정: 설정이 이제 PEP 668 'externally managed' 시스템 Python을 우회하는 격리된 venv를 만들고 그 안에 pip + supertonic을 설치합니다.",
                "Piper 'Python을 찾을 수 없음' 오류 수정: 설정이 이제 엔진 폴더 대신 올바른 Python 인터프리터를 가리킵니다.",
                "Linux 네이티브 Piper 바이너리: Piper 설정이 x86_64에서 Windows .exe 대신 Linux piper 바이너리(espeak-ng + onnxruntime 포함)를 다운로드해 사용합니다.",
                "RAM 안정성: 신경망 엔진 프로세스 풀이 종료 시 stdout/stderr 파이프를 닫고 대기하며, 생성 실패 시에도 디버그 로그 핸들을 닫고, MMS/sherpa 모델 캐시를 제한해 무한 메모리 증가를 방지합니다.",
                "크로스 플랫폼 강화: 로그/모델 폴더 열기가 Windows 전용 os.startfile 대신 Linux/macOS에서 xdg-open을 사용합니다.",
            ],
            "zh-CN": [
                "原生 Linux 支持：Supertonic 和 Piper 现在可通过专用虚拟环境和原生二进制直接在 Linux（x86_64）上运行——这些引擎不再需要 WINE。",
                "修复 Arch/CachyOS 上的 Supertonic 安装：安装过程现在会创建隔离的 venv（绕过 PEP 668“外部管理”的系统 Python）并在其中安装 pip 和 supertonic。",
                "修复 Piper“找不到 Python”错误：安装程序现在指向正确的 Python 解释器，而不是引擎文件夹。",
                "Linux 原生 Piper 二进制：Piper 安装程序在 x86_64 上下载并使用 Linux piper 二进制（含 espeak-ng + onnxruntime），而非 Windows .exe。",
                "内存稳定性：神经引擎进程池现在在关闭时关闭 stdout/stderr 管道并等待，即使生成失败也会关闭调试日志句柄，并限制 MMS/sherpa 模型缓存以防止无界内存增长。",
                "跨平台加固：打开日志/模型文件夹时在 Linux/macOS 上使用 xdg-open，而非仅限 Windows 的 os.startfile。",
            ],
            "zh-TW": [
                "原生 Linux 支援：Supertonic 和 Piper 現在可透過專用虛擬環境與原生二進位直接在 Linux（x86_64）上執行——這些引擎不再需要 WINE。",
                "修復 Arch/CachyOS 上的 Supertonic 安裝：安裝流程現在會建立隔離的 venv（繞過 PEP 668「外部管理」的系統 Python）並在其中安裝 pip 與 supertonic。",
                "修復 Piper「找不到 Python」錯誤：安裝程式現在指向正確的 Python 直譯器，而非引擎資料夾。",
                "Linux 原生 Piper 二進位：Piper 安裝程式在 x86_64 上下載並使用 Linux piper 二進位（含 espeak-ng + onnxruntime），而非 Windows .exe。",
                "記憶體穩定性：神經引擎程序池現在在關閉時關閉 stdout/stderr 管道並等待，即使生成失敗也會關閉除錯記錄句柄，並限制 MMS/sherpa 模型快取以防止無界記憶體成長。",
                "跨平台強化：開啟日誌/模型資料夾時在 Linux/macOS 上使用 xdg-open，而非僅限 Windows 的 os.startfile。",
            ],
            "ja": [
                "ネイティブLinux対応: SupertonicとPiperが専用の仮想環境とネイティブバイナリでLinux(x86_64)上で直接動作します。これらのエンジンにはWINEは不要です。",
                "Arch/CachyOSでのSupertonicインストールを修正: セットアップがPEP 668「外部管理」のシステムPythonを回避する隔離されたvenvを作成し、その中にpipとsupertonicをインストールします。",
                "Piperの「Pythonが見つかりません」エラーを修正: セットアップがエンジンフォルダではなく正しいPythonインタプリタを指すようになりました。",
                "LinuxネイティブPiperバイナリ: Piperセットアップがx86_64でWindowsの.exeではなくLinux用piperバイナリ(espeak-ng + onnxruntimeを含む)をダウンロードして使用します。",
                "RAM安定性: ニューラルエンジンのプロセスプールが終了時にstdout/stderrパイプを閉じて待機し、生成失敗時もデバッグログハンドルを閉じ、MMS/sherpaモデルキャッシュを制限して無制限のメモリ増加を防ぎます。",
                "クロスプラットフォーム強化: ログ/モデルフォルダのオープンがWindows専用のos.startfileの代わりにLinux/macOSでxdg-openを使用します。",
            ],
            "sv": [
                "Inbyggt Linux-stöd: Supertonic och Piper kör nu direkt på Linux (x86_64) med en dedikerad virtuell miljö och inbyggda binärfiler — ingen WINE behövs för dessa motorer.",
                "Supertonic-installationen fixad på Arch/CachyOS: installationen skapar nu ett isolerat venv (kringgår PEP 668 'externally managed' system-Python) och installerar pip + supertonic inuti det.",
                "'Python hittades inte'-fel för Piper åtgärdat: Setup pekar nu på rätt Python-tolk istället för motormappen.",
                "Inbyggd Piper-binär för Linux: Piper Setup laddar ner och använder Linux-piper-binären (med espeak-ng + onnxruntime) på x86_64 istället för Windows-.exe.",
                "RAM-stabilitet: processpoolen för neurala motorer stänger nu stdout/stderr-rör och väntar vid avstängning, stänger debug-logghanteringen även om spawn misslyckas, och MMS/sherpa-modellcachen begränsas för att hindra oändlig minnesväxt.",
                "Plattformsoberoende förstärkning: att öppna logg-/modellmappar använder nu xdg-open på Linux/macOS istället för Windows-only os.startfile.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.14",
        title={
            "en": "Services tab now follows every theme",
            "vi": "Tab Dịch vụ giờ theo đúng mọi giao diện",
            "ko": "서비스 탭이 모든 테마를 따르도록 개선",
            "zh-CN": "服务选项卡现已适配全部主题",
            "zh-TW": "服務分頁現已套用所有主題",
            "ja": "サービスタブが全テーマに追従",
            "sv": "Tjänst-fliken följer nu alla teman",
        },
        bullets={
            "en": [
                "The Services tab (section headers, Setup buttons, separators, status badges, search box) now inherits the active theme's colors and light/dark mode instead of hardcoded blue, purple, and amber.",
                "Status badges are color-coded per theme: Ready (green), Setup needed (accent), Disabled (muted), Free, and Recommended.",
            ],
            "vi": [
                "Tab Dịch vụ (tiêu đề nhóm, nút Setup, đường phân cách, huy hiệu trạng thái, ô tìm kiếm) giờ lấy màu theo theme đang chọn và chế độ sáng/tối, thay vì xanh/cam/tím cứng.",
                "Huy hiệu trạng thái có màu riêng theo theme: Sẵn sàng (xanh lá), Cần cài đặt (nhấn mạnh), Tắt (xám), Miễn phí, và Đề xuất.",
            ],
            "ko": [
                "서비스 탭(섹션 헤더, 설정 버튼, 구분선, 상태 배지, 검색창)이 이제 하드코딩된 파랑/보라/앰버 대신 활성 테마의 색상과 라이트/다크 모드를 따릅니다.",
                "상태 배지는 테마별 색상: 준비됨(녹색), 설정 필요(강조), 비활성(뮤트), 무료, 추천.",
            ],
            "zh-CN": [
                "服务选项卡（分组标题、设置按钮、分隔线、状态徽章、搜索框）现在继承当前主题的颜色与明暗模式，不再写死蓝/紫/琥珀色。",
                "状态徽章按主题配色：就绪（绿）、需设置（强调色）、已禁用（灰）、免费、推荐。",
            ],
            "zh-TW": [
                "服務分頁（群組標題、設定按鈕、分隔線、狀態徽章、搜尋框）現在繼承目前主題的顏色與明暗模式，不再寫死藍/紫/琥珀色。",
                "狀態徽章依主題配色：就緒（綠）、需設定（強調色）、已停用（灰）、免費、推薦。",
            ],
            "ja": [
                "サービスタブ（セクション見出し、設定ボタン、区切り線、ステータスバッジ、検索ボックス）が、固定の青/紫/琥珀ではなくアクティブなテーマの色とライト/ダークモードを継承するようになりました。",
                "ステータスバッジはテーマごとに配色: 準備完了(緑)、設定必要(アクセント)、無効(ミュート)、無料、おすすめ。",
            ],
            "sv": [
                "Tjänst-fliken (sektionsrubriker, Installera-knappar, avgränsare, statusmärken, sökfält) ärver nu det aktiva temats färger och ljus/mörkt-läge istället för hårdkodat blått, lila och bärnsten.",
                "Statusmärken färgkodas per tema: Klar (grön), Installation behövs (accent), Inaktiv (muted), Gratis och Rekommenderad.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.13",
        title={
            "en": "Live theme preview in Settings",
            "vi": "Xem trước giao diện trực tiếp trong Cài đặt",
            "ko": "설정에서 실시간 테마 미리보기",
            "zh-CN": "设置中实时预览界面主题",
            "zh-TW": "設定中即時預覽介面主題",
            "ja": "設定でのテーマのライブプレビュー",
            "sv": "Live-temaförhandsvisning i Inställningar",
        },
        bullets={
            "en": [
                "The settings window now updates instantly when you pick a theme in Preferences — no need to close and reopen to see the change. Press Apply to save it permanently.",
            ],
            "vi": [
                "Cửa sổ Cài đặt giờ đổi giao diện ngay lập tức khi bạn chọn theme trong Tùy chọn — không cần đóng và mở lại để thấy thay đổi. Bấm Apply để lưu vĩnh viễn.",
            ],
            "ko": [
                "환경 설정에서 테마를 선택하면 설정 창이 즉시 업데이트됩니다. 변경 사항을 보기 위해 닫았다 다시 열 필요가 없습니다. Apply를 눌러 영구 저장하세요.",
            ],
            "zh-CN": [
                "在偏好设置中选择主题时，设置窗口会立即更新 —— 无需关闭并重新打开即可看到更改。点击 Apply 永久保存。",
            ],
            "zh-TW": [
                "在偏好設定中選擇主題時，設定視窗會立即更新 —— 無需關閉並重新開啟即可看到變更。點擊 Apply 永久儲存。",
            ],
            "ja": [
                "環境設定でテーマを選ぶと設定ウィンドウが即座に更新されます。変更を確認するために閉じて開き直す必要はありません。Apply で永続保存できます。",
            ],
            "sv": [
                "Inställningsfönstret uppdateras omedelbart när du väljer ett tema i Inställningar — du behöver inte stänga och öppna igen för att se ändringen. Tryck på Apply för att spara permanent.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.12",
        title={
            "en": "Four new UI themes: Nintendo, Binance, Clay, Claude",
            "vi": "Bốn giao diện UI mới: Nintendo, Binance, Clay, Claude",
            "ko": "새 UI 테마 4종: 닌텐도, 바이낸스, Clay, 클로드",
            "zh-CN": "四个新界面主题：任天堂、币安、Clay、Claude",
            "zh-TW": "四個新介面主題：任天堂、幣安、Clay、Claude",
            "ja": "新しいUIテーマ4つ: ニンテンドー、バイナンス、Clay、Claude",
            "sv": "Fyra nya UI-teman: Nintendo, Binance, Clay, Claude",
        },
        bullets={
            "en": [
                "Added four more UI themes: Nintendo 2001 (retro console chrome), Binance (dark trading with yellow CTAs), Clay (warm claymation), and Claude (warm cream-coral editorial).",
                "The theme selector now offers seven choices: Vibrant Blocks, Ollama, Apple, Nintendo 2001, Binance, Clay, and Claude.",
            ],
            "vi": [
                "Thêm bốn giao diện UI nữa: Nintendo 2001 (console retro), Binance (giao diện trading tối với nút vàng), Clay (phong cách claymation ấm áp) và Claude (biên tập kem ấm với cam san hô).",
                "Bộ chọn giao diện giờ có bảy lựa chọn: Vibrant Blocks, Ollama, Apple, Nintendo 2001, Binance, Clay và Claude.",
            ],
            "ko": [
                "UI 테마 4개 추가: 닌텐도 2001(레트로 콘솔 크롬), 바이낸스(노란색 CTA가 있는 다크 트레이딩), Clay(따뜻한 클레이메이션), 클로드(따뜻한 크림-코랄 편집 스타일).",
                "테마 선택기에서 이제 7가지 선택 가능: Vibrant Blocks, Ollama, Apple, 닌텐도 2001, 바이낸스, Clay, 클로드.",
            ],
            "zh-CN": [
                "新增四个界面主题：任天堂 2001（复古主机镀铬）、币安（黄色 CTA 的深色交易风）、Clay（温馨黏土动画）、Claude（温馨奶油珊瑚编辑风）。",
                "主题选择器现提供七种选择：Vibrant Blocks、Ollama、Apple、任天堂 2001、币安、Clay 和 Claude。",
            ],
            "zh-TW": [
                "新增四個介面主題：任天堂 2001（復古主機鍍鉻）、幣安（黃色 CTA 的深色交易風）、Clay（溫馨黏土動畫）、Claude（溫馨奶油珊瑚編輯風）。",
                "主題選擇器現提供七種選擇：Vibrant Blocks、Ollama、Apple、任天堂 2001、幣安、Clay 和 Claude。",
            ],
            "ja": [
                "UIテーマを4つ追加: ニンテンドー 2001(レトロコンソールクローム)、バイナンス(黄色CTAのダークトレーディング)、Clay(暖かいクレイメーション)、Claude(暖かいクリームコーラルのエディトリアル)。",
                "テーマ選択は7つに: Vibrant Blocks、Ollama、Apple、ニンテンドー 2001、バイナンス、Clay、Claude。",
            ],
            "sv": [
                "Lade till fyra fler UI-teman: Nintendo 2001 (retro konsolkrom), Binance (mörk trading med gula CTA:er), Clay (varm claymation) och Claude (varm kräm-korall editoriell).",
                "Temaväljaren erbjuder nu sju val: Vibrant Blocks, Ollama, Apple, Nintendo 2001, Binance, Clay och Claude.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.11",
        title={
            "en": "New Apple UI theme option",
            "vi": "Thêm tùy chọn giao diện Apple",
            "ko": "새 Apple UI 테마 옵션",
            "zh-CN": "新增 Apple 界面主题选项",
            "zh-TW": "新增 Apple 介面主題選項",
            "ja": "新しい Apple UI テーマオプション",
            "sv": "Nytt Apple-tema UI-alternativ",
        },
        bullets={
            "en": [
                "Added a third UI theme: Apple (inspired by apple.com) — clean SF Pro feel with an Action Blue (#0066cc) accent and soft rounded cards.",
                "Choose between Vibrant Blocks, Ollama, and Apple in Preferences. All themes follow Anki's light/dark mode.",
            ],
            "vi": [
                "Thêm giao diện thứ ba: Apple (lấy cảm hứng từ apple.com) — phong cách SF Pro gọn gàng, điểm nhấn Action Blue (#0066cc) và card bo tròn mềm mại.",
                "Chọn giữa Vibrant Blocks, Ollama và Apple trong Tùy chọn. Mọi giao diện đều tự động theo chế độ sáng/tối của Anki.",
            ],
            "ko": [
                "세 번째 UI 테마 추가: Apple(apple.com에서 영감) — 깔끔한 SF Pro 느낌과 Action Blue(#0066cc) 포인트, 부드러운 둥근 카드.",
                "환경 설정에서 Vibrant Blocks, Ollama, Apple 중 선택할 수 있습니다. 모든 테마는 Anki의 라이트/다크 모드를 따릅니다.",
            ],
            "zh-CN": [
                "新增第三个界面主题：Apple（灵感来自 apple.com）—— 简洁的 SF Pro 风格，配以 Action Blue（#0066cc）强调色和柔和圆角卡片。",
                "可在偏好设置中选择 Vibrant Blocks、Ollama 和 Apple。所有主题都会跟随 Anki 的浅色/深色模式。",
            ],
            "zh-TW": [
                "新增第三個介面主題：Apple（靈感來自 apple.com）—— 簡潔的 SF Pro 風格，搭配 Action Blue（#0066cc）強調色與柔和圓角卡片。",
                "可在偏好設定中選擇 Vibrant Blocks、Ollama 和 Apple。所有主題都會跟隨 Anki 的淺色/深色模式。",
            ],
            "ja": [
                "3つ目のUIテーマを追加: Apple（apple.com から着想）— すっきりしたSF Pro風、Action Blue（#0066cc）のアクセントと柔らかな角丸カード。",
                "環境設定で Vibrant Blocks、Ollama、Apple から選択できます。すべてのテーマは Anki のライト/ダークモードに追従します。",
            ],
            "sv": [
                "Lade till ett tredje UI-tema: Apple (inspirerat av apple.com) — ren SF Pro-känsla med en Action Blue (#0066cc) accent och mjuka rundade kort.",
                "Välj mellan Vibrant Blocks, Ollama och Apple i Inställningar. Alla teman följer Ankis ljust/mörkt läge.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.10",
        title={
            "en": "New Ollama (minimal) UI theme option",
            "vi": "Thêm tùy chọn giao diện Ollama (tối giản)",
            "ko": "새 Ollama(미니멀) UI 테마 옵션",
            "zh-CN": "新增 Ollama（极简）界面主题选项",
            "zh-TW": "新增 Ollama（極簡）介面主題選項",
            "ja": "新しい Ollama（ミニマル）UI テーマオプション",
            "sv": "Ny Ollama-tema (minimal) UI-alternativ",
        },
        bullets={
            "en": [
                "Added an interface theme selector in Preferences: choose between the default Vibrant Blocks theme and a new Ollama theme (flat paper-white design with pill-shaped buttons, inspired by ollama.com).",
                "The Ollama theme follows Anki's light/dark mode automatically.",
            ],
            "vi": [
                "Thêm bộ chọn giao diện trong Tùy chọn: chọn giữa giao diện mặc định Vibrant Blocks và giao diện Ollama mới (nền trắng phẳng, nút hình viên thuốc, lấy cảm hứng từ ollama.com).",
                "Giao diện Ollama tự động theo chế độ sáng/tối của Anki.",
            ],
            "ko": [
                "환경 설정에 인터페이스 테마 선택기 추가: 기본 Vibrant Blocks 테마와 새로운 Ollama 테마(평면 흰색 디자인, 알약 모양 버튼, ollama.com에서 영감) 중에서 선택할 수 있습니다.",
                "Ollama 테마는 Anki의 라이트/다크 모드를 자동으로 따릅니다.",
            ],
            "zh-CN": [
                "在偏好设置中新增界面主题选择器：可在默认的 Vibrant Blocks 主题与全新的 Ollama 主题（扁平白底、药丸形按钮，灵感来自 ollama.com）之间选择。",
                "Ollama 主题会自动跟随 Anki 的浅色/深色模式。",
            ],
            "zh-TW": [
                "在偏好設定中新增介面主題選擇器：可在預設的 Vibrant Blocks 主題與全新的 Ollama 主題（扁平白底、藥丸形按鈕，靈感來自 ollama.com）之間選擇。",
                "Ollama 主題會自動跟隨 Anki 的淺色/深色模式。",
            ],
            "ja": [
                "環境設定にインターフェーステーマ選択を追加: デフォルトの Vibrant Blocks テーマと新しい Ollama テーマ（フラットな白背景、ピル型ボタン、ollama.com から着想）を選択できます。",
                "Ollama テーマは Anki のライト/ダークモードに自動追従します。",
            ],
            "sv": [
                "Lade till en temaväljare i Inställningar: välj mellan standardtemat Vibrant Blocks och ett nytt Ollama-tema (platt vit design med pillerformade knappar, inspirerat av ollama.com).",
                "Ollama-temat följer automatiskt Ankis ljust/mörkt läge.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.8.9",
        title={
            "en": "Local-only Usage dashboard and startup crash fix",
            "vi": "Bảng thống kê sử dụng cục bộ và sửa lỗi crash khi khởi động",
            "ko": "로컬 전용 사용량 대시보드 및 시작 충돌 수정",
            "zh-CN": "仅本地使用情况仪表盘与启动崩溃修复",
            "zh-TW": "僅本機使用情況儀表板與啟動崩潰修復",
            "ja": "ローカルのみの使用状況ダッシュボードと起動クラッシュの修正",
            "sv": "Lokal användningsinstrumentpanel och startkraschfix",
        },
        bullets={
            "en": [
                "New Usage tab in Settings: see how many audio files, notes, characters and realtime plays you have created — plus generation time, per-engine breakdown, monthly activity and recent sessions.",
                "Money saved estimate: the dashboard estimates how much you saved versus a paid TTS plan ($5/month for 250,000 characters).",
                "100% private: all usage stats are stored only on your computer (user_files/usage_log.json) and are never sent anywhere. No telemetry.",
                "Fixed startup crash on Anki 25.09+: replaced the removed profile_did_close hook with profile_will_close so the addon loads correctly.",
            ],
            "vi": [
                "Tab Usage mới trong Cài đặt: xem bạn đã tạo bao nhiêu tệp âm thanh, ghi chú, ký tự và lượt phát realtime — kèm thời gian tạo, phân theo engine, hoạt động theo tháng và phiên gần đây.",
                "Ước tính tiền đã tiết kiệm: bảng điều khiển ước tính số tiền bạn tiết kiệm so với gói TTS trả phí ($5/tháng cho 250.000 ký tự).",
                "100% riêng tư: mọi thống kê chỉ lưu trên máy bạn (user_files/usage_log.json) và không gửi đi bất cứ đâu. Không telemetry.",
                "Sửa lỗi crash khi khởi động trên Anki 25.09+: thay hook profile_did_close đã bị loại bỏ bằng profile_will_close để addon tải chính xác.",
            ],
            "ko": [
                "설정에 새 사용량 탭: 생성한 오디오 파일, 노트, 문자, 실시간 재생 횟수와 생성 시간, 엔진별 분류, 월별 활동, 최근 세션을 확인할 수 있습니다.",
                "절약 금액 추정: 유료 TTS 요금제($5/월, 250,000자) 대비 절약한 금액을 추정합니다.",
                "100% 프라이빗: 모든 사용 통계는 컴퓨터에만 저장되며(user_files/usage_log.json) 어디로도 전송되지 않습니다. 텔레메트리 없음.",
                "Anki 25.09+에서의 시작 충돌 수정: 제거된 profile_did_close 훅을 profile_will_close로 교체하여 애드온이 올바르게 로드됩니다.",
            ],
            "zh-CN": [
                "设置中新增使用情况选项卡：查看已生成的音频文件数、笔记数、字符数和实时播放次数——以及生成时间、按引擎分类、每月活动和最近会话。",
                "节省金额估算：仪表盘会估算您相对于付费 TTS 套餐（每月 5 美元/250,000 字符）节省的金额。",
                "100% 隐私：所有使用统计仅存储在您的计算机上（user_files/usage_log.json），绝不会发送到任何地方。无遥测。",
                "修复 Anki 25.09+ 上的启动崩溃：将已移除的 profile_did_close 挂钩替换为 profile_will_close，确保插件正确加载。",
            ],
            "zh-TW": [
                "設定中新增使用情況索引標籤：查看已產生的音訊檔數、筆記數、字元數和即時播放次數——以及產生時間、依引擎分類、每月活動和最近工作階段。",
                "節省金額估算：儀表板會估算您相對於付費 TTS 方案（每月 5 美元/250,000 字元）節省的金額。",
                "100% 隱私：所有使用統計僅儲存在您的電腦上（user_files/usage_log.json），絕不會傳送到任何地方。無遙測。",
                "修復 Anki 25.09+ 上的啟動崩潰：將已移除的 profile_did_close 掛鉤替換為 profile_will_close，確保外掛正確載入。",
            ],
            "ja": [
                "設定に新しい使用状況タブ: 作成した音声ファイル数、ノート数、文字数、リアルタイム再生回数に加え、生成時間、エンジン別の内訳、月ごとのアクティビティ、最近のセッションを確認できます。",
                "節約額の見積もり: 有料TTSプラン（月額5ドル/250,000文字）と比較した節約額を推定します。",
                "100%プライベート: すべての使用統計はお使いのコンピューターにのみ保存され（user_files/usage_log.json）、どこにも送信されません。テレメトリーはありません。",
                "Anki 25.09+ での起動クラッシュを修正: 削除された profile_did_close フックを profile_will_close に置き換え、アドオンが正しく読み込まれるようにしました。",
            ],
            "sv": [
                "Ny flik Användning i Inställningar: se hur många ljudfiler, anteckningar, tecken och realtidsspelningar du har skapat — plus genereringstid, uppdelning per motor, månatlig aktivitet och senaste sessioner.",
                "Besparingsuppskattning: instrumentpanelen uppskattar hur mycket du sparat jämfört med en betald TTS-plan ($5/månad för 250 000 tecken).",
                "100% privat: alla användningsstatistik lagras bara på din dator (user_files/usage_log.json) och skickas aldrig någonstans. Ingen telemetri.",
                "Fixade startkrasch på Anki 25.09+: ersatte den borttagna profile_did_close-kroken med profile_will_close så att tillägget laddas korrekt.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.7.5",
        title={
            "en": "macOS RAM and stability fixes, unsaved preset audio preview support",
            "vi": "Khắc phục lỗi RAM và crash trên macOS, hỗ trợ nghe thử âm thanh khi chưa lưu preset",
            "ko": "macOS RAM 및 안정성 수정, 미저장 프리셋 오디오 미리보기 지원",
            "zh-CN": "macOS 内存与稳定性修复，支持未保存预设的音频预览",
            "zh-TW": "macOS 記憶體與穩定性修復，支援未儲存預設的音訊預覽",
            "ja": "macOSのメモリおよび安定性の修正、未保存プリセットの音声プレビュー対応",
            "sv": "macOS-minnes- och stabilitetsfixar, stöd för förhandsgranskning av osparade förinställningar",
        },
        bullets={
            "en": [
                "Fixed macOS RAM overload & crashes: Implemented RAM-aware concurrency limits for neural process pools, bounded realtime playback timeout (20s), reused EdgeTTS background event loop, and added semaphore gating for macOS `say` subprocesses.",
                "Platform guards: Prevented Windows-only Python installers (Kokoro/MMS) from downloading on macOS/Linux with clear warning dialogs.",
                "Unsaved preset preview: Enabled instant audio preview using current in-memory UI options without requiring a saved preset name or existing mapping rules.",
            ],
            "vi": [
                "Sửa lỗi tràn RAM & crash trên macOS: Giới hạn số tiến trình đồng thời theo dung lượng RAM khả dụng (Piper, Kokoro, MMS, Supertonic), thêm timeout 20s cho realtime playback, tái sử dụng event loop EdgeTTS và giới hạn subprocess `say`.",
                "Cảnh báo nền tảng: Bổ sung guard phát hiện hệ điều hành, thông báo rõ ràng trên macOS/Linux khi cố cài đặt engine Windows-only (Kokoro/MMS).",
                "Nghe thử chưa cần lưu: Hỗ trợ nghe thử âm thanh trực tiếp từ các tuỳ chọn đang chọn trên UI ngay cả khi chưa lưu Preset hoặc chưa có Mapping Rules.",
            ],
            "ko": [
                "macOS RAM 과부하 및 크래시 수정: 신경망 프로세스 풀에 RAM 인지 동시성 제한 구현, 실시간 재생 제한 시간(20초) 설정, EdgeTTS 백그라운드 이벤트 루프 재사용 및 macOS `say` 서브프로세스 제한 적용.",
                "플랫폼 가드: macOS/Linux에서 Windows 전용 Python 설치 프로그램(Kokoro/MMS) 다운로드를 방지하고 명확한 경고 대화상자 표시.",
                "미저장 프리셋 미리보기: 저장된 프리셋 이름이나 기존 매핑 규칙 없이도 현재 UI 설정으로 즉시 오디오 미리보기 지원.",
            ],
            "zh-CN": [
                "修复 macOS 内存过载与崩溃：为神经引擎进程池增加内存感知并发限制，设置实时播放超时（20秒），复用 EdgeTTS 后台事件循环，并限制 macOS `say` 子进程并发。",
                "平台保护：在 macOS/Linux 上阻止下载 Windows 专用 Python 安装程序（Kokoro/MMS），并弹出清晰警告。",
                "未保存预设预览：支持直接根据当前 UI 选项进行实时音频预览，无需事先保存预设名称或配置映射规则。",
            ],
            "zh-TW": [
                "修復 macOS 記憶體過載與崩潰：為神經引擎處理程序池增加記憶體感知並發限制，設定即時播放超時（20秒），複用 EdgeTTS 後台事件循環，並限制 macOS `say` 子處理程序並發。",
                "平台保護：在 macOS/Linux 上阻止下載 Windows 專用 Python 安裝程式（Kokoro/MMS），並彈出清晰警告。",
                "未儲存預設預覽：支援直接根據當前 UI 選項進行即時音訊預覽，無需事先儲存預設名稱或設定對應規則。",
            ],
            "ja": [
                "macOSのメモリ過負荷とクラッシュの修正：ニューラルエンジンのプロセスプールにメモリ認識並行制限を導入、リアルタイム再生タイムアウト（20秒）を設定、EdgeTTSバックグラウンドイベントループを再利用、macOS `say`サブプロセスの並行数を制限。",
                "プラットフォームガード：macOS/LinuxでWindows専用のPythonインストーラー（Kokoro/MMS）のダウンロードをブロックし、明確な警告を表示。",
                "未保存プリセットのプレビュー：保存されたプリセット名やマッピングルールがなくても、現在のUI設定で即座に音声プレビューが可能に。",
            ],
            "sv": [
                "Fixat macOS-minnesöverbelastning och krascher: Implementerade minnesmedvetna konkurrensbegränsningar för neurala processpooler, tidsgräns för realtidsuppspelning (20s), återanvändning av EdgeTTS händelseslinga och semaforspärr för macOS `say`-underprocesser.",
                "Plattformsspärrar: Förhindrade nedladdning av Windows-exklusiva Python-installerare (Kokoro/MMS) på macOS/Linux med tydliga varningsdialoger.",
                "Förhandsgranskning av osparade förinställningar: Aktiverade omedelbar förhandsgranskning av ljud med aktuella UI-inställningar utan krav på sparad förinställning eller befintliga regler.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.7.4",

        title={
            "en": "Batch mode optimization for small runs, refactored service management, and UI improvements",
            "vi": "Tối ưu hóa chế độ lô nhỏ, tái cấu trúc quản lý dịch vụ và cải thiện giao diện",
            "ko": "소규모 배치 모드 최적화, 서비스 관리 리팩토링 및 UI 개선",
            "zh-CN": "小批量模式优化、服务管理重构及界面改进",
            "zh-TW": "小批次模式優化、服務管理重構及介面改進",
            "ja": "小規模バッチの最適化、サービス管理のリファクタリング、UI改善",
            "sv": "Optimerat batchläge för små körningar, refaktorerad tjänstehantering och UI-förbättringar",
        },
        bullets={
            "en": [
                "Optimized batch mode: Skip upfront voice pre-loading for batches under 1,000 notes, speeding up batch startup for small sets.",
                "Refactored service management: Merged service management component and removed legacy service component and unused code files.",
                "Voice selection preview: Automatically update sample text in voice selection widget when batch configuration or selected voice changes.",
                "Improved code quality: Cleaned up bare except blocks and unused functions across all service drivers for better reliability.",
                "Workflow UI adjustments: Removed unused autorun mode and improved button state handling in workflow dialog.",
            ],
            "vi": [
                "Tối ưu hóa chế độ lô (batch): Bỏ qua việc tải trước danh sách giọng nói cho các lô dưới 1.000 ghi chú, giúp tăng tốc độ bắt đầu cho lô nhỏ.",
                "Tái cấu trúc quản lý dịch vụ: Hợp nhất giao diện quản lý dịch vụ, loại bỏ thành phần cũ và các tệp mã nguồn không sử dụng.",
                "Xem trước lựa chọn giọng nói: Tự động cập nhật văn bản mẫu trong cửa sổ chọn giọng khi cấu hình lô hoặc giọng nói thay đổi.",
                "Cải thiện chất lượng mã: Dọn dẹp các khối ngoại lệ không rõ ràng (bare except) và các hàm không dùng đến trong các trình điều khiển dịch vụ.",
                "Điều chỉnh giao diện quy trình làm việc (workflow): Loại bỏ chế độ tự động chạy (autorun) không sử dụng và cải thiện trạng thái nút bấm.",
            ],
            "ko": [
                "배치 모드 최적화: 1,000개 미만의 배치에 대해 음성 목록 사전 로드를 건너뛰어 소규모 배치의 시작 속도를 향상했습니다.",
                "서비스 관리 리팩토링: 서비스 관리 컴포넌트를 병합하고 기존 레거시 컴포넌트와 미사용 코드 파일을 제거했습니다.",
                "음성 선택 미리보기: 배치 구성 또는 선택한 음성이 변경될 때 음성 선택 위젯의 샘플 텍스트를 자동으로 업데이트합니다.",
                "코드 품질 개선: 안정성 향상을 위해 모든 서비스 드라이버에서 불완전한 예외 처리(bare except)와 미사용 함수를 정리했습니다.",
                "워크플로 UI 조정: 미사용 자동 실행(autorun) 모드를 제거하고 버튼 상태 처리를 개선했습니다.",
            ],
            "zh-CN": [
                "优化批量模式：针对 1,000 条以下的批量操作跳过前置语音预加载，加快小批量的启动速度。",
                "重构服务管理：合并服务管理组件，移除旧版服务组件及未使用的代码文件。",
                "语音选择预览：当批量配置或所选语音发生变化时，自动更新语音选择控件中的示例文本。",
                "改善代码质量：清理所有服务驱动程序中不规范的异常捕获（bare except）和未使用函数，提升稳定性。",
                "工作流界面调整：移除未使用的工作流自动运行（autorun）模式，优化按钮状态处理。",
            ],
            "zh-TW": [
                "優化批次模式：針對 1,000 條以下的批次操作跳過前置語音預載，加快小批次的啟動速度。",
                "重構服務管理：合併服務管理元件，移除舊版服務元件及未使用的程式碼檔案。",
                "語音選擇預覽：當批次設定或所選語音發生變化時，自動更新語音選擇控制項中的範例文字。",
                "改善程式碼品質：清理所有服務驅動程式中不規範的異常擷取（bare except）和未使用函式，提升穩定性。",
                "工作流介面調整：移除未使用的工作流自動執行（autorun）模式，優化按鈕狀態處理。",
            ],
            "ja": [
                "バッチモードの最適化：1,000件未満のバッチ処理において音声リストの事前ロードをスキップし、小規模バッチの起動を高速化。",
                "サービス管理のリファクタリング：サービス管理コンポーネントを統合し、レガシーコンポーネントおよび未使用のコードファイルを削除。",
                "音声選択プレビュー：バッチ設定や選択音声の変更時に、音声選択ウィジェットのサンプルテキストを自動更新。",
                "コード品質の向上：安定性向上のため、すべてのサービスドライバーで裸の例外処理（bare except）および未使用の関数をクリーンアップ。",
                "ワークフローUIの調整：未使用の自動実行（autorun）モードの削除と、ボタンの状態制御の改善。",
            ],
            "sv": [
                "Optimerat batchläge: Hoppa över förhandsladdning av röstlista för batcher under 1 000 anteckningar, vilket snabvar upp batchstart för små set.",
                "Refaktorerat tjänstehantering: Slog samman gränssnittet för tjänstehantering och tog bort föråldrade komponenter samt oanvända filer.",
                "Förhandsvisning av röstval: Uppdatera automatiskt exempeltext i röstvalswidgeten när batchkonfiguration eller vald röst ändras.",
                "Förbättrad kodkvalitet: Rensade upp osäkra undantagsblock (bare except) och oanvända funktioner i alla tjänstedrivrutiner för bättre stabilitet.",
                "Arbetsflödesjusteringar: Tog bort oanvänt autokörningsläge (autorun) och förbättrade knappstatusar i arbetsflödesdialogen.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.7.3",
        title={
            "en": "Critical bug fixes: Kokoro uninstall kills Anki, semaphore deadlock, silent error suppression",
            "vi": "Sửa lỗi nghiêm trọng: gỡ Kokoro giết Anki, deadlock semaphore, nuốt lỗi im lặng",
            "ko": "심각한 버그 수정: Kokoro 제거 시 Anki 종료, 세마포어 데드락, 무음 오류 억제",
            "zh-CN": "关键错误修复：Kokoro卸载杀死Anki、信号量死锁、静默错误抑制",
            "zh-TW": "關鍵錯誤修復：Kokoro解除安裝殺死Anki、信號量死鎖、靜默錯誤抑制",
            "ja": "重大バグ修正：KokoroアンインストールによるAnki強制終了、セマフォデッドロック、サイレントエラー抑止",
            "sv": "Kritiska buggfixar: Kokoro-avinstallation dödar Anki, semaforlåsning, tyst felsuppression",
        },
        bullets={
            "en": [
                "Fixed Kokoro uninstall killing Anki itself (taskkill /F /IM python.exe /T replaced with PowerShell path-filtered kill).",
                "Fixed semaphore deadlock in SherpaProcessPool (threading.Semaphore replaced with DynamicSemaphore supporting runtime max adjustment).",
                "Fixed silent error suppression: 7 except: pass sites in Kokoro manager now log warnings.",
                "Fixed bare except: in MMS safe_terminate, macOS safe_terminate, and system_utils CPU detection.",
                "Added fix plan for remaining 11 issues in AI_Documents/Plan.md.",
            ],
            "vi": [
                "Sửa lỗi gỡ Kokoro giết chết Anki (thay taskkill /F /IM python.exe /T bằng PowerShell lọc đường dẫn).",
                "Sửa lỗi deadlock semaphore trong SherpaProcessPool (thay threading.Semaphore bằng DynamicSemaphore hỗ trợ điều chỉnh max runtime).",
                "Sửa lỗi im lặng nuốt lỗi: 7 chỗ except: pass trong Kokoro manager giờ ghi log warning.",
                "Sửa except: bare trong MMS safe_terminate, macOS safe_terminate và system_utils CPU detection.",
                "Thêm kế hoạch sửa cho 11 vấn đề còn lại trong AI_Documents/Plan.md.",
            ],
            "ko": [
                "Kokoro 제거 시 Anki 자체를 종료하던 버그 수정 (taskkill /F /IM python.exe /T를 PowerShell 경로 필터로 대체).",
                "SherpaProcessPool의 세마포어 데드락 수정 (threading.Semaphore를 런타임 최대값 조정을 지원하는 DynamicSemaphore로 대체).",
                "무음 오류 억제 수정: Kokoro 관리자의 7개 except: pass 위치가 이제 경고를 로깅합니다.",
                "MMS safe_terminate, macOS safe_terminate 및 system_utils CPU 감지의 bare except: 수정.",
                "남은 11개 문제에 대한 수정 계획을 AI_Documents/Plan.md에 추가.",
            ],
            "zh-CN": [
                "修复了 Kokoro 卸载会杀死 Anki 本身的问题（将 taskkill /F /IM python.exe /T 替换为 PowerShell 路径过滤）。",
                "修复了 SherpaProcessPool 中的信号量死锁（将 threading.Semaphore 替换为支持运行时最大并发调整的 DynamicSemaphore）。",
                "修复了静默错误抑制：Kokoro 管理器中的 7 个 except: pass 位置现在记录警告日志。",
                "修复了 MMS safe_terminate、macOS safe_terminate 和 system_utils CPU 检测中的裸 except:。",
                "将剩余 11 个问题的修复计划添加到 AI_Documents/Plan.md。",
            ],
            "zh-TW": [
                "修復了 Kokoro 解除安裝會殺死 Anki 本身的問題（將 taskkill /F /IM python.exe /T 替換為 PowerShell 路徑過濾）。",
                "修復了 SherpaProcessPool 中的信號量死鎖（將 threading.Semaphore 替換為支援執行時最大調整的 DynamicSemaphore）。",
                "修復了靜默錯誤抑制：Kokoro 管理器中的 7 個 except: pass 現在記錄警告日誌。",
                "修復了 MMS safe_terminate、macOS safe_terminate 和 system_utils CPU 檢測中的裸 except:。",
                "將剩餘 11 個問題的修復計劃添加到 AI_Documents/Plan.md。",
            ],
            "ja": [
                "Kokoro アンインストール時に Anki 自体を強制終了していた問題を修正（taskkill /F /IM python.exe /T を PowerShell のパスフィルターに置き換え）。",
                "SherpaProcessPool のセマフォデッドロックを修正（threading.Semaphore を実行時に最大値を調整できる DynamicSemaphore に置き換え）。",
                "サイレントエラー抑止を修正：Kokoro マネージャーの 7 箇所の except: pass が警告をログ出力するように。",
                "MMS safe_terminate、macOS safe_terminate、system_utils CPU 検出の裸の except: を修正。",
                "残りの 11 の問題の修正計画を AI_Documents/Plan.md に追加。",
            ],
            "sv": [
                "Fixade att Kokoro-avinstallation dödade Anki själv (taskkill /F /IM python.exe /T ersatt med PowerShell-sökvägsfiltrering).",
                "Fixade semaforlåsning i SherpaProcessPool (threading.Semaphore ersatt med DynamicSemaphore som stöder runtime max-justering).",
                "Fixade tyst felsuppression: 7 except: pass-platser i Kokoro-hanteraren loggar nu varningar.",
                "Fixade bar except: i MMS safe_terminate, macOS safe_terminate och system_utils CPU-detektering.",
                "Lade till fixplan för återstående 11 problem i AI_Documents/Plan.md.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.7.2",
        title={
            "en": "Batch preview loading, EdgeTTS timeout separation, and backup guard",
            "vi": "Tải batch preview, tách timeout EdgeTTS, và backup guard",
            "ko": "배치 미리보기 로딩, EdgeTTS 타임아웃 분리, 백업 가드",
            "zh-CN": "批量预览加载、EdgeTTS超时分离和备份守卫",
            "zh-TW": "批量預覽載入、EdgeTTS超時分離和備份守衛",
            "ja": "バッチプレビュー読み込み、EdgeTTS タイムアウト分離、バックアップガード",
            "sv": "Batch-förhandsvisning laddning, EdgeTTS timeout-separation och backup-skydd",
        },
        bullets={
            "en": [
                "Fixed batch preview showing only 1 note per page during preview (must_continue=False causing break after first note).",
                "Fixed batch preview dataChanged range using widened loaded_note_ids instead of exact page rows.",
                "Changed batch preview to load all pages sequentially on dialog open instead of on scroll.",
                "Generate button now disabled until all notes fully loaded; re-disabled on settings change.",
                "Status label shows 'Loading X of Y notes' during preview page loading.",
                "Separated EdgeTTS TimeoutError from connectivity errors; timeouts no longer trigger 60s global backoff.",
                "Increased EdgeTTS per-request timeout from 30s to 180s for Vietnamese/diacritic text.",
                "Increased EdgeTTS retry backoff 3s->5s and connectivity backoff 15s->60s; added jitter.",
                "Connectivity failures in EdgeTTS now retry instead of returning immediately.",
                "Added backup_guard module to suppress Anki's backup dialog and periodic backup timer.",
                "Moved undo entry inside each apply chunk instead of one undo for the whole chain.",
                "Optimized get_all_fields_from_notes to chunk SQL queries (500 per batch).",
                "Updated offline TTS engine default workers from 1 to CPU-count-based.",
                "Show total note count in progress bar during deduped generation.",
            ],
            "vi": [
                "Sửa lỗi batch preview chỉ hiển thị 1 note mỗi trang do must_continue=False.",
                "Sửa lỗi dataChanged dùng loaded_note_ids bị mở rộng thay vì hàng chính xác.",
                "Đổi batch preview sang tải tuần tự tất cả trang khi mở hộp thoại.",
                "Nút Generate bị vô hiệu hóa đến khi tất cả notes được tải xong.",
                "Nhãn trạng thái hiển thị 'Đang tải X của Y notes' khi đang tải.",
                "Tách TimeoutError khỏi lỗi kết nối EdgeTTS; timeout không còn kích hoạt backoff 60s.",
                "Tăng timeout EdgeTTS từ 30s lên 180s cho text tiếng Việt có dấu.",
                "Tăng retry backoff 3s->5s và connectivity backoff 15s->60s; thêm jitter.",
                "Lỗi kết nối EdgeTTS được retry thay vì trả về ngay.",
                "Thêm module backup_guard để chặn hộp thoại backup và timer định kỳ.",
                "Di chuyển undo entry vào từng chunk apply.",
                "Tối ưu get_all_fields_from_notes bằng chunk SQL (500 note/batch).",
                "Cập nhật worker mặc định cho engine TTS ngoại tuyến dựa trên số CPU.",
                "Hiển thị tổng số notes trong progress bar khi generation có dedup.",
            ],
            "ko": [
                "must_continue=False로 인해 미리보기 페이지당 1개 노트만 표시되던 배치 미리보기 버그 수정.",
                "dataChanged 범위가 정확한 페이지 행 대신 확장된 loaded_note_ids를 사용하던 문제 수정.",
                "대화상자 열릴 때 스크롤이 아닌 모든 페이지를 순차적으로 로드하도록 변경.",
                "모든 노트가 로드될 때까지 생성 버튼 비활성화, 설정 변경 시 다시 비활성화.",
                "상태 레이블에 'X/Y 노트 로딩 중' 표시.",
                "EdgeTTS TimeoutError를 연결 오류와 분리, 타임아웃이 더 이상 60s 백오프 트리거하지 않음.",
                "EdgeTTS 요청 타임아웃 30s→180s로 증가 (베트남어/발음 구별 부호).",
                "재시도 백오프 3s→5s, 연결 백오프 15s→60s 증가, 지터 추가.",
                "EdgeTTS 연결 실패 시 즉시 반환 대신 재시도.",
                "Anki 백업 대화상자와 주기적 백업 타이머를 억제하는 backup_guard 모듈 추가.",
                "전체 체인 하나의 실행 취소 대신 각 청크 내부로 실행 취소 이동.",
                "get_all_fields_from_notes SQL 청크(배치당 500개)로 최적화.",
                "오프라인 TTS 엔진 기본 작업자 1→CPU 수 기반으로 업데이트.",
                "중복 제거 생성 중 진행률 표시줄에 총 노트 수 표시.",
            ],
            "zh-CN": [
                "修复了预览期间每页仅显示1条笔记的批量预览错误（must_continue=False导致第一条后中断）。",
                "修复了dataChanged范围使用扩展的loaded_note_ids而非精确页面行的问题。",
                "批量预览在对话框打开时改为顺序加载所有页面，而非滚动时加载。",
                "生成按钮在所有笔记完全加载前保持禁用，设置更改后重新禁用。",
                "状态标签在预览加载期间显示'正在加载 X/Y 条笔记'。",
                "将EdgeTTS TimeoutError与连接错误分离；超时不再触发60秒全局退避。",
                "EdgeTTS每次请求超时从30秒增加到180秒（越南语/变音符号文本）。",
                "重试退避从3秒增加到5秒，连接退避从15秒增加到60秒；添加抖动。",
                "EdgeTTS连接失败现在会重试而非立即返回。",
                "添加backup_guard模块以抑制Anki的备份对话框和定期备份计时器。",
                "将撤销条目移入每个应用块内，而非整个链使用一个撤销条目。",
                "优化get_all_fields_from_notes为SQL分块查询（每批500条）。",
                "离线TTS引擎的默认工作线程从1更新为基于CPU数量。",
                "在去重生成期间，进度条显示笔记总数。",
            ],
            "zh-TW": [
                "修復了預覽期間每頁僅顯示1條筆記的批量預覽錯誤。",
                "修復了dataChanged範圍使用擴展的loaded_note_ids而非精確頁面行的問題。",
                "批量預覽在對話框開啟時改為順序載入所有頁面，而非滾動時載入。",
                "產生按鈕在所有筆記完全載入前保持禁用，設定變更後重新禁用。",
                "狀態標籤在預覽載入期間顯示'正在載入 X/Y 條筆記'。",
                "將EdgeTTS TimeoutError與連線錯誤分離；逾時不再觸發60秒全域退避。",
                "EdgeTTS每次請求逾時從30秒增加到180秒。",
                "新增backup_guard模組以抑制Anki的備份對話框和定期備份計時器。",
                "將復原條目移入每個應用區塊內。",
            ],
            "ja": [
                "プレビュー中に1ページに1ノートしか表示されなかったバッチプレビューのバグを修正。",
                "dataChanged範囲が拡張されたloaded_note_idsを使用していた問題を修正。",
                "ダイアログを開いたときにスクロールではなく全ページを順次読み込むように変更。",
                "すべてのノートが読み込まれるまで生成ボタンを無効にし、設定変更時に再び無効化。",
                "ステータスラベルに'X/Y ノートを読み込み中'と表示。",
                "EdgeTTS TimeoutErrorを接続エラーから分離。タイムアウトが60秒のグローバルバックオフをトリガーしない。",
                "EdgeTTSのリクエストタイムアウトを30秒から180秒に増加。",
                "backup_guardモジュールを追加してAnkiのバックアップダイアログと定期バックアップタイマーを抑制。",
                "各適用チャンク内に元に戻すエントリを移動。",
            ],
            "sv": [
                "Fixade batch-preview som endast visade 1 anteckning per sida under förhandsvisning.",
                "Fixade dataChanged-intervall som använde utökade loaded_note_ids istället för exakta sidrader.",
                "Batch-preview laddar nu alla sidor sekventiellt när dialogrutan öppnas istället för vid scrollning.",
                "Generera-knappen inaktiveras tills alla anteckningar har laddats; återinaktiveras vid inställningsändring.",
                "Statusetiketten visar 'Laddar X av Y anteckningar' under förhandsvisning.",
                "Separerade EdgeTTS TimeoutError från anslutningsfel; timeout utlöser inte längre 60s global backoff.",
                "EdgeTTS timeout per förfrågan ökad från 30s till 180s för vietnamesisk/diakritisk text.",
                "Lade till backup_guard-modul för att dämpa Ankis backup-dialog och periodisk backup-timer.",
                "Flyttade ångra-post inuti varje appliceringsbit istället för en ångra-post för hela kedjan.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="26.7.1",
        title={
            "en": "Anki addon update",
            "vi": "Cập nhật addon Anki",
            "ko": "Anki 애드온 업데이트",
            "zh-CN": "Anki 插件更新",
            "zh-TW": "Anki 外掛更新",
            "ja": "Anki アドオン更新",
            "sv": "Anki-tilläggsuppdatering",
        },
        bullets={
            "en": [
                "Updated addon versioning to 26.7.1 using the AMD-style release format: year.month.release, so 26.7.1 means the first release in July 2026.",
                "Added Anki collection path handling so DB access follows the active profile path.",
                "Added note-loading helpers and lazy note list scaffolding for smoother large-note handling.",
                "Verified the packaged addon includes the new DB helper and related modules in the built archive.",
            ],
            "vi": [
                "Cập nhật phiên bản addon lên 26.7.1 theo định dạng phát hành kiểu AMD: năm.tháng.bản-phát-hành, nên 26.7.1 là bản phát hành đầu tiên vào tháng 7 năm 2026.",
                "Thêm xử lý đường dẫn collection của Anki để truy cập cơ sở dữ liệu theo đúng profile đang hoạt động.",
                "Thêm helper tải note và khung danh sách note lười để xử lý số lượng note lớn mượt hơn.",
                "Đã xác minh gói addon đã đóng gồm helper DB mới và các module liên quan trong file .ankiaddon đã build.",
            ],
            "ko": [
                "AMD 스타일 릴리스 형식인 연도.월.배포번호에 따라 애드온 버전을 26.7.1로 업데이트했습니다. 따라서 26.7.1은 2026년 7월의 첫 번째 릴리스입니다.",
                "활성 프로필 경로를 따라 DB 접근이 이루어지도록 Anki collection 경로 처리를 추가했습니다.",
                "대량 노트 처리에 더 부드럽게 대응하도록 노트 로딩 헬퍼와 지연 로딩 리스트 구조를 추가했습니다.",
                "빌드된 .ankiaddon 패키지에 새 DB 헬퍼와 관련 모듈이 포함되도록 확인했습니다.",
            ],
            "zh-CN": [
                "按照 AMD 风格的版本格式更新插件版本为 26.7.1：年.月.发布序号，因此 26.7.1 表示 2026 年 7 月的第 1 个版本。",
                "新增 Anki collection 路径处理，让数据库访问跟随当前活跃配置文件路径。",
                "新增笔记加载辅助逻辑与懒加载笔记列表骨架，以更顺畅地处理大量笔记。",
                "已确认生成的 .ankiaddon 包含新的 DB helper 及相关模块。",
            ],
            "zh-TW": [
                "依照 AMD 風格的版本格式更新外掛版本為 26.7.1：年.月.發布序號，因此 26.7.1 表示 2026 年 7 月的第 1 個版本。",
                "新增 Anki collection 路徑處理，讓資料庫存取跟隨目前使用中的設定檔路徑。",
                "新增筆記載入輔助邏輯與延遲載入筆記清單骨架，以更順暢處理大量筆記。",
                "已確認產生的 .ankiaddon 套件包含新的 DB helper 與相關模組。",
            ],
            "ja": [
                "AMD 形式のリリース規則に合わせて、アドオンのバージョンを 26.7.1 に更新しました。年.月.リリース番号の形式で、26.7.1 は 2026 年 7 月の第 1 リリースを意味します。",
                "Anki の collection パスを基準にして、現在のアクティブプロファイルに合わせて DB へアクセスする処理を追加しました。",
                "大量ノートをより滑らかに扱えるよう、ノート読み込みヘルパーと遅延読み込みリストの土台を追加しました。",
                "生成した .ankiaddon パッケージに、新しい DB helper と関連モジュールが含まれることを確認しました。",
            ],
            "sv": [
                "Uppdaterade tilläggsversionen till 26.7.1 enligt AMD-stilens releaseformat: år.månad.release, så betyder 26.7.1 den första releasen i juli 2026.",
                "Lade till hantering av Anki collection-sökväg så att databasanvändning följer den aktiva profilen.",
                "Lade till hjälpfunktioner för att ladda anteckningar och en lat liststruktur för smidigare hantering av stora anteckningsmängder.",
                "Verifierade att den packade .ankiaddon-filen innehåller den nya DB-hjälparen och de relaterade modulerna.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.4",
        title={
            "en": "Core refactor and sync",
            "vi": "Tái cấu trúc module lõi và đồng bộ",
            "ko": "핵심 모듈 리팩터링 및 동기화",
            "zh-CN": "核心模块重构与同步",
            "zh-TW": "核心模組重構與同步",
            "ja": "コアモジュールのリファクタリングと同期",
            "sv": "Kärnmodul refaktorering och synkronisering",
        },
        bullets={
            "en": [
                "Refactored superfreetts.py God Class into dedicated modules for better separation of concerns.",
                "Added Supertonic TTS support and worker fixes.",
                "Fixed UI workflow issues and resolved NameError in batch_orchestrator.py.",
                "Added automated test suite and GitHub Actions CI.",
                "Synced addon code and dependencies.",
            ],
            "vi": [
                "Tái cấu trúc superfreetts.py God Class thành các module riêng để phân tách chức năng tốt hơn.",
                "Hỗ trợ Supertonic TTS và sửa worker.",
                "Sửa lỗi UI workflow và NameError trong batch_orchestrator.py.",
                "Thêm bộ test tự động và GitHub Actions CI.",
                "Đồng bộ hóa mã nguồn và các dependency của addon.",
            ],
            "ko": [
                "관심사 분리를 개선하기 위해 superfreetts.py God Class를 전용 모듈로 리팩터링했습니다.",
                "Supertonic TTS 지원 및 worker 수정을 추가했습니다.",
                "UI 워크플로 문제를 수정하고 batch_orchestrator.py의 NameError를 해결했습니다.",
                "자동화된 테스트 스위트와 GitHub Actions CI를 추가했습니다.",
                "애드온 코드와 종속성을 동기화했습니다.",
            ],
            "zh-CN": [
                "重构了 superfreetts.py God Class 为专用模块，以实现更好的关注点分离。",
                "添加了 Supertonic TTS 支持和 worker 修复。",
                "修复了 UI workflow 问题，并解决了 batch_orchestrator.py 中的 NameError。",
                "添加了自动化测试套件和 GitHub Actions CI。",
                "同步了插件代码和依赖项。",
            ],
            "zh-TW": [
                "重構了 superfreetts.py God Class 為專用模組，以實現更好的關注點分離。",
                "新增了 Supertonic TTS 支援和 worker 修復。",
                "修復了 UI workflow 問題，並解決了 batch_orchestrator.py 中的 NameError。",
                "新增了自動化測試套件和 GitHub Actions CI。",
                "同步了插件程式碼和相依性。",
            ],
            "ja": [
                "関心の分離と保守性を向上させるため、`superfreetts.py` の God Class を専用モジュールへリファクタリングしました。",
                "Supertonic TTS のサポートを追加し、ワーカー関連の問題を修正しました。",
                "UI ワークフローの問題を修正し、`batch_orchestrator.py` の `NameError` を解消しました。",
                "自動テストスイートと GitHub Actions CI を追加しました。",
                "アドオンのコードと依存関係を同期しました。",
            ],
            "sv": [
                "Refaktorerade God Class i `superfreetts.py` till dedikerade moduler för bättre ansvarsfördelning och enklare underhåll.",
                "Lade till stöd för Supertonic TTS och åtgärdade problem relaterade till workers.",
                "Åtgärdade problem i användargränssnittets arbetsflöde och löste ett `NameError` i `batch_orchestrator.py`.",
                "Lade till ett automatiserat testpaket samt GitHub Actions CI.",
                "Synkroniserade tilläggets kod och beroenden.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.3.4",
        title={
            "en": "Workflow generate-first apply controls",
            "vi": "Workflow tạo trước rồi áp dụng",
            "ko": "워크플로 먼저 생성 후 적용",
            "zh-CN": "Workflow 先生成后应用控制",
            "zh-TW": "Workflow 先生成後套用控制",
            "ja": "Workflow の先生成・後適用コントロール",
        },
        bullets={
            "en": [
                "Workflow now generates audio for all presets first, then waits before writing sound tags to notes.",
                "Added Apply Selected Preset so a generated workflow preset can be applied one at a time.",
                "Added Apply All so all generated workflow preset results can be applied in one pass.",
                "Generated workflow presets are marked as ready to apply in the Workflow list.",
                "The AnkiVN menu entry now shows a headphone icon: 🎧 Super Free TTS Settings.",
                "EdgeTTS Advanced Settings labels are now localized in the Services settings page.",
                "Locale dictionaries are now split into separate JSON files under superfreetts_addon/locales/.",
            ],
            "vi": [
                "Workflow bây giờ tạo audio cho toàn bộ preset trước, rồi chờ trước khi ghi sound tag vào note.",
                "Thêm Apply Selected Preset để áp dụng từng preset workflow đã tạo.",
                "Thêm Apply All để áp dụng toàn bộ kết quả workflow đã tạo trong một lượt.",
                "Preset workflow đã tạo sẽ được đánh dấu sẵn sàng áp dụng trong danh sách Workflow.",
                "Menu AnkiVN bây giờ có icon tai nghe: 🎧 Super Free TTS Settings.",
                "Nhãn Cài đặt nâng cao của EdgeTTS trong trang Services bây giờ đã có bản dịch.",
                "Dictionary ngôn ngữ bây giờ đã được tách thành từng file JSON riêng trong superfreetts_addon/locales/.",
            ],
            "ko": [
                "워크플로가 모든 프리셋의 오디오를 먼저 생성한 뒤 노트에 sound tag를 쓰기 전에 대기합니다.",
                "생성된 워크플로 프리셋을 하나씩 적용할 수 있도록 Apply Selected Preset을 추가했습니다.",
                "생성된 모든 워크플로 프리셋 결과를 한 번에 적용할 수 있도록 Apply All을 추가했습니다.",
                "생성 완료된 워크플로 프리셋은 워크플로 목록에서 적용 준비 상태로 표시됩니다.",
                "AnkiVN 메뉴 항목에 헤드폰 아이콘을 추가했습니다: 🎧 Super Free TTS Settings.",
                "Services 설정 페이지의 EdgeTTS 고급 설정 라벨을 현지화했습니다.",
                "Locale dictionary를 superfreetts_addon/locales/ 아래의 언어별 JSON 파일로 분리했습니다.",
            ],
            "zh-CN": [
                "Workflow 现在会先为所有预设生成音频，然后等待应用到笔记。",
                "新增 Apply Selected Preset，可逐个应用已生成的 workflow 预设。",
                "新增 Apply All，可一次性应用所有已生成的 workflow 预设结果。",
                "已生成的 workflow 预设会在 Workflow 列表中标记为可应用。",
                "AnkiVN 菜单项现在显示耳机图标：🎧 Super Free TTS Settings。",
                "Services 设置页中的 EdgeTTS 高级设置标签已本地化。",
                "Locale dictionary 已拆分为 superfreetts_addon/locales/ 下的独立 JSON 文件。",
                "新增简体中文、繁体中文（台湾）和日语的界面语言选项。",
            ],
            "zh-TW": [
                "Workflow 現在會先為所有預設生成音訊，然後等待套用到筆記。",
                "新增 Apply Selected Preset，可逐個套用已生成的 workflow 預設。",
                "新增 Apply All，可一次套用所有已生成的 workflow 預設結果。",
                "已生成的 workflow 預設會在 Workflow 清單中標記為可套用。",
                "AnkiVN 選單項目現在顯示耳機圖示：🎧 Super Free TTS Settings。",
                "Services 設定頁中的 EdgeTTS 進階設定標籤已在地化。",
                "Locale dictionary 已拆分為 superfreetts_addon/locales/ 下的獨立 JSON 檔案。",
                "新增簡體中文、繁體中文（台灣）和日文的介面語言選項。",
            ],
            "ja": [
                "Workflow はすべてのプリセットの音声を先に生成し、ノートへ書き込む前に待機するようになりました。",
                "生成済みの workflow プリセットを個別に適用できる Apply Selected Preset を追加しました。",
                "生成済みの workflow プリセット結果を一括で適用できる Apply All を追加しました。",
                "生成済みの workflow プリセットは Workflow リストで適用準備完了として表示されます。",
                "AnkiVN メニュー項目にヘッドホンアイコンを追加しました：🎧 Super Free TTS Settings。",
                "Services 設定ページの EdgeTTS 詳細設定ラベルをローカライズしました。",
                "Locale dictionary を superfreetts_addon/locales/ 配下の言語別 JSON ファイルに分割しました。",
                "簡体字中国語、繁体字中国語（台湾）、日本語の UI 言語オプションを追加しました。",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.3.3",
        title={
            "en": "Batch cache, audio IO, and core cleanup",
            "vi": "Cache batch, ghi audio và dọn core",
            "ko": "배치 캐시, 오디오 입출력 및 핵심 코드 정리"
        },
        bullets={
            "en": [
                "Reduced duplicate TTS calls in large batches by caching processed text and deduplicating audio requests by processed text, voice, voice options, and output format.",
                "Improved audio file caching and writes with stable request hashes, non-empty disk cache checks, and atomic writes for generated audio files.",
                "Split source text resolution, audio file storage, and note audio updates out of superfreetss.py so the core batch path is easier to test and refactor.",
                "Added regression coverage for text/source resolution, audio file storage, batch cache/dedup behavior, note updates, text processing, and psutil integration.",
                "The current workflow and UI behavior remain unchanged.",
            ],
            "vi": [
                "Giảm gọi TTS trùng lặp trong batch lớn bằng cache processed text và dedup request audio theo processed text, voice, voice options và định dạng đầu ra.",
                "Cải thiện cache/ghi file audio với hash request ổn định, chỉ dùng disk cache khi file tồn tại và không rỗng, và ghi file theo cơ chế atomic.",
                "Tách xử lý source text, lưu file audio, và cập nhật sound tag của note ra khỏi superfreetss.py để core batch dễ test và dễ refactor tiếp.",
                "Bổ sung regression test cho resolver text/source, audio file store, batch cache/dedup, note updater, text processing và psutil.",
                "Workflow và hành vi UI hiện tại không thay đổi.",
            ],
            "ko": [
                "처리된 텍스트를 캐싱하고 처리된 텍스트, 음성, 음성 옵션 및 출력 형식을 기준으로 오디오 요청을 중복 제거하여 대규모 배치에서 중복 TTS 호출을 줄였습니다.",
                "안정적인 요청 해시, 비어 있지 않은 디스크 캐시 확인 및 생성된 오디오 파일에 대한 원자적 쓰기를 통해 오디오 파일 캐싱 및 저장을 개선했습니다.",
                "핵심 배치 경로를 더 쉽게 테스트하고 리팩터링할 수 있도록 원본 텍스트 해석, 오디오 파일 저장 및 노트 오디오 업데이트 로직을 superfreetss.py에서 분리했습니다.",
                "텍스트/원본 해석, 오디오 파일 저장, 배치 캐시/중복 제거 동작, 노트 업데이트, 텍스트 처리 및 psutil 통합에 대한 회귀 테스트 커버리지를 추가했습니다.",
                "현재 워크플로우와 UI 동작은 변경되지 않았습니다."
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.3.2",
        title={
            "en": "Settings cleanup",
            "vi": "Dọn dẹp Cài đặt",
            "ko": "설정 정리",
        },
        bullets={
            "en": [
                "Streamlined the Settings layout and cleaned up the release-note wording shown to users.",
                "The Generate then Apply workflow remains unchanged: audio is generated first, then notes are updated only after Apply Generated Audio.",
            ],
            "vi": [
                "Tinh gọn bố cục Cài đặt và làm sạch cách diễn đạt của phần ghi chú phát hành hiển thị cho người dùng.",
                "Workflow Tạo rồi Áp dụng vẫn giữ nguyên: âm thanh được tạo trước, sau đó note chỉ được cập nhật khi bấm Áp dụng âm thanh đã tạo.",
            ],
            "ko": [
                "설정 레이아웃을 정리하고 사용자에게 보이는 릴리스 노트 문구를 다듬었습니다.",
                "Generate 후 Apply 흐름은 그대로 유지됩니다. 오디오는 먼저 생성되고, Apply Generated Audio를 누른 뒤에만 노트가 업데이트됩니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.3.0",
        title={
            "en": "EdgeTTS stability update",
            "vi": "Cập nhật ổn định EdgeTTS",
            "ko": "EdgeTTS 안정성 업데이트",
        },
        bullets={
            "en": [
                "Public addon builds now use a safer EdgeTTS concurrency cap.",
                "The Generate then Apply workflow remains unchanged: audio is generated first, then notes are updated only after Apply Generated Audio.",
            ],
            "vi": [
                "Bản addon phát hành cho người dùng hiện dùng mức giới hạn EdgeTTS an toàn hơn.",
                "Workflow Tạo rồi Áp dụng vẫn giữ nguyên: âm thanh được tạo trước, sau đó note chỉ được cập nhật khi bấm Áp dụng âm thanh đã tạo.",
            ],
            "ko": [
                "공개 배포용 애드온은 EdgeTTS 동시 실행 수를 더 안전한 값으로 제한합니다.",
                "Generate 후 Apply 흐름은 그대로 유지됩니다. 오디오는 먼저 생성되고, Apply Generated Audio를 누른 뒤에만 노트가 업데이트됩니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.2.2",
        title={
            "en": "Generate first, apply when ready",
            "vi": "Tạo âm thanh trước, sẵn sàng thì áp dụng",
            "ko": "먼저 생성하고 준비되면 적용",
        },
        bullets={
            "en": [
                "Generate Audio now creates audio files first and does not update notes immediately.",
                "After generation finishes, use Apply Generated Audio to write sound tags to notes.",
                "Anki backup is triggered before applying generated audio to the collection.",
                "Large EdgeTTS batches now show active progress updates and use safer per-request timeouts.",
            ],
            "vi": [
                "Generate Audio bây giờ chỉ tạo file âm thanh trước và chưa cập nhật note ngay.",
                "Sau khi tạo xong, bấm Apply Generated Audio để ghi sound tag vào note.",
                "Addon sẽ gọi backup của Anki trước khi áp dụng âm thanh đã tạo vào collection.",
                "Batch EdgeTTS lớn bây giờ hiển thị tiến trình đang chạy và có timeout an toàn hơn cho từng request.",
            ],
            "ko": [
                "Generate Audio는 이제 먼저 오디오 파일만 생성하고 노트를 즉시 업데이트하지 않습니다.",
                "생성이 끝난 뒤 Apply Generated Audio로 노트에 sound tag를 기록합니다.",
                "생성된 오디오를 컬렉션에 적용하기 전에 Anki 백업을 먼저 실행합니다.",
                "큰 EdgeTTS 배치에서 실행 중인 진행 상황을 표시하고 요청별 timeout을 더 안전하게 적용합니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.2.1",
        title={
            "en": "Audio filename prefix cleanup",
            "vi": "Sửa tiền tố tên file audio",
            "ko": "오디오 파일 이름 접두사 정리",
        },
        bullets={
            "en": [
                "Newly generated audio files now use the superfreetts-<hash> filename prefix.",
                "Existing superfreetss-* cached audio files remain valid and are not renamed.",
            ],
            "vi": [
                "File audio tạo mới bây giờ dùng tiền tố tên file `superfreetts-<hash>`.",
                "Các file audio cache cũ `superfreetss-*` vẫn giữ nguyên và vẫn hợp lệ.",
            ],
            "ko": [
                "새로 생성되는 오디오 파일은 이제 superfreetts-<hash> 파일 이름 접두사를 사용합니다.",
                "기존 superfreetss-* 캐시 오디오 파일은 이름을 바꾸지 않으며 계속 유효합니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.2",
        title={
            "en": "EdgeTTS stability, ordered concurrency, and Sequence voices",
            "vi": "EdgeTTS ổn định hơn, chạy đúng thứ tự và thêm chế độ Sequence",
            "ko": "EdgeTTS 안정성, 순차 실행, Sequence 음성 모드",
        },
        bullets={
            "en": [
                "Improved EdgeTTS generation with retry, empty-audio detection, Unicode cleanup, and clearer no-audio/rate-limit logging.",
                "Changed EdgeTTS batch scheduling to run ordered waves of up to three requests so progress follows the note order more predictably.",
                "Added Advanced EdgeTTS controls for retry attempts, request jitter, wave start stagger, and retry backoff.",
                "Added the Sequence voice selection mode, which cycles through selected voices in order and loops back to the first voice.",
                "Fixed Priority voice selection so it now falls back to a second voice if the first voice fails, and similarly if more voices are configured.",
                "Added runnable EdgeTTS verification scripts, including a combined verify_edgetts smoke test.",
                "Added workflow function so you can now generate with multiple presets at the same time ",
            ],
            "vi": [
                "Cải thiện EdgeTTS với retry, kiểm tra audio rỗng, làm sạch Unicode và log rõ hơn khi bị no-audio/rate-limit.",
                "Đổi batch EdgeTTS sang wave tối đa 3 request theo thứ tự note để tiến trình dễ theo dõi hơn.",
                "Thêm các tùy chọn Advanced cho EdgeTTS: số lần retry, request jitter, wave start stagger và retry backoff.",
                "Thêm chế độ chọn giọng Sequence, tự động xoay vòng các giọng theo thứ tự đã chọn.",
                "Sửa Priority voice selection để bây giờ sẽ fallback sang giọng thứ hai nếu giọng đầu lỗi, và tương tự nếu có nhiều giọng hơn.",
                "Thêm bộ kiểm tra EdgeTTS có thể chạy trực tiếp, gồm smoke test verify_edgetts.",
                "Thêm cơ chế workflow nên bây giờ bạn có thể tạo âm thanh với nhiều presets cùng lúc.",
            ],
            "ko": [
                "EdgeTTS 재시도 동작, 빈 오디오 처리, 유니코드 정리, 그리고 더 명확한 rate-limit 로그를 개선했습니다.",
                "EdgeTTS 생성을 최대 3개의 요청으로 구성된 순차적 웨이브로 변경하여 진행 상황을 더 쉽게 추적할 수 있게 했습니다.",
                "재시도 횟수, 지터, 웨이브 시작 간격, 재시도 백오프를 위한 고급 EdgeTTS 제어 기능을 추가했습니다.",
                "선택된 음성을 순서대로 순환하는 Sequence 음성 선택 모드를 추가했습니다.",
                "Priority 음성 선택을 수정하여 첫 번째 음성이 실패할 경우 두 번째 음성으로 자동으로 대체되며, 더 많은 음성이 구성되어 있으면 동일하게 동작합니다.",
                "실행 가능한 EdgeTTS 스모크 검증 스크립트를 추가했습니다.",
                "워크플로우 기능이 추가되어 이제 여러 프리셋을 동시에 사용해 생성할 수 있습니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.1.2",
        title={
            "en": "Korean UI language and release note coverage",
            "vi": "Bổ sung ngôn ngữ giao diện tiếng Hàn và cập nhật thông báo",
            "ko": "한국어 UI 언어 및 업데이트 안내 확장",
        },
        bullets={
            "en": [
                "Added Korean (ko) as a supported UI language and expanded the language picker in Preferences.",
                "Localized the main Settings dialogs, About tab, Workflow, Failure Report, and common browser/editor controls for Korean.",
                "Fixed the Preferences language combobox so it restores the saved language correctly after reopening Settings.",
                "Updated the addon version and release note flow so Korean users see localized update text.",
            ],
            "vi": [
                "Bổ sung tiếng Hàn (ko) như một ngôn ngữ giao diện được hỗ trợ và mở rộng bộ chọn ngôn ngữ trong Preferences.",
                "Dịch các hộp thoại Settings chính, tab About, Workflow, Failure Report và các điều khiển chung trong browser/editor sang tiếng Hàn.",
                "Sửa combobox ngôn ngữ trong Preferences để nó khôi phục đúng ngôn ngữ đã lưu khi mở lại Settings.",
                "Cập nhật version addon và luồng release notes để người dùng tiếng Hàn thấy nội dung cập nhật đã được bản địa hóa.",
            ],
            "ko": [
                "Korean(ko)을 지원되는 UI 언어로 추가하고 Preferences의 언어 선택 목록을 확장했습니다.",
                "주요 Settings 대화상자, About 탭, Workflow, Failure Report, 그리고 브라우저/에디터 공용 컨트롤을 한국어로 현지화했습니다.",
                "Preferences 언어 콤보박스가 Settings를 다시 열 때 저장된 언어를 정확히 복원하도록 수정했습니다.",
                "애드온 버전과 release notes 흐름을 업데이트해 한국어 사용자가 현지화된 업데이트 문구를 보게 했습니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.1.1",
        title={
            "en": "Settings refactor and Preferences translation fixes",
            "vi": "Tái cấu trúc Settings và sửa bản dịch Preferences",
            "ko": "Settings 리팩터링과 Preferences 번역 수정",
        },
        bullets={
            "en": [
                "Refactored the Settings window into modular components: Settings, Services, Preferences, and Troubleshooting.",
                "Split the previous unified settings implementation into dedicated modules and updated the main UI wiring accordingly.",
                "Fixed incorrect Preferences translations where English could show Vietnamese or mojibake text.",
                "Added the missing Vietnamese translations for the new Preferences sections and helper text.",
            ],
            "vi": [
                "Tái cấu trúc cửa sổ Settings thành các component riêng: Settings, Services, Preferences và Troubleshooting.",
                "Tách phần cài đặt hợp nhất trước đây thành các module chuyên biệt và cập nhật lại phần nối UI chính cho phù hợp.",
                "Sửa lỗi bản dịch trong Preferences khiến giao diện tiếng Anh có thể hiển thị tiếng Việt hoặc chuỗi lỗi mã hóa.",
                "Bổ sung các bản dịch tiếng Việt còn thiếu cho các section mới trong Preferences và các helper text liên quan.",
            ],
            "ko": [
                "Settings 창을 Settings, Services, Preferences, Troubleshooting으로 분리된 모듈 구조로 리팩터링했습니다.",
                "기존의 통합 Settings 구현을 전용 모듈로 나누고 메인 UI 연결을 정리했습니다.",
                "Preferences에서 영어로 보이거나 깨진 문자로 나타나던 번역 문제를 수정했습니다.",
                "새 Preferences 섹션과 helper text에 필요한 베트남어 번역을 추가했습니다.",
            ],
        },
    ),
    ReleaseNoteEntry(
        version="1.1.0",
        title={
            "en": "Generate Audio Files refresh and startup announcements",
            "vi": "Làm mới Generate Audio Files và thông báo khi cập nhật",
        },
        bullets={
            "en": [
                "Renamed the batch dialog to Generate Audio Files so the window title matches the Browser menu.",
                "Added Workflow to the Super Free TTS Browser menu for running multi-preset flows from selected notes.",
                "Added a New preset button and simplified the preset toolbar by removing the unused Open flow.",
                "Changed the main batch action label to Generate Audio and cleaned up the preset switching logic.",
                "Removed the editor-only selected text option from batch mode to avoid confusion when many notes are selected.",
                "New installs now see Welcome, while existing users see a localized What's New popup after addon updates.",
            ],
            "vi": [
                "Đổi tên hộp thoại batch thành Generate Audio Files để title của sổ khớp với menu trong Browser.",
                "Thêm Workflow vào menu Super Free TTS trong Browser để chạy luồng nhiều preset trên các note đang chọn.",
                "Thêm nút New cho preset và đơn giản hóa thanh preset bằng cách bỏ luồng Open không còn cần thiết.",
                "Đổi nhãn nút chạy batch thành Generate Audio và làm gọn logic chuyển preset.",
                "Ẩn tùy chọn chọn đoạn văn bản khỏi batch mode vì nó chỉ có ý nghĩa trong editor của một note.",
                "Người cài mới sẽ thấy Welcome, còn người cập nhật addon sẽ thấy popup What's New theo ngôn ngữ giao diện.",
            ],
        },
    ),
]


def version_key(version: Optional[str]) -> Tuple[int, ...]:
    if not version:
        return tuple()
    return tuple(int(part) for part in re.findall(r"\d+", version))


def get_release_notes_since(
    last_seen_version: Optional[str],
    current_version: str,
) -> List[ReleaseNoteEntry]:
    current_key = version_key(current_version)
    last_seen_key = version_key(last_seen_version)

    entries = [
        entry
        for entry in RELEASE_NOTES
        if version_key(entry.version) <= current_key
        and (not last_seen_key or version_key(entry.version) > last_seen_key)
    ]
    return sorted(entries, key=lambda entry: version_key(entry.version), reverse=True)
