# Quy tắc làm việc cho Claude Code (AI Smart Bus + Graphify)

Ưu tiên: `AGENTS.md` > yêu cầu của chủ dự án > tài liệu này.

## Quy tắc
1. **Query Graphify trước khi tìm trong toàn bộ source**: `def`, `callers`, `importers`, `affected`, `query --budget 600`.
2. **Chỉ đọc file liên quan**, và đúng vùng dòng graph chỉ ra.
3. **Trước khi sửa thành phần dùng chung**, phải truy vết phụ thuộc bằng `affected` + `callers` + `importers`, sau đó grep xác nhận.
4. **Không tin hoàn toàn `INFERRED`**. Đường đi qua hub (`User`, `cn()`, `Button`) không phải là phụ thuộc thật.
5. **Kiểm tra source thật trước khi chỉnh sửa**. Graph trả rỗng không có nghĩa là "không có ai dùng" (graph bỏ sót lời gọi qua instance và qua HTTP).
6. **Không đọc lại tài liệu đã đủ thông tin** trong phiên.
7. **Không viết báo cáo dài khi câu trả lời ngắn là đủ.**
8. **Không nạp `graph.json` vào context.**
9. Graph cũ hơn HEAD thì cập nhật (`extract --code-only --out "$GOUT"`) trước khi tin kết quả.
10. Không chạy `graphify claude install`, `hook install`, `update .` hay extract có LLM nếu chưa được chủ dự án duyệt.

## Bắt đầu phiên mới
`AGENTS.md` → file này → kiểm graph mới/cũ → query module → đọc source liên quan → làm task → cập nhật graph + test → báo cáo ngắn.
Lệnh: [GRAPHIFY_COMMANDS.md](GRAPHIFY_COMMANDS.md) · Quy trình: [GRAPHIFY_WORKFLOW.md](GRAPHIFY_WORKFLOW.md) · Token: [TOKEN_OPTIMIZATION.md](TOKEN_OPTIMIZATION.md).
