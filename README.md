# ExitPlan — Hệ thống hỗ trợ tối ưu hóa thanh lý danh mục cổ phiếu

**Smart Portfolio Exit | Đồ án Gói phần mềm ứng dụng cho tài chính 1**

ExitPlan là ứng dụng hỗ trợ nhà đầu tư cá nhân xây dựng phương án bán cổ phiếu để thu về một khoản tiền ròng mục tiêu, đồng thời cân nhắc chi phí thanh khoản và mức độ tập trung của danh mục còn lại.

Ứng dụng được phát triển bằng Python và Streamlit, sử dụng dữ liệu thị trường từ SSI FastConnect V3 và mô hình tối ưu hóa nguyên tuyến tính hỗn hợp (MILP). ExitPlan phục vụ phân tích và mô phỏng học thuật, không kết nối tài khoản giao dịch, không đặt lệnh thật và không đưa ra khuyến nghị đầu tư.

## 1. Hướng dẫn chạy lần đầu

### Dành cho người nhận đồ án

1. Cài Python 3.11 hoặc 3.12 từ [python.org](https://www.python.org/downloads/). Trên Windows, chọn cài Python Launcher hoặc thêm Python vào PATH.
2. Giải nén gói ZIP đã nộp (tên tệp có thể được đổi theo quy định học phần) và mở terminal tại thư mục `ExitPlan` chứa `run_exitplan.py`. Không chạy trực tiếp bên trong ZIP.
3. Chạy một lệnh:

**Windows (PowerShell):**

```powershell
py run_exitplan.py
```

**macOS / Linux:**

```bash
python3 run_exitplan.py
```

Launcher tự tạo môi trường `.venv` và cài các thư viện từ `requirements.txt` ở lần đầu (cần Internet để tải thư viện), sau đó mở Streamlit tại **http://localhost:8501**. Các lần sau tái sử dụng môi trường riêng. Không cần API Key SSI để xem dữ liệu thực đã lưu được phép chia sẻ. Nếu thiếu một trong ba tệp SSI bắt buộc, launcher báo thiếu dữ liệu; không tự chuyển sang dữ liệu giả lập. Chỉ chạy `--demo` trong bản sao sạch khi chủ đích thử dữ liệu giả lập. Mặc định launcher tắt kết nối API để tái lập kết quả offline; dữ liệu được đọc theo đường dẫn tương đối trong thư mục dự án, không phụ thuộc máy người thực hiện đồ án. Nhấn Ctrl+C để dừng.

Nếu Linux chưa có mô-đun venv, cài gói Python venv phù hợp với bản phân phối. Nếu cần cài lại thư viện, thêm `--reinstall` vào lệnh launcher.

### Dành cho người chuẩn bị bài nộp

Trên máy đã có dữ liệu SSI của đồ án, dừng dashboard và chỉ đóng gói khi được phép chia sẻ dữ liệu với người nhận:

```powershell
py scripts/package_exitplan.py --include-ssi-data
```

File kết quả: `dist/ExitPlan_Submission.zip`. Gói chứa mã nguồn, tài liệu, ba tệp SSI bắt buộc (snapshot, danh mục, OHLCV), các kết quả SSI có sẵn được chọn lọc và manifest SHA-256. Không chứa API Key, Secret, token, .env, thư mục .git, .venv hoặc raw logs. Không tự tải lên GitHub. Giải nén ZIP sang một thư mục khác, mở PowerShell tại thư mục chứa `run_exitplan.py`, bỏ biến môi trường SSI và thử launcher trước khi gửi:

```powershell
Remove-Item Env:SSI_API_KEY, Env:SSI_API_SECRET -ErrorAction SilentlyContinue
py run_exitplan.py
```

Kiểm tra Tổng quan, nhập danh mục HPG 5.000 / VPB 4.000 / ACB 3.000, mục tiêu 100 triệu đồng, phí 0,15%, thuế 0,10%, λ = 0,5; xác nhận đủ bốn phương án A/B/C/P và xuất CSV. Dừng ứng dụng rồi chạy `.\.venv\Scripts\python.exe -m pytest -q` trong thư mục vừa giải nén. Nếu không được phép chia sẻ dữ liệu SSI, không dùng cờ `--include-ssi-data`. Chế độ `--demo` là dữ liệu giả lập riêng, không phải bản tái lập thực nghiệm SSI.

### Nếu chỉ tải mã nguồn từ GitHub

```powershell
git clone https://github.com/nhuhuynh-dang/ExitPlan.git
cd ExitPlan
```

GitHub không chứa đầy đủ dữ liệu SSI cục bộ. Để chạy bằng dữ liệu thực, dùng gói nghiên cứu được phép chia sẻ do bên vận hành chuẩn bị. Người dùng không cần tự khởi tạo SSI. Ba tệp tối thiểu là:

| Tệp | Vai trò |
| --- | --- |
| `data/processed/ssi_book_snapshots.parquet` | Sổ lệnh SSI đã chuẩn hóa |
| `data/processed/ssi_securities.parquet` | Danh mục chứng khoán |
| `data/processed/ssi_history.parquet` | OHLCV ngày |

Chỉ để thử chức năng nếu không có quyền hoặc dữ liệu SSI, có thể chạy `py run_exitplan.py --demo` (macOS/Linux: `python3 run_exitplan.py --demo`) trong bản sao riêng không có sổ lệnh và danh mục SSI. Demo được gắn nhãn synthetic và không đại diện cho dữ liệu thị trường thật. Launcher không tự chuyển sang dữ liệu giả khi thiếu hoặc lỗi dữ liệu SSI.

**Chạy thủ công (nếu cần):**

```powershell
py -m pip install -r requirements.txt
$env:EXITPLAN_SSI_AUTO = "0"
py -m pytest -q
py -m streamlit run src/app/app.py
```

Để cập nhật mã nguồn trong thư mục Git hiện có, dừng ứng dụng rồi chạy `git pull origin main`. Chế độ cập nhật trực tuyến chỉ dành cho bên vận hành ở mục 3.

## 2. Hướng dẫn sử dụng nhanh

1. Vào **Tổng quan** để kiểm tra nguồn dữ liệu, số mã và thời điểm snapshot.
2. Vào **Lập phương án**, tìm mã cổ phiếu, xem thông tin, nhập số lượng sở hữu và bấm **Thêm vào danh mục**.
3. Nhập mục tiêu tiền ròng, phí, thuế và mức ưu tiên λ, sau đó bấm **Tính phương án**.
4. Vào **Kết quả & so sánh** để xem A/B/C/P, chi tiết lượng bán, HHI, chi phí và tiền ròng. Bấm **Tính đường đánh đổi λ** nếu cần phân tích bổ sung.
5. Xem **Rủi ro thanh khoản** và **Lịch sử giá** để kiểm tra độ sâu sổ lệnh, ADV20, Sigma20 và dữ liệu lịch sử. Có thể xuất CSV ở các trang tương ứng.

Ví dụ dùng thử (giả định, không phải danh mục khuyến nghị):

| Thông số | Giá trị |
| --- | ---: |
| HPG | 5.000 CP |
| VPB | 4.000 CP |
| ACB | 3.000 CP |
| Mục tiêu tiền ròng | 100.000.000 đồng |
| Phí bán | 0,15% |
| Thuế | 0,10% |
| Mức ưu tiên λ | 0,5 |

Chỉ chọn các mã có snapshot chung hợp lệ. Nếu nút tính bị khóa, kiểm tra số lượng nắm giữ, độ sâu sổ lệnh và điều kiện bán theo lô 100 CP. Nếu mục tiêu vượt khả năng thanh lý, hệ thống báo thiếu hụt thay vì giả định bán được ngoài nguồn lực hiện có.

## 3. Hạ tầng dữ liệu SSI (chỉ dành cho bên vận hành)

Người dùng và giảng viên bỏ qua toàn bộ mục này. Bên vận hành quản lý quyền **Market Data chỉ đọc**, cấu hình khóa ở backend và cung cấp dữ liệu đã xử lý theo phạm vi được phép. Với bản ZIP, mọi phép tính chạy cục bộ trên dữ liệu đã lưu; dữ liệu không tự cập nhật nếu không có hạ tầng kết nối.

Nếu triển khai dịch vụ trực tuyến, Streamlit có thể phục vụ nhiều người dùng qua một máy chủ quản lý tập trung. Máy chủ nhận dữ liệu từ SSI và người dùng chỉ truy cập giao diện qua trình duyệt, không nhập khóa riêng. Cần xác nhận quyền cung cấp dữ liệu cho người dùng, triển khai HTTPS và kiểm soát truy cập trước khi công bố. Phiên bản đồ án hiện tại chưa triển khai máy chủ công khai.

### Cấu hình bảo mật

Trên máy của bên vận hành, trong cùng cửa sổ PowerShell dùng để chạy backend:

```powershell
$env:SSI_API_KEY = "KEY_DO_SSI_CAP"
$env:SSI_API_SECRET = "SECRET_DO_SSI_CAP"
py scripts/ssi_v3_sync.py --check
```

Thay giá trị minh họa bằng khóa của chính người vận hành. Không đưa khóa, secret hoặc token lên GitHub, báo cáo hoặc video demo.

### Khởi tạo kho dữ liệu SSI nếu chưa có

Chạy khi ứng dụng đã dừng:

```powershell
py scripts/ssi_v3_sync.py --catalog
py scripts/record_ssi_v3_ws.py --all-market --minutes 5 --max-mb 64
```

Bộ ghi cần được chạy trong khung thu thập của thị trường. Sau khi nhận quote/trade thật, đối chiếu đơn vị giá và khối lượng với SSI, rồi import file vừa ghi. Ví dụ dưới đây sử dụng hệ số 1 như cấu hình bộ dữ liệu nghiên cứu đã quan sát; phải kiểm tra lại trước khi áp dụng cho nguồn mới:

```powershell
py scripts/import_ssi_ws.py --all-market --append --input data/raw/ssi_ws/TEN_FILE_THUC_TE.jsonl --quote-price-factor 1 --trade-price-factor 1 --volume-factor 1 --history-volume-factor 1
```

Thay `TEN_FILE_THUC_TE.jsonl` bằng tên file do bộ ghi tạo. Import toàn thị trường giới hạn 128 MiB đầu vào mỗi lượt; chia file lớn theo ranh giới dòng JSONL và giữ bản gốc. Dùng `--append` để tích lũy thay vì thay thế snapshot.

Bổ sung OHLCV ngày còn thiếu (ví dụ cho dữ liệu ngày 27/11/2026):

```powershell
py scripts/ssi_market_history.py --missing-book-history --strict-calendar --from-date 01/09/2026 --to-date 26/11/2026 --dry-run
py scripts/ssi_market_history.py --missing-book-history --strict-calendar --from-date 01/09/2026 --to-date 26/11/2026 --delay 2
```

Điều chỉnh khoảng ngày theo ngày snapshot cần phân tích. Nếu token hết hạn, chạy lại script cùng khoảng ngày để tiếp tục từ checkpoint. Không tự nội suy phiên bị thiếu.

### Bật chế độ cập nhật tự động

Chỉ bên vận hành thực hiện sau khi có danh mục và snapshot SSI hợp lệ cùng hệ số quy đổi đã lưu:

```powershell
$env:EXITPLAN_SSI_AUTO = "1"
py -m streamlit run src/app/app.py
```

- Trong khung thu thập 09:15–11:30 và 13:00–14:30 (UTC+7), hệ thống tự nhận bản tin SSI, chuẩn hóa và tích lũy snapshot theo đợt khoảng 60 giây.
- Nghỉ trưa và giai đoạn đầu/cuối phiên sử dụng snapshot gần nhất. Sau 15:15 hoặc ngoài ngày giao dịch, hệ thống bổ sung OHLCV của ngày giao dịch hoàn thành gần nhất; nếu SSI chưa có dữ liệu mới, ghi rõ ngày dữ liệu hiện có.
- Giá đóng cửa chỉ dùng làm tham chiếu, không thay thế sổ lệnh dùng cho mô phỏng thanh lý. Phương án đã tính được gắn với snapshot gốc.
- Không chạy bộ ghi thủ công đồng thời với bộ ghi tự động của dashboard. Chế độ tự động hiện sử dụng lịch năm 2026. Đã ghi nhận nhận và tích lũy dữ liệu phiên 30/11/2026 trên máy tác giả; không đồng nghĩa với kiểm chứng mọi tình huống mất kết nối.

Chi tiết vận hành: [SSI tự động trong ExitPlan](docs/SSI_DASHBOARD_LIVE.md). Tài liệu API: [SSI Developer Portal](https://developers.ssi.com.vn/).

## 4. Phương pháp và chức năng chính

| Phương án | Mục tiêu |
| --- | --- |
| A — Chi phí thấp | Giảm chi phí thanh khoản |
| B — Cân bằng | Chuẩn hóa hai mục tiêu theo khoảng từ nghiệm A/C, kết hợp bằng λ |
| C — Giảm tập trung | Giảm đại lượng đại diện cho mức tập trung |
| P — Theo tỷ lệ | Xấp xỉ thanh lý theo tỷ lệ danh mục |

MILP lựa chọn lượng bán rời rạc theo lô 100 CP, tối đa 12 mã, giới hạn bởi số lượng sở hữu và độ sâu ba mức giá mua quan sát được. Tiền ròng bằng doanh số khớp mô phỏng trừ phí và thuế. HHI được tính sau khi tìm nghiệm; B và C tối ưu đại lượng đại diện cho mức tập trung, không trực tiếp tối ưu HHI. B dùng chuẩn hóa min–max theo hai nghiệm biên A/C: (1−λ)(C−C_A)/(C_C−C_A) + λ(S−S_C)/(S_A−S_C), với S là tổng bình phương giá trị còn lại chia cho bình phương giá trị danh mục ban đầu. Hai nghiệm biên được tối ưu theo thứ tự ưu tiên; khoảng bằng 0 được xử lý riêng, không ép các nghiệm λ phải khác nhau. Giới hạn 16 giây mỗi lần gọi solver, MIP relative gap 1e−8.

ADV20 sử dụng 20 phiên khối lượng giao dịch; Sigma20 sử dụng 20 lợi suất từ 21 giá đóng cửa trước ngày snapshot, có kiểm tra lịch giao dịch. Thiếu dữ liệu hợp lệ được hiển thị rõ thay vì thay bằng giá trị giả.

## 5. Kiểm chứng và tái lập kết quả

Kiểm thử tự động (sau khi launcher đã tạo `.venv`):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Trên macOS/Linux: `./.venv/bin/python -m pytest -q`. Kết quả log máy tác giả không thay thế việc kiểm tra chính gói ZIP trên môi trường người nhận.

Phát lại phương án B trên sổ lệnh SSI đã lưu (phí và thuế dưới đây là giả định nghiên cứu):

```powershell
py scripts/validate_recorded.py --holdings HPG:5000 VPB:4000 ACB:3000 --target 100000000 --fee 0.0015 --tax 0.001 --lambda-weight 0.5 --interval-seconds 60
```

Sao lưu kết quả replay cũ trước khi chạy lại vì script cập nhật tệp kết quả cùng tên. Replay chỉ sử dụng thời điểm có đủ sổ lệnh đồng bộ, không đo tỷ lệ khớp lệnh thật.

**Kiểm chứng sau khi chuẩn hóa mô hình:**

```powershell
py scripts/validate_robustness.py
```

Script chạy trên toàn bộ snapshot SSI đã lưu; có thể thêm `--day 2026-11-30` để chỉ chọn một ngày. Tại mỗi thời điểm hợp lệ, tối ưu A/B/C/P, cố định lượng bán và đánh giá trên sổ lệnh quan sát đầu tiên từ t+60, t+120 hoặc t+300 giây đến thời điểm đó cộng 30 giây, trong cùng phiên. Không tái tối ưu lượng bán khi đánh giá độ trễ, không forward-fill. Báo riêng số cặp đủ dữ liệu, tỷ lệ lượng bán được độ sâu bao phủ, tiền ròng, thiếu hụt và tỷ lệ đạt mục tiêu sau độ trễ; không phải tỷ lệ khớp lệnh thật. Kiểm tra độ nhạy λ (0; 0,25; 0,5; 0,75; 1) và phí (0,05%; 0,15%; 0,30% với tham số mặc định). Xuất `robustness_*.csv`, `robustness_summary.json` và biểu đồ HTML từ kết quả thật. Các tỷ lệ trong CSV là dạng 0–1, trừ coverage_pct/coverage_mean_pct.

**Đối chiếu đơn vị SSI (bên vận hành):**

```powershell
py scripts/audit_ssi_units.py --day 2026-11-30 --online
```

Có thể bỏ `--online` để chỉ so khớp bản tin raw và snapshot đã chuẩn hóa. Chế độ online đọc OHLCV và securitiesSummary, đối chiếu giá/khối lượng và xuất `ssi_unit_audit_20261130.csv`; không sửa hệ số quy đổi hoặc dữ liệu gốc. Tài liệu [Trade/Quote](https://developers.ssi.com.vn/en/docs/api-reference/subscribeUnsubscribeMarketData) ghi rõ Trade p là VND nhưng ví dụ Quote có thang giá 45.45, không mặc định dùng chung một hệ số. [OHLC](https://developers.ssi.com.vn/en/docs/api-reference/data-ohlc) và [securitiesSummary](https://developers.ssi.com.vn/en/docs/api-reference/data-securitiesSummary) hỗ trợ đối chiếu. Cần kiểm tra khối lượng bid trên bảng giá chính thức tại cùng thời điểm trước khi xác nhận đơn vị CP độc lập.

**Mốc thu thập đã ghi nhận đến ngày 30/11/2026:**

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Bản ghi snapshot theo mã và thời điểm | 23.473 |
| Mã có snapshot | 483 |
| Số ngày có sổ lệnh | 2 |
| Dữ liệu OHLCV 1 phút (ACB, HPG, VPB) | 6.740 nến / 10 ngày giao dịch |
| Kiểm thử tự động sau chuẩn hóa (log máy tác giả) | 144 bài đạt, 33 cảnh báo, 25,54 giây |
| Replay cấu hình cơ sở | 99/226 thời điểm hợp lệ; 127 thiếu dữ liệu đồng bộ |
| Kiểm chứng sau độ trễ 60 / 120 / 300 giây | 60 / 57 / 37 cặp hợp lệ; tỷ lệ đạt mục tiêu 100% trên các cặp này |
| Phân tích độ nhạy λ / phí bán | 99 / 97 snapshot chung hợp lệ |

Kết quả replay và so sánh phương án từ mô hình trước khi chuẩn hóa chỉ là mốc lịch sử, phải tính lại trước khi trích dẫn. Dữ liệu OHLCV 10 ngày không tương đương sổ lệnh WebSocket 10 ngày. Không coi tỷ lệ đạt mục tiêu tại thời điểm tối ưu là bằng chứng dự báo độc lập.

## 6. Cấu trúc dự án

```text
ExitPlan/
├── src/
│   ├── app/          # Streamlit, giao diện, biểu đồ, cache
│   ├── ingest/       # SSI REST/WebSocket, chuẩn hóa dữ liệu
│   ├── data/         # Schema, kho dữ liệu, lọc cổ phiếu
│   ├── finance/      # Mô phỏng bán theo độ sâu sổ lệnh
│   └── analytics/    # MILP, ADV20, Sigma20, kiểm chứng
├── scripts/          # Thu thập, import, replay và demo
├── data/             # Dữ liệu lưu cục bộ
├── outputs/          # Bảng kết quả và kiểm tra chất lượng
├── tests/            # Kiểm thử tự động
├── docs/             # Hướng dẫn kỹ thuật
├── requirements.txt
└── README.md
```

Luồng xử lý: **SSI REST/WebSocket → kiểm tra và chuẩn hóa → Parquet → cache → mô hình tài chính/MILP → dashboard và CSV.**

## 7. Giới hạn và sử dụng có trách nhiệm

- Snapshot phản ánh độ sâu ba mức mua tại thời điểm quan sát; không mô hình hóa hàng đợi lệnh, tác động giá động hoặc khớp lệnh thực tế.
- Cập nhật WebSocket theo đợt, không phải bảng giá tick-by-tick liên tục; phụ thuộc quyền SSI, kết nối và chất lượng dữ liệu.
- Hệ số quy đổi giá/khối lượng phải được đối chiếu với nguồn SSI. Mức phí và thuế là giả định người dùng nhập.
- Không trộn dữ liệu thật và dữ liệu giả lập. Không tự dựng sổ lệnh từ OHLCV, không tự tạo dữ liệu thiếu.
- Không chia sẻ dữ liệu thị trường ngoài phạm vi được cấp phép; đối chiếu [điều khoản FastConnect](https://developers.ssi.com.vn/en/term-condition) và thỏa thuận Market Data cụ thể. Cờ đóng gói không phải giấy phép phân phối. Không đưa API Key, Secret hoặc token vào mã nguồn.

**Công cụ phân tích học thuật, không phải khuyến nghị đầu tư.**
