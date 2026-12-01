# Hướng dẫn vận hành SSI FastConnect V3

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
- Không chạy bộ ghi thủ công đồng thời với bộ ghi tự động của dashboard. Chế độ tự động hiện sử dụng lịch năm 2026. Đã ghi nhận và tích lũy dữ liệu phiên 30/11/2026 trên máy tác giả; không đồng nghĩa với kiểm chứng mọi tình huống mất kết nối.

Chi tiết vận hành: [SSI tự động trong ExitPlan](docs/SSI_DASHBOARD_LIVE.md). Tài liệu API: [SSI Developer Portal](https://developers.ssi.com.vn/).


### macOS/Linux

Thiết lập `SSI_API_KEY` và `SSI_API_SECRET` bằng biến môi trường shell riêng, không commit khóa. Dùng `python3` thay `py` hoặc `./.venv/bin/python` khi đã tạo môi trường. Chạy `python3 run_exitplan.py --live` khi kho dữ liệu đã được khởi tạo.
