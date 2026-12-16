# Graphify – Quy trình làm việc thực tế

Lệnh viết tắt (`gfy`, `$GJ`, `$GOUT`) định nghĩa ở [GRAPHIFY_COMMANDS.md §0](GRAPHIFY_COMMANDS.md).

## 1. Đầu phiên mới (khoảng 5 bước, rẻ)
1. Đọc `AGENTS.md` (quy tắc dự án). Dự án chưa có `CLAUDE.md`.
2. Đọc [CLAUDE_WORKING_RULES.md](CLAUDE_WORKING_RULES.md) (một trang).
3. **Kiểm tra graph còn mới không**:
   ```bash
   git rev-parse --short HEAD; grep -m1 "Built from commit" "$GOUT/graphify-out/GRAPH_REPORT.md"
   git status --porcelain -- backend/app frontend/src | head
   ```
   Commit khác nhau, hoặc có thay đổi chưa commit trong code → chạy cập nhật (§3). Mất khoảng vài giây vì chạy incremental.
4. Chỉ đọc tài liệu kiến trúc khi task cần: `docs/ARCHITECTURE.md`, `docs/API_INTEGRATION_CONTRACT.md` (hợp đồng API), `docs/BUSINESS_ANALYSIS.md` (nghiệp vụ, đọc theo section).
5. Bắt đầu task theo §2.

## 2. Trước khi sửa code
```
câu hỏi → graphify (def/callers/affected/importers/query) → đọc ĐÚNG các dòng được chỉ → kiểm chứng → sửa
```
| Tình huống | Lệnh |
|---|---|
| Sửa hàm dùng chung (vd. `trip_guard.ensure_no_conflict`) | `affected NAME --depth 2` + `callers NAME`, rồi grep xác nhận |
| Sửa service/types frontend (vd. `services/payments.ts`) | `importers FILE` |
| Sửa model/schema backend | `explain Model`, `importers` file model, rồi grep tên field |
| Chưa biết tính năng nằm đâu | `query "<câu hỏi>" --budget 600 --depth 1` |
| Luồng frontend → API → service | Graph **không** nối qua HTTP: tìm URL trong `services/*.ts`, sau đó grep endpoint trong `backend/app/api/v1/endpoints/` |

**Luôn grep xác nhận** khi graph trả rỗng hoặc ít kết quả. Graph bỏ sót lời gọi qua instance module-level (`refund_service.update_status`), xem [GRAPHIFY_OVERVIEW.md §8](GRAPHIFY_OVERVIEW.md).

## 3. Sau khi sửa code
```bash
gfy extract . --code-only --exclude .agent --exclude .agents --exclude docs/audit --out "$GOUT"
gfy cluster-only "$GOUT" --no-viz --no-label     # chỉ khi cần GRAPH_REPORT.md mới
```
Sau đó test như quy định của dự án. Pytest **chỉ chạy** với `TEST_DATABASE_URL` trỏ tới `ai_smart_bus_test`; frontend chạy `tsc` + `build`.

## 4. Quy trình gói gọn cho một task
1. Đọc AGENTS.md + rules (đã nhớ trong phiên thì bỏ qua).
2. Kiểm graph mới hay cũ (§1.3).
3. Query module liên quan (§2).
4. Đọc **chỉ** các file/dòng được chỉ ra.
5. Làm task.
6. Cập nhật graph (§3) → chạy test → báo cáo ngắn (file thay đổi, kết quả test).

## 5. Bảo trì
- Graph nằm ngoài repo (`%USERPROFILE%\.graphify\ai-smart-bus`) nên không bao giờ bị commit nhầm.
- Muốn build lại sạch: thêm `--force` vào lệnh extract.
- Nâng cấp Graphify: `"$GFY" -m pip install -U graphifyy` rồi `extract --force` (schema cache có thể đổi). Nên đọc CHANGELOG trước.
- Gỡ: xóa `%USERPROFILE%\.graphify-venv` và `%USERPROFILE%\.graphify\ai-smart-bus`.
