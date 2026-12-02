# ExitPlan — Hệ thống hỗ trợ tối ưu hóa thanh lý danh mục cổ phiếu

**Smart Portfolio Exit | Đồ án Gói phần mềm ứng dụng cho tài chính 1**

ExitPlan là ứng dụng hỗ trợ nhà đầu tư cá nhân xây dựng phương án bán cổ phiếu để thu về một khoản tiền ròng mục tiêu, đồng thời cân nhắc chi phí thanh khoản và mức độ tập trung của danh mục còn lại.

Ứng dụng được phát triển bằng Python và Streamlit, sử dụng dữ liệu thị trường từ SSI FastConnect V3 và mô hình tối ưu hóa nguyên tuyến tính hỗn hợp (MILP). ExitPlan phục vụ phân tích và mô phỏng học thuật, không kết nối tài khoản giao dịch, không đặt lệnh thật và không đưa ra khuyến nghị đầu tư.

## 1. Hướng dẫn chạy lần đầu

### Dành cho người nhận đồ án

1. Cài Python 3.11 hoặc 3.12 từ [python.org](https://www.python.org/downloads/). Trên Windows, chọn cài Python Launcher hoặc thêm Python vào PATH.
2. Giải nén gói ZIP đã nộp (tên tệp có thể được đổi theo quy định học phần) vào một thư mục riêng mang tên bài nộp và mở terminal tại thư mục chứa trực tiếp `run_exitplan.py`. ZIP không có lớp thư mục `ExitPlan` trung gian. Không chạy trực tiếp bên trong ZIP.
3. Chạy một lệnh:

**Windows (PowerShell):**

```powershell
py run_exitplan.py
```

**macOS / Linux:**

```bash
python3 run_exitplan.py
```

Launcher tự tạo môi trường `.venv` và cài các thư viện từ `requirements.txt` ở lần đầu (cần Internet để tải thư viện), sau đó mở Streamlit tại **http://localhost:8501**. Các lần sau tái sử dụng môi trường riêng. Không cần API Key SSI để phân tích dữ liệu đã lưu trong bản nghiên cứu có đủ dữ liệu. Việc gửi dữ liệu thật cho người nhận chỉ thực hiện sau khi xác nhận quyền chia sẻ. Nếu thiếu một trong ba tệp SSI bắt buộc, launcher báo thiếu dữ liệu; không tự chuyển sang dữ liệu giả lập. Chỉ chạy `--demo` trong bản sao sạch khi chủ đích thử dữ liệu giả lập. Mặc định launcher tắt kết nối API để tái lập kết quả offline; dữ liệu được đọc theo đường dẫn tương đối trong thư mục dự án, không phụ thuộc máy người thực hiện đồ án. Nhấn Ctrl+C để dừng.

Nếu Linux chưa có mô-đun venv, cài gói Python venv phù hợp với bản phân phối. Nếu cần cài lại thư viện, thêm `--reinstall` vào lệnh launcher.

### Nếu chỉ tải mã nguồn từ GitHub

```powershell
git clone https://github.com/nhuhuynh-dang/ExitPlan.git
cd ExitPlan
```

GitHub không chứa đầy đủ dữ liệu SSI cục bộ. Để chạy bằng dữ liệu thực, dùng gói nghiên cứu do bên vận hành chuẩn bị cho mục đích chấm bài, nếu quyền chia sẻ dữ liệu đã được xác nhận. Người dùng không cần tự khởi tạo SSI. Ba tệp tối thiểu là:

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

## 3. Hạ tầng dữ liệu SSI

ExitPlan sử dụng SSI FastConnect V3 (Market Data, chỉ đọc). Bản chạy cục bộ đọc dữ liệu đã lưu; cập nhật trực tuyến chỉ dành cho bên vận hành có thông tin xác thực và quyền phù hợp. Bản ZIP không tự đồng bộ với máy tác giả.

Chi tiết: [Hướng dẫn vận hành SSI](docs/SSI_OPERATOR_GUIDE.md) · [Cơ chế cập nhật tự động](docs/SSI_DASHBOARD_LIVE.md).

## 4. Phương pháp và chức năng chính

| Phương án | Mục tiêu |
| --- | --- |
| A — Chi phí thấp | Giảm chi phí thanh khoản |
| B — Cân bằng | Chuẩn hóa hai mục tiêu theo khoảng từ nghiệm A/C, kết hợp bằng λ |
| C — Giảm tập trung | Giảm đại lượng đại diện cho mức tập trung |
| P — Theo tỷ lệ | Xấp xỉ thanh lý theo tỷ lệ danh mục |

MILP lựa chọn lượng bán rời rạc theo lô 100 CP, tối đa 12 mã, giới hạn bởi số lượng sở hữu và độ sâu ba mức giá mua quan sát được. Tiền ròng bằng doanh số khớp mô phỏng trừ phí và thuế. HHI được tính sau khi tìm nghiệm; B và C tối ưu đại lượng đại diện cho mức tập trung, không trực tiếp tối ưu HHI. B dùng chuẩn hóa min–max theo hai nghiệm biên A/C: (1−λ)(C−C_A)/(C_C−C_A) + λ(S−S_C)/(S_A−S_C), với S là tổng bình phương giá trị còn lại chia cho bình phương giá trị danh mục ban đầu. Hai nghiệm biên được tối ưu theo thứ tự ưu tiên; khoảng bằng 0 được xử lý riêng, không ép các nghiệm λ phải khác nhau. Giới hạn 16 giây mỗi lần gọi solver, MIP relative gap 1e−8.

Script `ssi_market_history.py` lưu tiến độ theo mã và tự xác thực lại một lần cho yêu cầu REST gặp lỗi 401; nếu 401 vẫn tiếp diễn, hoặc gặp 403/429, script dừng an toàn. Không ghi khóa bí mật vào dữ liệu.

ADV20 sử dụng 20 phiên khối lượng giao dịch; Sigma20 sử dụng 20 lợi suất từ 21 giá đóng cửa trước ngày snapshot, có kiểm tra lịch giao dịch. Thiếu dữ liệu hợp lệ được hiển thị rõ thay vì thay bằng giá trị giả.

## 5. Kiểm chứng và tái lập kết quả

Kiểm thử tự động (sau khi launcher đã tạo `.venv`):

```powershell
.\.venv\Scripts\python.exe -m pytest -q --junitxml=outputs/tables/test_results.xml
```

Trên macOS/Linux: `./.venv/bin/python -m pytest -q --junitxml=outputs/tables/test_results.xml`. Báo cáo XML được đọc tại trang Kiểm chứng. Kết quả log máy tác giả không thay thế việc kiểm tra chính gói ZIP trên môi trường người nhận.

Phát lại phương án B trên sổ lệnh SSI đã lưu (phí và thuế dưới đây là giả định nghiên cứu):

```powershell
py scripts/validate_recorded.py --holdings HPG:5000 VPB:4000 ACB:3000 --target 100000000 --fee 0.0015 --tax 0.001 --lambda-weight 0.5 --interval-seconds 60 --through 2026-12-02 --out outputs/tables/replay_final
```

Lệnh ghi kết quả vào thư mục riêng, chốt dữ liệu đến 02/12/2026 và lưu thời điểm chạy theo giờ Việt Nam. Replay chỉ sử dụng các thời điểm có đủ sổ lệnh đồng bộ, không đo tỷ lệ khớp lệnh thật. Lần chạy lịch sử ngày 01/12/2026 trên dữ liệu chốt 30/11 xác nhận 99/226 thời điểm hợp lệ, phiên bản `payoff_minmax_v1`; không dùng số liệu này thay cho bộ kiểm chứng cuối kỳ.

**Kiểm chứng sau khi chuẩn hóa mô hình:**

```powershell
py scripts/validate_robustness.py --out outputs/tables/robustness_final
```

Script chạy trên toàn bộ snapshot SSI đã lưu; có thể thêm `--day 2026-11-30` để chỉ chọn một ngày. Tại mỗi thời điểm hợp lệ, tối ưu A/B/C/P, cố định lượng bán và đánh giá trên sổ lệnh quan sát đầu tiên từ t+60, t+120 hoặc t+300 giây đến thời điểm đó cộng 30 giây, trong cùng phiên. Không tái tối ưu lượng bán khi đánh giá độ trễ, không forward-fill. Báo riêng số cặp đủ dữ liệu, tỷ lệ lượng bán được độ sâu bao phủ, tiền ròng, thiếu hụt và tỷ lệ đạt mục tiêu sau độ trễ; không phải tỷ lệ khớp lệnh thật. Kiểm tra độ nhạy λ (0; 0,25; 0,5; 0,75; 1) và phí (0,05%; 0,15%; 0,30% với tham số mặc định). Xuất `robustness_*.csv`, `robustness_summary.json` và biểu đồ HTML từ kết quả thật. Các tỷ lệ trong CSV là dạng 0–1, trừ coverage_pct/coverage_mean_pct.

**Kiểm tra bổ sung độ sâu và sức chịu đựng:**

```powershell
py scripts/audit_depth_stress.py --baseline outputs/tables/robustness_final --out outputs/tables/depth_stress_final
```

Script đọc bộ robustness đã lưu, đo tỷ lệ lượng bán B được bao phủ ở bid 1 và thử mục tiêu 230/250 triệu đồng trên cùng danh mục. Kết quả được lưu riêng; việc chia sẻ dữ liệu và kết quả tuân theo phạm vi cấp phép của nhà cung cấp.

**Đối chiếu đơn vị SSI (bên vận hành):**

```powershell
py scripts/audit_ssi_units.py --day 2026-11-30 --online
```

Có thể bỏ `--online` để chỉ so khớp bản tin raw và snapshot đã chuẩn hóa. Chế độ online đọc OHLCV và securitiesSummary, đối chiếu giá/khối lượng và xuất `ssi_unit_audit_20261130.csv`; không sửa hệ số quy đổi hoặc dữ liệu gốc. Tài liệu [Trade/Quote](https://developers.ssi.com.vn/en/docs/api-reference/subscribeUnsubscribeMarketData) ghi rõ Trade p là VND nhưng ví dụ Quote có thang giá 45.45, không mặc định dùng chung một hệ số. [OHLC](https://developers.ssi.com.vn/en/docs/api-reference/data-ohlc) và [securitiesSummary](https://developers.ssi.com.vn/en/docs/api-reference/data-securitiesSummary) hỗ trợ đối chiếu. Cần kiểm tra khối lượng bid trên bảng giá chính thức tại cùng thời điểm trước khi xác nhận đơn vị CP độc lập.

**Mốc kiểm chứng cuối kỳ đến ngày 02/12/2026:**

| Chỉ tiêu | Kết quả |
| --- | ---: |
| Bản ghi snapshot theo mã và thời điểm | 48.340 |
| Mã có snapshot | 546 |
| Số ngày có sổ lệnh (27, 30/11; 01, 02/12) | 4 |
| OHLCV 1 phút (ACB, HPG, VPB), bộ lịch sử trước đó | 6.740 nến / 10 ngày giao dịch |
| OHLCV ngày: mã có lịch sử trong tập snapshot | 546 |
| Mã đủ ADV20 và Sigma20 theo lịch giao dịch | 456/546 (83,52%); 76 thiếu phiên, 14 chưa đủ mới |
| Kiểm thử tự động trên máy tác giả | 150/150 đạt; 33 cảnh báo; 9,31 giây |
| Kiểm chứng cấu hình cơ sở (`payoff_minmax_v1`) | 237/667 thời điểm hợp lệ; 430 thiếu dữ liệu đồng bộ; 0 lỗi tối ưu |
| Kiểm chứng sau độ trễ 60 / 120 / 300 giây | 160 / 161 / 114 cặp hợp lệ |
| Phân tích độ nhạy λ / phí bán | 237 / 233 snapshot chung hợp lệ |

Nguồn: kết quả `robustness_final` và `depth_stress_final` trên máy tác giả ngày 02/12/2026, snapshot thực nghiệm cuối cùng 14:27:25 (UTC+7). Phương án B duy trì mục tiêu trên toàn bộ các cặp hợp lệ; A có trường hợp hụt tiền dù lượng bán được bao phủ. Tỷ lệ này không phải xác suất khớp lệnh, và chỉ 237/667 thời điểm đủ điều kiện tối ưu. Bốn thời điểm không có kết quả chung ở mọi mức phí nên không thuộc mẫu độ nhạy phí. Kiểm tra stress cho thấy mục tiêu lớn có thể không duy trì sau độ trễ hoặc vượt khả năng thanh lý; trường hợp không khả thi không được coi là lỗi solver. Không khái quát kết quả sang mọi cổ phiếu hay điều kiện thị trường. Dữ liệu OHLCV 10 ngày không tương đương sổ lệnh 10 ngày. Các bảng replay cũ là kết quả lịch sử; ưu tiên bộ kết quả cuối kỳ để đối chiếu báo cáo. Không coi tỷ lệ đạt mục tiêu tại thời điểm tối ưu là bằng chứng dự báo độc lập.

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
