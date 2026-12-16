# Graphify – Tổng quan

> Nguồn: đọc trực tiếp repo `Graphify-Labs/graphify` (commit `27692dd`, package `graphifyy` 0.9.130) và chạy thử trên AI Smart Bus ngày 2026-12-16.
> Ký hiệu: **[V]** = đã kiểm chứng từ source/chạy thật · **[I]** = suy luận, chưa kiểm chứng.

## 1. Graphify là gì
Thư viện Python + skill cho trợ lý AI. Nó biến một thư mục (code, docs, ảnh…) thành **knowledge graph** để truy vấn thay vì đọc/grep toàn bộ source. [V]

- Package PyPI: `graphifyy` (hai chữ y). Lệnh CLI: `graphify`. Python >=3.11.5,<3.15. [V]
- Phụ thuộc chính: `networkx` (graph), `tree-sitter` + grammar từng ngôn ngữ (AST), `rapidfuzz` (khớp tên), `numpy`, `pyyaml`. [V]
- Phân cụm: Leiden nếu cài extra `leiden`, nếu không thì Louvain của networkx. [V]

## 2. Pipeline
```
detect() → extract() → build() → cluster() → analyze.* → report.generate() → export.to_*()
```
| Module | Vai trò |
|---|---|
| `detect.py` | Quét thư mục, phân loại file (code/docs/papers/images), tôn trọng `.gitignore`, `.graphifyignore`, `--exclude` [V] |
| `extract.py` + `extractors/` | **AST** bằng tree-sitter cho code (miễn phí, cục bộ). **Semantic** bằng LLM cho docs/ảnh (tốn token, cần API key) [V] |
| `build.py` | Gộp các extraction thành `networkx.Graph` [V] |
| `cluster.py` | Tạo community (các nhóm module liên quan) [V] |
| `analyze.py` | god nodes (hub), kết nối bất ngờ, import cycles, graph diff [V] |
| `report.py` | Sinh `GRAPH_REPORT.md` [V] |
| `export.py` | `graph.json`, `graph.html`, Obsidian, SVG, GraphML, Cypher… [V] |
| `cache.py`, `manifest.json` | Cache theo hash nội dung → chạy lại chỉ trích xuất file đã đổi [V] |
| `serve.py` | MCP server (`graphify-mcp`) cho agent [V] |
| `security.py` | Kiểm URL, giới hạn path graph trong `graphify-out/`, làm sạch label [V] |

## 3. Quan hệ: EXTRACTED / INFERRED / AMBIGUOUS
| Nhãn | Ý nghĩa | Mức tin cậy |
|---|---|---|
| `EXTRACTED` | Có thật trong source: import, gọi hàm trực tiếp, `contains`, `method` | Cao, nhưng vẫn kiểm lại trước khi sửa |
| `INFERRED` | Suy ra (lượt call-graph thứ hai, dùng kiểu, đồng xuất hiện). Có `confidence_score` | **Chỉ là gợi ý**, bắt buộc kiểm source |
| `AMBIGUOUS` | Không chắc, được đánh dấu trong report | Không dùng để ra quyết định |

Thực tế trên AI Smart Bus [V]: 6.558 EXTRACTED, 420 INFERRED, 0 AMBIGUOUS. Ví dụ INFERRED gây hiểu lầm: `path --undirected` từ `update_refund_status` tới `RefundService` đi qua hub `User` (hai cạnh `uses`), nên trông như có liên hệ trực tiếp dù thực ra không có.

## 4. Cấu trúc `graph.json` [V]
```json
{ "directed": false, "multigraph": false,
  "graph": {"schema_version": 1, "graphify_version": "0.9.130"},
  "nodes": [ {"id", "label", "source_file", "source_location": "L43",
              "community", "community_name", "file_type", "_origin": "ast", ...} ],
  "links": [ {"source", "target", "relation", "confidence", "confidence_score",
              "source_file", "source_location", "weight", "context", ...} ],
  "hyperedges": [], "built_at_commit": "<sha>" }
```
- Các relation hay gặp: `calls`, `contains`, `imports_from`, `imports`, `references`, `uses`, `method`, `inherits`, `indirect_call`, `rationale_for` (docstring hoặc comment giải thích code).
- File ghi `"directed": false` nhưng **thứ tự source→target là hướng thật**. Muốn tự đọc bằng Python thì dùng `graphify.paths.load_node_link_graph()`, không dùng `json_graph.node_link_graph()` thô.
- Kích thước: khoảng 2,9 MB cho 2.182 node. **Không bao giờ nạp nguyên file này vào context.**

## 5. `GRAPH_REPORT.md` [V]
Gồm: tóm tắt (số node/edge/community, tỉ lệ EXTRACTED/INFERRED), **Graph Freshness** (commit lúc build, để so với `git rev-parse HEAD`), danh sách community, god nodes, kết nối bất ngờ, câu hỏi gợi ý. Bản hiện tại dài 429 dòng; chỉ đọc khi cần nhìn tổng thể kiến trúc.

## 6. Tích hợp Claude Code [V]
- Plugin (`.claude-plugin/plugin.json`): skill `/graphify`, hooks, MCP server `graphify-mcp`.
- Hooks (`hooks/hooks.json`): `PreToolUse` cho `Bash|Grep` và `Read|Glob` chạy `graphify hook-guard`, nhắc agent query graph trước khi grep hoặc đọc file. `SessionStart(compact)` reset bộ đếm nhắc nhở. Mặc định chỉ nhắc (soft). `--strict` thì chặn.
- `graphify claude install` **ghi một section vào CLAUDE.md/AGENTS.md và vào `.claude/settings.json`**. Dự án này **không chạy lệnh đó** vì nó sửa tài liệu và cấu hình dự án. Quy tắc tương đương được viết tay trong [CLAUDE_WORKING_RULES.md](CLAUDE_WORKING_RULES.md).
- Skill `/graphify` (`skills/graphify/SKILL.md`, 836 dòng) điều phối: phát hiện file → AST → subagent semantic → build → cluster → đặt tên community. Có "fast path": nếu đã có `graph.json` thì query luôn, không build lại.

## 7. Thiết lập trên máy này [V]
| Mục | Giá trị |
|---|---|
| Cài đặt | venv riêng `%USERPROFILE%\.graphify-venv` (Python 3.11.9), `graphifyy==0.9.130`; không đụng venv của dự án |
| Cách gọi | `python -m graphify …`. **`graphify.exe` bị Windows Application Control chặn**, nên hook/plugin gọi `graphify`/`uvx` sẽ không chạy được trên máy này |
| Graph | `%USERPROFILE%\.graphify\ai-smart-bus\graphify-out\` (**ngoài repo**: không thêm file vào git) |
| Chế độ | `--code-only` (AST, không gọi LLM, không gửi code ra ngoài) |
| Kết quả | 202 file code, 2.182 node, 6.978 edge, 96 community, build khoảng 37 giây |
| Không có | `uv`/`pipx`, `ripgrep` (nên `callers` bỏ bước rg cross-check), tên community (dùng `--no-label`, để "Community N") |

## 8. Giới hạn đã thấy trên repo này [V]
- **Gọi qua instance module-level** (`refund_service.update_status(...)` trong endpoint) **không được nối** → `callers` trả rỗng. Phải xác nhận bằng grep.
- **Ranh giới HTTP frontend ↔ backend không có cạnh**: không có `path` từ `refunds-section.tsx` tới `RefundService`. Hãy tra theo URL trong `docs/API_INTEGRATION_CONTRACT.md`.
- `tests NAME` không thấy test backend vì test gọi qua HTTP client (`TestClient`), không gọi trực tiếp hàm.
- `outline <file>` có thể liệt kê mọi file trùng tên (`models/`, `repositories/`, `schemas/`, `services/refund.py`). Lọc bằng `| grep services/refund`.
- `--code-only` bỏ qua Markdown, nên `section` và docs không có trong graph.
