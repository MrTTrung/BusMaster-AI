# Graphify – Lệnh thường dùng

Mọi lệnh dưới đây **đã chạy thật** trên AI Smart Bus (2026-12-16) trừ khi ghi [I].

## 0. Biến môi trường (Git Bash) – đặt một lần mỗi phiên
```bash
GFY="$USERPROFILE/.graphify-venv/Scripts/python.exe"
GOUT="$USERPROFILE/.graphify/ai-smart-bus"          # thư mục chứa graphify-out/
GJ="$GOUT/graphify-out/graph.json"
gfy(){ PYTHONIOENCODING=utf-8 "$GFY" -I -m graphify "$@"; }
```
Chạy từ thư mục gốc dự án. Các lệnh tra cứu luôn cần `--graph "$GJ"` vì graph nằm ngoài repo.
PowerShell: `& "$env:USERPROFILE\.graphify-venv\Scripts\python.exe" -I -m graphify <lệnh> --graph "$env:USERPROFILE\.graphify\ai-smart-bus\graphify-out\graph.json"`.

## 1. Tra cứu chính xác (rẻ nhất, trả `file:line`)
| Lệnh | Dùng khi | Ví dụ đã chạy |
|---|---|---|
| `def NAME` | Định nghĩa nằm ở đâu | `gfy def _ensure_can_process_refund --graph "$GJ"` → `backend/app/services/refund.py:220` |
| `callers NAME [--depth N]` | Ai gọi hàm này | `gfy callers ensure_no_conflict --graph "$GJ"` → booking.py:194, schedule.py:230, trip.py:116/165 |
| `callees NAME` | Hàm này gọi gì | |
| `affected NAME [--depth N]` | **Tác động khi sửa** (duyệt ngược) | `gfy affected ensure_no_conflict --graph "$GJ"` → 11 node trong booking/schedule/trip |
| `importers FILE` | File nào import file này | `gfy importers frontend/src/services/payments.ts --graph "$GJ"` → payments-section.tsx, refunds-section.tsx |
| `outline FILE` | Danh sách symbol + dòng | `gfy outline backend/app/services/refund.py --graph "$GJ" \| grep services/refund` |
| `chain FROM TO` | Đường gọi ngắn nhất | |
| `tests NAME` | Test nào gọi trực tiếp | Với backend thường rỗng vì test đi qua HTTP |

Tên bị trùng sẽ trả exit 3 kèm danh sách. Khi đó viết rõ `Class.method` hoặc `FILE:NAME`:
`gfy callers update_status` → "matches 8 definitions" (booking, driver, payment, price_rule, refund, schedule, trip…).

## 2. Câu hỏi rộng
```bash
gfy query "how is refund status updated" --budget 600 --graph "$GJ"   # BFS, mặc định depth 2, budget 2000 token
gfy query "..." --dfs --graph "$GJ"                                  # lần theo một nhánh
gfy query "..." --seed RefundService --depth 1 --graph "$GJ"         # bắt đầu từ node cụ thể, gọn hơn
```
Output ghi rõ `TRUNCATED: showing 19 of 264 nodes`. Hãy **giảm `--depth` hoặc dùng `--seed`** thay vì tăng budget.

## 3. explain / path
```bash
gfy explain RefundService --graph "$GJ"
#  --> .update_status() [method] [EXTRACTED] refund.py:L129
#  --> Refund [uses] [INFERRED 0.95] refund.py:L73
gfy path "update_refund_status" "RefundService" --undirected --graph "$GJ"
#  update_refund_status() --uses [INFERRED]--> User <--uses [INFERRED]-- RefundService   ← đi qua hub, KHÔNG phải phụ thuộc thật
```
- `explain` cần **label chính xác**. Với file thì dùng `services/refund.py` (không phải `refund.py`) hoặc `path::label`.
- `path` mặc định có hướng. `--undirected` dễ ra đường "giả" qua hub (`User`, `cn()`, `Button`).
- Exit code: 0 = có kết quả, 3 = tên mơ hồ, 4 = không khớp node.

## 4. Tổng quan kiến trúc
```bash
gfy god-nodes --top 10 --graph "$GJ"   # User 221 · cn() 84 · Booking 74 · Trip 65 · Button 64
gfy cycles --graph "$GJ"               # hiện tại: không có import vòng
sed -n 1,20p "$GOUT/graphify-out/GRAPH_REPORT.md"   # chỉ đọc phần đầu
```

## 5. Cập nhật graph (sau khi sửa code)
```bash
gfy extract . --code-only --exclude .agent --exclude .agents --exclude docs/audit --out "$GOUT"   # incremental
gfy cluster-only "$GOUT" --no-viz --no-label                                                     # làm mới GRAPH_REPORT.md
```
- Chạy lại khi không có gì đổi: "202 files cached/unchanged, 0 re-extracted".
- **Không dùng `graphify update .`** trong dự án này: lệnh đó ghi `graphify-out/` vào trong repo.
- Xóa hoặc đổi tên nhiều file làm graph nhỏ đi → cần thêm `--force` (vì có shrink-guard).

## 6. Không dùng trong dự án này (lý do)
| Lệnh | Lý do |
|---|---|
| `graphify claude install`, `install --project`, `hook install` | Ghi vào AGENTS.md/CLAUDE.md, `.claude/settings.json` hoặc git hooks → sửa cấu hình dự án, cần chủ dự án duyệt |
| `extract` không có `--code-only` | Gửi docs tới LLM bên ngoài (tốn tiền, lộ nội dung) |
| `label`, `cluster-only` không có `--no-label` | Gọi LLM để đặt tên community [I: tự dò backend theo API key trong môi trường] |
| `extract --postgres DSN` | Đọc DB. Không được trỏ vào `ai_smart_bus` hay `aura*` |
| `graphify.exe`, `uvx …` | Bị Application Control chặn / chưa cài `uv` |
