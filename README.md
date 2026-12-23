# WorldQuant Alpha Pipeline

Framework Python theo hướng class-based để tổ chức quy trình nghiên cứu alpha: tạo expression, lưu form, mô phỏng theo batch, đánh giá chất lượng, submit có kiểm soát và resume bằng checkpoint.

> **Trạng thái hiện tại:** repo đã có generator, SQLite adapters, workflow, quality gate và đăng nhập BRAIN tương tác có bước biometric. Tuy nhiên, **chưa có BRAIN `Simulator` và `Submitter` adapter thật**, chưa lấy danh sách field/operator tự động từ BRAIN, và chưa có chính sách kiểm tra điều kiện submit theo API. Vì thế hiện tại chỉ có thể chạy demo giả lập; không coi đây là hệ thống live-ready.

## Mục lục

- [Luồng xử lý](#luồng-xử-lý)
- [Thành phần và trách nhiệm](#thành-phần-và-trách-nhiệm)
- [Cài đặt và chạy demo](#cài-đặt-và-chạy-demo)
- [Dùng generator và SQLite form](#dùng-generator-và-sqlite-form)
- [Đăng nhập và biometric](#đăng-nhập-và-biometric)
- [Checkpoint và chạy tiếp](#checkpoint-và-chạy-tiếp)
- [Tích hợp BRAIN để chạy live](#tích-hợp-brain-để-chạy-live)
- [An toàn, giới hạn và vận hành](#an-toàn-giới-hạn-và-vận-hành)
- [Kiểm thử](#kiểm-thử)

## Luồng xử lý

```mermaid
flowchart TD
    A[Field metadata] --> B[AlphaExpressionGenerator]
    B --> C[SQLiteFormWriter]
    C --> D[SQLiteFormRepository: đọc theo cursor]
    D --> E[AlphaWorkflow]
    E --> F[SessionManager]
    F -->|session hợp lệ| G[Simulator: một batch]
    F -->|session hết hạn| H[BrainAuthenticator]
    H --> I[Người dùng hoàn tất biometric]
    I --> F
    G --> J[ThresholdEvaluator]
    J -->|không đạt| K[Lưu cursor, bỏ qua alpha]
    J -->|đạt| L[Submitter adapter]
    L -->|xác nhận thành công| M[Lưu cursor]
    L -->|thất bại| N[Dừng; không tiến cursor của alpha này]
    K --> O[SQLiteProgressStore]
    M --> O
```

### Từng bước một lần chạy

1. Tạo `PipelineConfig` với region, delay, batch size, số candidate tối đa tùy chọn và form tag.
2. `AlphaWorkflow` tải checkpoint bằng `run_key` (`REGION:FORM_TAG:DELAY`).
3. `SessionManager` kiểm tra session. Nếu hết hạn, nó yêu cầu re-authentication tương tác và chỉ tiếp tục nếu session được xác nhận hợp lệ.
4. `SQLiteFormRepository` lấy tối đa một batch expression có `id > cursor`, theo thứ tự tăng dần.
5. `AlphaWorkflow` chuyển expression thành `AlphaCandidate` rồi gọi `Simulator.simulate_batch()` một lần cho cả batch. Simulator phải trả đúng một kết quả cho mỗi candidate và giữ nguyên thứ tự.
6. `ThresholdEvaluator` kiểm tra Sharpe, Fitness và những ngưỡng optional được cấu hình. Metric bắt buộc bị thiếu hoặc không hữu hạn sẽ bị từ chối.
7. Alpha đạt ngưỡng được chuyển tới `Submitter`. Nếu submit không được xác nhận, workflow ném `SubmissionError` và **không cập nhật cursor của alpha đó**. Adapter submit cần xử lý request mơ hồ theo cách idempotent để tránh submit trùng khi chạy lại.
8. Alpha đã bị loại hoặc được xác nhận submit thành công sẽ được checkpoint lại theo ID dòng SQLite. Lỗi giữa chừng có thể resume từ cursor đã lưu.

Đây là điều phối ứng dụng; các giới hạn rate, kết quả check cuối cùng, quota/ngày và tình trạng submit phải được adapter BRAIN xử lý/xác minh. Local threshold không thay thế quyết định của BRAIN.

## Thành phần và trách nhiệm

| Module / class | Mục đích |
|---|---|
| `domain.py` | Dataclass cho `PipelineConfig`, `FormRecord`, `AlphaCandidate`, kết quả mô phỏng/submit và checkpoint. |
| `ports.py` | Protocol cho Authenticator, FormRepository, Simulator, Evaluator, Submitter và ProgressStore. |
| `generation.py` / `AlphaExpressionGenerator` | Sinh expression mẫu có seed tái lập, lựa chọn field có trọng số, giới hạn số expression mỗi field và lọc signature trùng. |
| `forms.py` / `SQLiteFormWriter` | Ghi expression theo transaction; bỏ expression lặp trong input và expression đã có trong DB. |
| `forms.py` / `SQLiteFormRepository` | Đọc schema tương thích form DB cũ: `mytable(id, object_data)`, sử dụng keyset pagination `id > cursor`. |
| `payloads.py` / `AlphaPayloadFactory` | Dựng payload Regular/Super và settings; validate các trường cấu hình cơ bản. Chưa gửi request. |
| `quality.py` / `ThresholdEvaluator` | Gate cục bộ cho Sharpe/Fitness và các ngưỡng optional về turnover/correlation. |
| `progress.py` / `SQLiteProgressStore` | Lưu cursor theo run key bằng SQLite/WAL, từ chối cập nhật cursor lùi. |
| `session.py` / `SessionManager` | Gác cổng session trước các thao tác cần BRAIN. |
| `brain_auth.py` / `BrainAuthenticator` | Kiểm tra endpoint authentication, hỏi credentials trong terminal, xử lý persona challenge do người dùng hoàn thành, cung cấp `request_json()` dùng cùng cookie session trong process. |
| `workflow.py` / `AlphaWorkflow` | Điều phối batch → simulation → evaluate → submit → checkpoint. |
| `demo.py` | Fake adapters in-memory; minh họa luồng mà không gọi BRAIN. |

`AlphaExpressionGenerator` hiện sinh một số template cơ bản từ `FieldDescriptor` đã được cung cấp. Nó **không** tự tải dataset/field/operator, không xác minh field có tồn tại trong region, và không đảm bảo expression đạt chuẩn hoặc có hiệu quả đầu tư. Generator cũng chưa phải bản chuyển đầy đủ logic expression của repo nguồn.

## Cài đặt và chạy demo

Yêu cầu Python 3.11 trở lên; package hiện chỉ dùng thư viện chuẩn Python, không cần cài dependency.

Linux/macOS, từ thư mục gốc repo:

```bash
PYTHONPATH=src python -m alpha_pipeline
PYTHONPATH=src python -m unittest discover -s tests -v
```

Windows PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m alpha_pipeline
python -m unittest discover -s tests -v
```

Demo chạy `DemoForms`, `DemoSimulator`, `DemoEvaluator`, `DemoSubmitter`, `DemoProgressStore` và authenticator giả. Nó **không** đọc DB thật, không đăng nhập, không tạo simulation trên BRAIN, và không submit alpha. Thông số Sharpe/Fitness trong demo chỉ là dữ liệu giả.

## Dùng generator và SQLite form

Ví dụ độc lập để sinh expression và lưu vào DB:

```python
from alpha_pipeline import (
    AlphaExpressionGenerator,
    FieldDescriptor,
    SQLiteFormRepository,
    SQLiteFormWriter,
)

fields = [
    FieldDescriptor("close", "MATRIX", value_score=2.0, alpha_count=20),
    FieldDescriptor("volume", "MATRIX", value_score=1.5, alpha_count=5),
    FieldDescriptor("news_vector", "VECTOR", value_score=1.2, alpha_count=2),
]

generator = AlphaExpressionGenerator(
    fields,
    seed=42,                # Cùng đầu vào + seed -> cùng thứ tự sinh
    per_field_limit=4,
    max_per_signature=1,
)
expressions = generator.generate(10)

writer = SQLiteFormWriter("data/forms.db")
inserted = writer.insert_many(expressions)
print(f"Đã thêm {inserted} expression mới")

forms = SQLiteFormRepository("data/forms.db")
batch = forms.get_batch(cursor=0, limit=10)
```

`FieldDescriptor.name` hiện chỉ chấp nhận identifier dạng chữ/số/gạch dưới; `data_type` nhận `MATRIX` hoặc `VECTOR`. Với field thật, hãy kiểm tra metadata và operator tương thích trên BRAIN trước khi lưu/chạy. SQLite form dùng `id` làm cursor; không thay hoặc sắp xếp lại ID trong lúc workflow đang chạy, nếu không có thể làm sai checkpoint.

`AlphaPayloadFactory` có thể tạo dict payload như sau:

```python
from alpha_pipeline import AlphaPayloadFactory, BrainSimulationConfig

settings = BrainSimulationConfig(
    region="USA",
    universe="TOP3000",
    delay=1,
    simulation_mode="FULL",
)
payload = AlphaPayloadFactory.regular("rank(ts_mean(close, 20))", settings)
```

Đây chỉ là dựng dữ liệu; hiện repo chưa gửi payload đi mô phỏng.

## Đăng nhập và biometric

`BrainAuthenticator` hiện có thể được dùng riêng cho phần xác thực:

```python
from alpha_pipeline import BrainAuthenticator, SessionManager

authenticator = BrainAuthenticator()
sessions = SessionManager(authenticator)
sessions.ensure_authenticated()

# Sau khi đăng nhập, adapter khác có thể dùng cùng authenticator/cookie session:
# response = authenticator.request_json("GET", "/authentication")
```

Hành vi:

- Nếu session còn hợp lệ thì tiếp tục; nếu không, yêu cầu email/mật khẩu trên terminal.
- Nếu BRAIN trả yêu cầu `persona`, in URL challenge và chờ bạn hoàn tất biometric trên trình duyệt rồi nhấn Enter.
- Sau đó adapter gửi request kiểm tra challenge cho tới khi thành công hoặc hết `biometric_timeout` (mặc định 300 giây).
- Cookie được giữ trong memory và chỉ dùng trong process hiện tại. Credential không được ghi xuống file. Tắt process là mất session trong bộ nhớ.
- Không có tự động hóa camera/trình duyệt, giả lập sinh trắc học hoặc bypass challenge.

Không đưa mật khẩu, cookie/session, file credentials hay dữ liệu cá nhân vào repo public, log hoặc issue. Đừng dùng endpoint/base URL không phải HTTPS.

**Lưu ý:** phần biometric được kiểm thử bằng fake HTTP responses; chưa xác nhận trực tiếp với tài khoản/API thật. Endpoint, response headers, thời hạn token và quy trình persona có thể thay đổi. `request_json()` là transport JSON cơ bản, không tự xử lý đầy đủ retry, polling simulation, `Retry-After`, 429, refresh token hay kiểm tra quota.

## Checkpoint và chạy tiếp

`SQLiteProgressStore("data/progress.db")` lưu cursor cho mỗi run key. Ví dụ run key:

```text
USA::1
USA:PP:1
```

Sau khi workflow xử lý xong một record (bị evaluator loại hoặc submit thành công), cursor được lưu thành `FormRecord.cursor` — chính là ID của dòng trong form DB. Lần chạy sau bắt đầu từ những record có ID lớn hơn cursor. Nếu auth/simulation/submit ném lỗi, tiến độ record chưa hoàn thành không được xác nhận. Nên sao lưu form DB và progress DB cùng nhau; tránh chạy hai worker đồng thời trên cùng run key nếu chưa bổ sung locking/lease ở orchestration.

`max_candidates` giới hạn số record xử lý trong **lần chạy hiện tại**, không phải cursor tuyệt đối. `batch_size` là số expression gửi cho một lần gọi `simulate_batch`.

## Tích hợp BRAIN để chạy live

Trước khi bật live, cần hoàn thiện và kiểm thử các adapter còn thiếu:

1. **Field metadata provider**: gọi API dataset/data-field theo region, delay và universe; xác thực operator/field, lưu cache có version/expiry. Không có trong repo hiện tại.
2. **Form build service**: lấy field metadata đã kiểm chứng, gọi generator, ghi DB bằng `SQLiteFormWriter`; giữ lịch sử và tránh tái sử dụng form/field sai region.
3. **BRAIN simulation adapter**: implement `Simulator.simulate_batch(candidates)`. Chuyển candidate sang payload từ `AlphaPayloadFactory`, gửi multisimulation nếu BRAIN hỗ trợ, poll tiến độ theo response/rate-limit, map chính xác từng child result về đúng candidate, lấy ID và metrics (Sharpe, Fitness, Turnover, checks và correlation khi cần). Xử lý timeout/network/401/429 tường minh; không biến lỗi thành kết quả thành công giả.
4. **Evaluator policy**: cấu hình ngưỡng theo chiến lược/region và kiểm tra đủ metric. Xác minh yêu cầu hiện hành của cuộc thi/tài khoản; local filter chỉ sàng lọc sơ bộ.
5. **BRAIN submission adapter**: implement `Submitter.submit(result)` với kiểm tra eligibility/server-side correlation ngay trước submit, tôn trọng quota và `Retry-After`, poll tới trạng thái cuối cùng, phân biệt đã submit trước đó với request chưa rõ kết quả. Khi network đứt sau POST, kiểm tra trạng thái server trước khi gửi lại.
6. **Composition root/CLI**: tạo một `BrainAuthenticator`, `SessionManager`, form/progress stores, các adapter trên, evaluator và `AlphaWorkflow`; đọc region/universe/threshold/path từ config ngoài repo; bắt lỗi xác thực để yêu cầu người dùng hoàn tất biometric rồi resume.
7. **Dry-run/staging**: chạy bằng DB copy và submitter giả; xác minh thứ tự mapping batch, resume, giới hạn concurrency, quota và submit idempotency trước khi cho phép submit thật.

Các protocol cần implement nằm trong `ports.py`. Ví dụ cấu trúc khi đã có adapter (tên class minh họa, hiện chưa tồn tại):

```python
workflow = AlphaWorkflow(
    forms=SQLiteFormRepository("data/forms.db"),
    sessions=SessionManager(brain_authenticator),
    simulator=BrainMultiSimulator(brain_authenticator),
    evaluator=ThresholdEvaluator(thresholds),
    submitter=BrainSubmitter(brain_authenticator, policy),
    progress_store=SQLiteProgressStore("data/progress.db"),
)
report = workflow.run(PipelineConfig(region="USA", delay=1, batch_size=10))
```

Không chạy snippet trên cho tới khi các adapter `BrainMultiSimulator` và `BrainSubmitter` được viết và kiểm thử. Những tên đó chỉ minh họa điểm nối.

## An toàn, giới hạn và vận hành

- Đây là công cụ nghiên cứu và tự động hóa thao tác tài khoản, không phải lời khuyên đầu tư; alpha không bảo đảm hiệu quả tương lai.
- Dùng theo điều khoản WorldQuant BRAIN và giới hạn API/tài khoản hiện hành. Không gửi quá tốc độ cho phép và không vượt quota.
- Không commit secret; ưu tiên prompt hoặc secret manager cục bộ được bảo vệ. Cookie/auth session không chia sẻ ra ngoài.
- Cần logging có redaction: không ghi password, Authorization header, cookie, URL challenge có token, hay response chứa dữ liệu nhạy cảm.
- Cần giám sát process và có cách dừng an toàn. Không để worker tự submit không giới hạn; đặt batch/concurrency/quota caps.
- `SQLiteProgressStore` chống cập nhật cursor lùi nhưng chưa có distributed lock hoặc lease. Không chạy hai process cùng run key.
- Generator tạo template đơn giản, không phải optimizer và không đánh giá lợi nhuận. Các expression phải được BRAIN validate/simulate.
- Code được viết độc lập theo kiến trúc workflow, không phải bản sao các file nguồn. Chỉ port nội dung bạn có quyền sử dụng.

## Kiểm thử

Test suite dùng `unittest` và fake adapters:

- `tests/test_workflow.py`: session re-auth, batch simulation, submit gate, resume và checkpoint khi submit thất bại.
- `tests/test_adapters.py`: keyset read, bulk insert, reproducible generator, progress monotonicity, payload validation và fail-closed quality gate.
- `tests/test_brain_auth.py`: mô phỏng persona challenge và đọc expiry, không gọi tài khoản thật.

Chạy toàn bộ bằng:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```
