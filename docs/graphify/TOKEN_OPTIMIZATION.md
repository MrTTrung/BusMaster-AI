# Tối ưu token khi làm việc với AI Smart Bus

## 1. Thứ tự ưu tiên nguồn thông tin (rẻ → đắt)
| # | Nguồn | Chi phí xấp xỉ |
|---|---|---|
| 1 | Đã có trong context của phiên (đã đọc, kết quả tool trước đó) | 0, **không đọc lại** |
| 2 | `gfy def/callers/importers/affected/outline` | Vài dòng `file:line` |
| 3 | `gfy explain X` / `gfy query … --budget 600 --depth 1` | Khoảng 300–800 token |
| 4 | `Read` file có `offset/limit` đúng vùng được chỉ | Theo số dòng |
| 5 | `grep -n` có giới hạn thư mục/glob và `head` | Nhỏ nếu được lọc |
| 6 | `GRAPH_REPORT.md`, chỉ đọc vài section bằng `sed -n` | Cả file 429 dòng |
| 7 | Đọc nguyên file lớn / tài liệu dài | Đắt, đọc cuối cùng |
| ✗ | `graph.json` (khoảng 2,9 MB) | **Cấm nạp vào context.** Chỉ truy vấn qua CLI hoặc script Python in ra kết quả tóm tắt |

## 2. Tránh đọc thừa
- Không đọc lại file vừa `Edit`/`Write`, vì tool đã báo lỗi nếu thao tác thất bại.
- Không đọc lại tài liệu đã đọc trong phiên nếu nội dung vẫn đủ dùng.
- Tài liệu dài (`BUSINESS_ANALYSIS.md`, `API_INTEGRATION_CONTRACT.md`): `grep -n "^#"` để lấy mục lục, rồi đọc đúng section.
- Output lệnh: luôn `| head`/`| tail`/`| grep`. Test chạy `-q` và chỉ xem phần tóm tắt.
- Không quét lại toàn repo để "chắc ăn". Hỏi graph trước, grep có phạm vi sau.

## 3. Tránh trùng lặp context
- Mỗi sự thật chỉ cần một lần: đã có `file:line` thì đọc vùng đó, không đọc cả file.
- Gộp nhiều tra cứu độc lập vào một lệnh shell hoặc chạy song song.
- Subagent khởi động "lạnh" và tốn context gấp đôi. Chỉ dùng khi người dùng yêu cầu.

## 4. Khi nào BẮT BUỘC đọc source thật
- Ngay trước khi sửa: luôn đọc vùng code sẽ sửa (graph chỉ là bản đồ).
- Khi quan hệ là `INFERRED`, hoặc `path` đi qua hub (`User`, `cn()`, `Button`, `Booking`, `Trip`).
- Khi graph trả rỗng hoặc ít (lời gọi qua instance, qua HTTP, import động).
- Logic nghiệp vụ nhạy cảm: RBAC, thanh toán/hoàn tiền, chống trùng lịch xe/tài xế, AI confirm.
- Graph cũ hơn HEAD hoặc có thay đổi chưa commit.

## 5. Báo cáo ngắn
- Câu hỏi đơn giản thì trả lời vài dòng.
- Báo cáo task: file thay đổi, kết quả test, rủi ro/việc còn lại. Không chép lại code đã có trong diff.
