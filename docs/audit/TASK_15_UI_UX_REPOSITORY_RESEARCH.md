# TASK 15 – Nghiên cứu repository UI/UX cho AI Smart Bus

- **Ngày nghiên cứu:** 15/12/2026
- **Deadline sản phẩm:** 17/12/2026
- **Phạm vi:** Chỉ nghiên cứu và báo cáo. Không sửa source code, không đổi `package.json`, không cài package, không commit.
- **Branch tại thời điểm nghiên cứu:** `feature/frontend-integration`, giữ nguyên ba file auth đang sửa dở.

### Phương pháp

- Với mỗi repository, tải metadata, toàn bộ cây thư mục và README qua GitHub API công khai.
- Đọc SKILL.md chính của từng repo. Đọc thêm tài liệu phụ khi cần: spec của design.md, LICENSE của react-bits và canvas-ui, cheatsheet của Emil, template dashboard của open-design.
- Với các skill đã có trong dự án, so sánh từng dòng với bản upstream, bỏ qua khác biệt CRLF.
- Chạy thử công cụ tìm kiếm của UI/UX Pro Max đã cài.
- Quét mã frontend để đánh giá 13 khu vực giao diện.

### Giới hạn

- **Chưa chạy ứng dụng trong trình duyệt.** Mục 9 đánh giá dựa trên mã nguồn, chưa có ảnh chụp màn hình. Cần kiểm tra trực quan trước khi sửa giao diện.
- Không clone toàn bộ repo. Các repo lớn (open-design khoảng 16.800 file, react-bits khoảng 10.800 file) chỉ được đọc theo cây thư mục, README, SKILL.md và một số file mẫu.

---

## 1. Tóm tắt 12 repository

| # | Repository | Bản chất | Công nghệ chính | Giấy phép |
|---|---|---|---|---|
| 1 | nextlevelbuilder/ui-ux-pro-max-skill | Skill "design intelligence". Dữ liệu CSV gồm 80 style, 194 palette, 74 cặp font, 141 UX guideline, 25 loại chart, 22 stack. Có bộ tìm kiếm BM25 và bộ sinh design system. | Python 3 (không cần thư viện ngoài), có CLI Node | MIT |
| 2 | VoltAgent/awesome-design-md | Bộ sưu tập DESIGN.md (134 thư mục) phân tích design system của các thương hiệu như Linear, Stripe, SAP, IBM… | Markdown | MIT |
| 3 | nexu-io/open-design | Workspace thiết kế dùng AI: ứng dụng desktop, daemon, MCP, hơn 100 skill, 151 design system, template dashboard, slide và video. | TypeScript monorepo, Electron | Apache-2.0 |
| 4 | Leonxlnx/taste-skill | Skill "design-taste-frontend" để dựng website công ty theo chuẩn figma.com/x.ai, kèm script kiểm tra trên trình duyệt thật. | Node 22+, Chrome, ffmpeg tùy chọn | MIT |
| 5 | pbakaus/impeccable | Skill gồm 24 lệnh (critique, audit, polish, harden, layout, typeset…), bộ dò "AI slop" với 63 rule xác định, có chế độ live và hook. | Engine Rust dạng binary, CLI `npx impeccable` | Apache-2.0 |
| 6 | DavidHDev/react-bits | Hơn 215 component animation cho React (text, background, micro…), mỗi component có 4 biến thể JS/TS × CSS/Tailwind, cài qua shadcn registry. | React, một số component dùng motion, gsap, three, ogl, matter-js | **MIT + Commons Clause** |
| 7 | emilkowalski/skills | 22 skill về design engineering và animation của Emil Kowalski (tác giả Sonner, từng làm ở Vercel và Linear). | Markdown | MIT |
| 8 | nutlope/hallmark | Skill chống "AI slop" cho trang mới: 50 theme, bộ quy tắc "Floor" bắt buộc, `sloplint` chạy trên trình duyệt. | Node 18+, puppeteer-core tùy chọn | MIT |
| 9 | google-labs-code/design.md | Đặc tả định dạng DESIGN.md (token YAML + phần giải thích) và CLI `lint`/`diff` có kiểm tra tương phản WCAG. | TypeScript, npm `@google/design.md` | Apache-2.0 |
| 10 | greensock/gsap-skills | 8 skill chính thức của GSAP: core, timeline, scrolltrigger, plugins, utils, react, frameworks, performance. | Markdown, hướng dẫn thư viện GSAP | MIT |
| 11 | oso95/scroll-world | Skill dựng landing page 3D, cuộn để "bay qua thế giới", dùng video sinh bằng AI. | Monid/Higgsfield CLI **có trả phí**, ffmpeg, Python Pillow | MIT |
| 12 | DavidHDev/canvas-ui | 38 hiệu ứng canvas WebGL/WebGPU (Liquid, Glass, Shatter…). Một số cần API HTML-in-canvas của Chrome 157. | WebGL2/GLSL, WebGPU (vgpu), three | **MIT + Commons Clause** |

## 2. Kết quả truy cập

**Truy cập thành công cả 12/12 repository**, tất cả ở nhánh `main`, cây thư mục đầy đủ (không bị cắt).

| Repository | README | SKILL.md / tài liệu chính đã đọc | Số file trong cây |
|---|---|---|---|
| ui-ux-pro-max-skill | ✅ | `.claude/skills/ui-ux-pro-max/SKILL.md`, `design-system/SKILL.md`; chạy thử bản đã cài | 930 |
| awesome-design-md | ✅ | `design-md/linear.app/DESIGN.md`, cấu trúc 134 mục | 360 |
| open-design | ✅ | `design-templates/dashboard/SKILL.md` | 16.822 |
| taste-skill | ✅ | `skills/taste-skill/SKILL.md` | 1.813 |
| impeccable | ✅ | `.agent/skills/impeccable/SKILL.md` (v4.13.16), so sánh với bản đã cài | 5.926 |
| react-bits | ✅ | `LICENSE.md`, `package.json`, mã nguồn `CountUp`, `AnimatedList` | 10.830 |
| emilkowalski/skills | ✅ | `emil-design-eng`, `pick-ui-library`, `break-ui`, `ui-cheatsheet.md` | 65 |
| hallmark | ✅ | `skills/hallmark/SKILL.md` (v2.0.0) | 1.012 |
| design.md | ✅ | `docs/spec.md` | 167 |
| gsap-skills | ✅ | 8 SKILL.md, so sánh với 7 skill đã cài | 66 |
| scroll-world | ✅ | `skills/scroll-world/SKILL.md` | 15 |
| canvas-ui | ✅ | `LICENSE.md` | 796 |

## 3. Những kỹ thuật quan trọng học được

### 3.1 Quy trình thiết kế và review

- **Phân loại giao diện theo "mode"** (Impeccable). AI Smart Bus admin thuộc mode **Operate**: người dùng đến để hoàn thành công việc. Ở mode này, ưu tiên khả năng quét nhanh, sự nhất quán và đúng ngữ cảnh sử dụng. "Tham vọng thể hiện bằng độ chính xác và sự tiết chế", không phải bằng hiệu ứng. Trang khách đặt xe thuộc mode **Persuade**.
- **"Refinement preserves; redesign replaces"** (Impeccable). Khi tinh chỉnh, giữ nguyên nhận diện, hành vi, nội dung và mọi thứ ngoài phạm vi. Nguyên tắc này khớp với yêu cầu không redesign tùy tiện.
- **Review có điểm số và mức ưu tiên.** `critique` chấm theo heuristic usability. `audit` xếp lỗi theo P0 (chặn) đến P3 (đánh bóng).
- **Kiểm tra bằng dữ liệu xấu nhất** (Emil `break-ui`): tên rất dài, email lạ, tên một chữ cái, số rất lớn, danh sách rỗng, nhãn dài. Đây là tình huống thực tế với biển số, địa chỉ đón trả và tên khách tiếng Việt.

### 3.2 Animation: chỉ chuyển động khi có lý do

Phần này đặc biệt hợp với dashboard (Emil `emil-design-eng`).

| Tần suất người dùng thấy | Quyết định |
|---|---|
| Hơn 100 lần/ngày (phím tắt, mở command palette) | Không animate |
| Hàng chục lần/ngày (hover, điều hướng danh sách) | Bỏ hoặc giảm mạnh |
| Thỉnh thoảng (modal, drawer, toast) | Animation chuẩn |
| Hiếm (onboarding, hoàn thành chuyến) | Có thể thêm chút điểm nhấn |

- **Easing:** vào/ra màn hình dùng `ease-out`. **Không bao giờ dùng `ease-in`** cho UI. Gợi ý `--ease-out: cubic-bezier(0.23, 1, 0.32, 1)`.
- **Thời lượng:** nhấn nút 100–160ms; tooltip 125–200ms; dropdown 150–250ms; modal/drawer 200–500ms. UI nói chung dưới 300ms.
- **Chi tiết nhỏ:**
  - Nút có `:active { transform: scale(0.97) }`.
  - Không animate từ `scale(0)`, bắt đầu từ 0.95 kèm opacity.
  - Popover mở ra từ vị trí nút kích hoạt; modal thì giữ ở giữa.
  - Không dùng `transition: all`, chỉ khai báo đúng thuộc tính cần chuyển.
  - Luôn có phương án cho `prefers-reduced-motion`.

### 3.3 Những lỗi giao diện nhỏ thường gặp (Emil `ui-cheatsheet`)

- Số liệu nhảy khi thay đổi: dùng `font-variant-numeric: tabular-nums`. Quan trọng với tiền VND, giờ chạy và số km.
- Mốc thời gian cũ ghi "340 ngày trước": sau một tuần thì chuyển sang ngày tuyệt đối.
- Đếm số lượng: dùng `Intl.PluralRules` / `Intl.NumberFormat('vi-VN')`.
- Avatar bị méo thành hình bầu dục: thêm `flex-shrink: 0`.

### 3.4 Bộ quy tắc sàn của Hallmark

Đây là checklist kiểm tra rất tốt, dùng được cả khi không cài Hallmark:

1. Mọi màu và font đi qua token, không viết thẳng giá trị.
2. Không dùng `transition: all`; không animate `width`/`height`/`top`/`left`.
3. Mọi phần tử tương tác có `:focus-visible` hiện ngay lập tức.
4. Mọi animation có phương án cho reduced-motion.
5. **Không bịa số liệu, testimonial hay logo khách hàng.** Khớp với quy tắc "không dùng mockup thay chức năng thật" của dự án.
6. Không dùng gradient tím sang xanh, card lồng trong card, emoji làm icon.

### 3.5 DESIGN.md như hợp đồng thiết kế

- Định dạng gồm **token YAML** (colors, typography, rounded, spacing, motion, components) đặt trước, rồi **phần giải thích** theo thứ tự cố định: Overview, Colors, Typography, Layout, Elevation, Shapes, Motion, Voice, Components, Do's & Don'ts.
- Có thể kiểm tra tự động: `npx -p @google/design.md designmd lint DESIGN.md` bắt token tham chiếu sai và kiểm tra tương phản WCAG. Trên Windows dùng alias `designmd` vì có lỗi tên file `.md`.
- Impeccable, Hallmark và open-design đều **đọc `DESIGN.md` ở thư mục gốc như nguồn sự thật**. Vì vậy nội dung file này quyết định trực tiếp chất lượng mọi lần agent tạo giao diện. Xem rủi ro R1 ở mục 7.

### 3.6 Bố cục dashboard (template `dashboard` của open-design)

- Sidebar rộng 220–260px, 6–8 mục điều hướng có icon. Mục đang mở dùng màu nhấn.
- Topbar: tiêu đề bên trái; ô tìm kiếm và người dùng bên phải. Sidebar và topbar cố định, chỉ phần nội dung chính cuộn.
- Hàng 1 có 3–4 KPI card (nhãn, số lớn, so sánh với kỳ trước). Hàng 2 là chart chính. Hàng 3 là bảng hoặc sự kiện gần đây.
- **Màu nhấn dùng tối đa hai lần trên một màn hình.**
- ⚠️ Template này yêu cầu "tạo số liệu hợp lý". **Không áp dụng phần đó**, vì AI Smart Bus chỉ hiển thị dữ liệu thật từ API.

### 3.7 Thư viện (Emil `pick-ui-library`)

| Nhu cầu | Gợi ý | Liên hệ với dự án |
|---|---|---|
| Toast | Sonner | Dự án chưa có toast |
| Command palette ⌘K | cmdk | Header đang có ô ⌘K giả |
| Animation chung | motion | **Đã cài (14.9.0) nhưng chưa dùng** |
| Đếm số | NumberFlow | Không cần thêm; react-bits `CountUp` chỉ dùng `motion/react` |
| Chart | recharts | **Đã cài nhưng chưa dùng** |
| Danh sách dài | Virtuoso | Chưa cần với quy mô 1–3 xe |

Nguyên tắc chung: **kiểm tra `package.json` trước, dùng cái đã có.**

## 4. Công cụ đã có trong dự án (Giai đoạn B)

| Công cụ | Vị trí | Trạng thái thực tế |
|---|---|---|
| UI/UX Pro Max | `.agents/skills/ui-ux-pro-max/`, cùng `design`, `design-system`, `ui-styling`, `brand`, `banner-design`, `slides` | Đã cài. **Cũ hơn upstream**: 414 dòng SKILL.md khác nhau; dữ liệu 79 style/192 palette/119 guideline so với 80/194/141 trên upstream. Script chạy được bằng `py -3` (lệnh `python` không có trong PATH). |
| Impeccable | `.agent/skills/impeccable/` (thư mục của Antigravity) | Đã cài **v4.8.0**, upstream là **v4.13.16** (103 dòng SKILL.md khác nhau). Có đủ `reference/` và `scripts/`. |
| GSAP Skills | `.agents/skills/gsap-*` và `skills-lock.json` | **Cài được 7/8 skill**, nội dung khớp upstream (chỉ khác CRLF). **Thiếu `gsap-plugins`**. Thư viện `gsap` **không có** trong `frontend/package.json`. Kết luận: quá trình cài chưa trọn vẹn, nhưng phần đã cài vẫn dùng được. |
| Motion | `frontend/package.json`, `"motion": "^14.9.0"` | Đã cài, nhưng **không file nào trong `src/` import**. |
| DESIGN.md | `/DESIGN.md` (548 dòng) | ⚠️ **Giống hệt `awesome-design-md/design-md/linear.app/DESIGN.md`** (0 dòng khác). Đây là design system marketing của Linear, nền gần đen `#010102` và màu tím `#5e6ad2`, không phải của AI Smart Bus. |
| Design system riêng | `docs/DESIGN_SYSTEM.md`, `docs/UI_GUIDELINES.md`, `docs/COMPONENT_LIBRARY.md`, `PRODUCT.md` | Là nguồn đúng. Frontend đang theo bộ này: Transportation Blue `#1E40AF`, font Inter và JetBrains Mono, token HSL trong `src/index.css`. |
| `.claude/` | Thư mục gốc dự án | **Không tồn tại.** Claude Code không tự nạp các skill trong `.agents/` hay `.agent/`. |
| AGENTS.md | Thư mục gốc | Có. Phân công Antigravity làm UI/UX trong `frontend/`. |
| shadcn/ui | `frontend/src/components/ui/` | Có 9 component tự viết (button, card, dialog, input, label, select, tabs, textarea, badge). **Không có `components.json`**, tức shadcn CLI chưa được khởi tạo. Các dependency Radix `dropdown-menu`, `popover`, `tooltip` đã cài nhưng **chưa có component bọc**. |

## 5. Công cụ còn thiếu

| Thiếu | Mức cần | Ghi chú |
|---|---|---|
| DESIGN.md riêng của AI Smart Bus | **Cao** | Thay bản Linear bằng nội dung chuyển từ `docs/DESIGN_SYSTEM.md` sang định dạng chuẩn design.md. Cần phê duyệt vì đây là ghi đè file. |
| Component `table`, `skeleton`, `toast`, `tooltip`, `dropdown-menu` | **Cao** | Chỉ là file mã nguồn shadcn, dựa trên Radix đã có sẵn. Riêng toast cần thêm `sonner`, phải được duyệt. |
| Bộ skill của Emil (`emil-design-eng`, `break-ui`, `pick-ui-library`) | Trung bình | Chỉ là Markdown. Có thể áp dụng kiến thức ngay mà không cần cài. |
| `gsap-plugins` | Thấp | Không cần nếu không dùng GSAP. |
| Lint DESIGN.md | Thấp | Chạy qua `npx`, không thêm gì vào `package.json`. |

## 6. Khả năng tương thích với React + Vite + TS + Tailwind 3 + shadcn/ui

| Repository | Tương thích | Ghi chú |
|---|---|---|
| ui-ux-pro-max | ✅ | Có hướng dẫn riêng cho stack `shadcn`, `react`, `html-tailwind`. Chỉ cần Python. |
| impeccable | ✅ | Hỗ trợ Vite cho chế độ live. Antigravity đọc từ `.agent/`. |
| emilkowalski/skills | ✅ | Ví dụ viết bằng CSS và `motion/react`, đúng với dự án. |
| design.md | ✅ | Không phụ thuộc framework. Token chuyển được sang CSS variables và Tailwind. |
| awesome-design-md | ✅ (chỉ là tài liệu) | Đây là thiết kế của thương hiệu khác, không dùng làm nhận diện cho dự án. |
| react-bits | 🟡 | Có biến thể TS + Tailwind, cài qua shadcn registry nhưng dự án chưa có `components.json`. Nhiều component kéo theo `three`, `ogl`, `gsap`, `matter-js`. Một số đã kiểm tra chỉ cần `motion/react` (ví dụ `CountUp`). |
| open-design | 🟡 | Là ứng dụng riêng, không cài vào frontend. Template xuất HTML tĩnh. |
| hallmark | 🟡 | Sinh HTML/CSS tự chứa cho trang mới. Tự ghi rõ là **không dùng cho thiết kế đang có** trừ khi gọi `redesign` một cách tường minh. |
| gsap-skills | 🟡 | Cần thư viện `gsap`, trùng vai trò với Motion. |
| taste-skill | 🟡 / ❌ | Viết cho website công ty. Có Stop hook chạy `gate.mjs` tới 600 giây. Cần Node 22+ và Chrome. |
| canvas-ui | ❌ | WebGL/WebGPU. Một số hiệu ứng cần Chrome 157. Có kéo theo `three`. |
| scroll-world | ❌ | Pipeline sinh video có trả phí. Engine scrub viết bằng vanilla JS. |

## 7. Rủi ro khi cài đặt

| Mã | Rủi ro | Mức | Cách giảm |
|---|---|---|---|
| R1 | `DESIGN.md` ở gốc là bản sao thiết kế Linear. Impeccable, Hallmark và open-design đều coi file này là hợp đồng thiết kế, nên có thể **kéo giao diện sang nền đen và tím** của Linear, mâu thuẫn với `docs/DESIGN_SYSTEM.md`. Đồng thời dùng nhận diện của một thương hiệu thật cho sản phẩm khác. | **Cao** | Thay bằng DESIGN.md của AI Smart Bus trước khi chạy bất kỳ skill nào. Trong lúc chờ, chỉ định rõ `docs/DESIGN_SYSTEM.md` khi gọi skill. |
| R2 | Bộ sinh design system của UI/UX Pro Max, khi chạy thử với "fleet management transport operations admin dashboard", trả về **bố cục landing page, phong cách glassmorphism và font Fira Code**. Không phù hợp với một dashboard Operate. | Trung bình | Không dùng `--design-system`. Chỉ dùng các truy vấn `--domain ux/chart/color` và `--stack shadcn`. |
| R3 | Cập nhật skill (`npx impeccable update`, chạy lại `npx skills add`) sẽ **ghi đè** bản trong `.agent/`, `.agents/` và `skills-lock.json` mà Antigravity đang dùng. | Trung bình | Không cập nhật trong TASK 15. Nếu cập nhật, phải được duyệt và phối hợp với Antigravity. |
| R4 | Hook tự động: design hook của Impeccable, Stop gate của taste-skill (timeout 600s), edit hook của Hallmark. Chúng làm chậm mọi lần sửa UI và có thể chặn agent. | Trung bình | Không cài hook trước deadline. |
| R5 | Giấy phép **Commons Clause** (react-bits, canvas-ui): được dùng trong sản phẩm, nhưng không được bán hay phân phối lại chính các component. | Thấp | Chỉ copy component vào app; giữ thông báo bản quyền. |
| R6 | Dependency nặng: `three`, `ogl`, `gsap`, `matter-js`, WebGPU. Tăng kích thước bundle và rủi ro hiệu năng trên máy văn phòng. | Cao nếu cài | Không cài. |
| R7 | Chi phí: scroll-world cần Monid/Higgsfield trả phí (khoảng 27 USD cho chuỗi 6 cảnh). open-design có dịch vụ cloud và BYOK. | Cao | Không dùng. |
| R8 | `.agent/`, `.agents/`, `skills-lock.json` có thể bị lỡ đưa vào Git. | Trung bình | Không dùng `git add .`; cân nhắc thêm vào `.gitignore` (cần duyệt). |

## 8. Danh sách đề xuất

### A. Nên sử dụng ngay

1. **Impeccable (đã cài, không cài thêm).** Dùng `critique`, `audit`, `harden` và `polish` cho từng màn hình, ở mode Operate. Đây là cách nhanh nhất để có danh sách lỗi P0–P3 có căn cứ. **Điều kiện:** xử lý R1 trước. Bộ dò lỗi chạy được bằng `npx impeccable detect frontend/src`, không đổi `package.json`.
2. **UI/UX Pro Max (đã cài).** Chỉ dùng để tra cứu theo lĩnh vực: accessibility, form, chart, stack shadcn. Không dùng bộ sinh design system (R2).
3. **Kiến thức từ `emilkowalski/skills`.** Áp dụng ngay khung quyết định animation, easing, thời lượng, `tabular-nums` và `break-ui`. Việc cài 2–3 skill Markdown này là tùy chọn và cần duyệt.
4. **google-labs-code/design.md.** Dùng làm định dạng chuẩn để viết lại `DESIGN.md` cho AI Smart Bus từ `docs/DESIGN_SYSTEM.md`, rồi lint bằng `npx`.
5. **Motion 14.9.0 (đã có).** Là thư viện animation duy nhất cho dự án. Không thêm GSAP.

### B. Chỉ nên tham khảo

6. **awesome-design-md.** Tham khảo cách viết DESIGN.md và các hệ thống dày đặc thông tin như SAP, IBM/Carbon, Linear, Cal.com. Không sao chép nhận diện thương hiệu.
7. **open-design.** Tham khảo bố cục của template dashboard và checklist `state-coverage`, `accessibility-baseline`. Không cài ứng dụng.
8. **hallmark.** Dùng bộ quy tắc sàn làm checklist review (mục 3.4). Có thể cân nhắc cho trang public sau MVP.
9. **react-bits.** Copy từng component khi thực sự cần, ưu tiên loại chỉ dùng `motion/react` như `CountUp` cho KPI. Không dùng background, shader hay text effect trong admin.
10. **gsap-skills.** Giữ nguyên 7 skill đã cài làm tài liệu. Không cài thư viện `gsap` và không cài thêm `gsap-plugins`.

### C. Chưa nên sử dụng

11. **taste-skill.** Dành cho website công ty và landing page, có hook kiểm tra nặng. Chỉ xem lại khi làm trang chủ public sau P0.
12. **scroll-world.** Landing 3D dựa trên video AI có trả phí, hoàn toàn ngoài phạm vi.
13. **canvas-ui.** Hiệu ứng WebGL/WebGPU, không phù hợp dashboard quản trị.

## 9. Định hướng Design System cho AI Smart Bus

### 9.1 Nguyên tắc

- **Một nguồn sự thật.** Token nằm trong `docs/DESIGN_SYSTEM.md` và `src/index.css`, sau này đưa vào `DESIGN.md` chuẩn. Không viết thẳng màu Tailwind như `emerald-600` hay `amber-500` trong trang. Hiện có hàng chục lần dùng mỗi file, ví dụ `TripsPage` 47 lần và `DriversPage` 47 lần.
- **Màu mang nghĩa trạng thái.** Định nghĩa token ngữ nghĩa, không chọn màu theo cảm tính:

  | Token | Dùng cho |
  |---|---|
  | `--status-available` | Xe sẵn sàng |
  | `--status-reserved` | Đã xếp lịch |
  | `--status-in-trip` | Đang chạy |
  | `--status-maintenance` | Bảo dưỡng |
  | `--status-inactive` | Ngừng hoạt động |
  | `--status-pending` | Chờ xác nhận |
  | `--conflict` | Xung đột lịch |
  | `--ai` | Nội dung do AI đề xuất |

  Badge luôn có chữ hoặc icon đi kèm, **không chỉ dựa vào màu**.
- **Typography.** Giữ Inter cho chữ và JetBrains Mono cho mã đơn và biển số. Số tiền, giờ và km dùng `tabular-nums` (đã có class trong `index.css`). Thang chữ gọn: 12 / 14 / 16 / 20 / 24. Body không nhỏ hơn 14px trong admin; tránh `text-[10px]`.
- **Spacing.** Lưới 4px. Khoảng cách trong card 16–24px, giữa các section 24px.
- **Hình khối.** Bo góc dùng một thang `--radius` duy nhất. **Không lồng card trong card.**
- **Motion.** Dùng Motion hoặc CSS transition theo mục 3.2. Có token `--ease-out` và các mức thời lượng 150/200/300ms. Không animate khi thao tác bằng bàn phím. Phải có phương án cho `prefers-reduced-motion` (hiện chưa có chỗ nào).
- **Trạng thái dữ liệu bắt buộc** cho mọi danh sách và form: loading dạng skeleton, empty có hướng dẫn hành động, error có nút thử lại, success bằng toast.
- **Accessibility.** Mọi nút chỉ có icon phải có `aria-label`; hiện **0** `aria-label` trong toàn bộ `src/`. Focus ring hiện rõ. Mục điều hướng phải là `<button>` hoặc `<a>`, không dùng `div onClick`. Tương phản tối thiểu 4.5:1.

### 9.2 Đánh giá 13 khu vực

Đánh giá dựa trên mã nguồn, chưa kiểm tra trực quan.

| # | Khu vực | Hiện trạng | Hướng cải thiện |
|---|---|---|---|
| 1 | Admin Dashboard | 5 StatCard đếm số lượng (xe, tài xế, khách, đơn, chuyến) lấy từ API list. `recharts` đã cài nhưng chưa dùng. | Đổi sang KPI vận hành như spec: xe rảnh/đang chạy, chuyến hôm nay, đơn chờ xác nhận. Chỉ hiển thị KPI mà backend có dữ liệu. Thêm danh sách "cần xử lý". Chỉ thêm chart khi có API báo cáo. |
| 2 | Sidebar & Navigation | 9 mục rõ ràng, có drawer trên mobile, mục đang mở được đánh dấu. Sidebar dùng `transition-all duration-300`. | Nhóm mục theo "Vận hành / Đội xe / Khách & tài chính". Chuyển transition sang chỉ `transform`, ~200ms. Đóng được drawer bằng phím Esc. |
| 3 | Header & tài khoản | Ô tìm kiếm "⌘K" **chỉ để trang trí, không hoạt động**. Logo là `div onClick`. Ba nút chỉ có icon nhưng không có `aria-label`. Khi thiếu dữ liệu user thì hiện chữ "Quản Trị Viên" và "ADMIN" mặc định. | Ẩn ô tìm kiếm cho tới khi có chức năng thật (đúng nguyên tắc không dùng mockup). Đổi logo thành `Link`. Thêm `aria-label`. Hiển thị vai trò từ dữ liệu thật, bỏ giá trị mặc định giả. |
| 4 | Vehicle Management | Hiển thị dạng lưới card, có dialog, có xử lý lỗi. | Thêm chế độ bảng cho thao tác hằng ngày. Thêm badge cảnh báo hạn đăng kiểm và bảo hiểm (dữ liệu đã có). |
| 5 | Driver Management | Dùng `<table>` HTML thô, nhiều màu hard-code. | Dùng component Table chung. Làm nổi bật hạn bằng lái. |
| 6 | Customer Management | Dùng `<table>` thô; lấy nhãn từ `mock-data.ts`. | Dùng Table chung. Chuyển nhãn sang `lib/labels`. |
| 7 | Booking Management | Hiển thị dạng card list. Form có 20 chỗ liên quan Dialog. Xử lý lỗi kỹ. | Đổi sang bảng có lọc theo trạng thái. Tách giá báo và giá chốt rõ ràng. Thêm hộp xác nhận cho thao tác đổi trạng thái. |
| 8 | Trip Management | Có skeleton (trang duy nhất có). Type lấy từ `mock-data`. | Dùng làm mẫu chuẩn cho các trang khác. Tách type khỏi `mock-data`. |
| 9 | Schedule Management | Form lọc theo xe, tài xế, ngày rồi hiện danh sách. Chưa có lịch dạng timeline. | Giai đoạn P0: timeline theo ngày, mỗi xe một hàng. Hiển thị `conflict-alert-banner` (đã có) khi backend trả xung đột. |
| 10 | Pricing | Price rule nhập dưới dạng **JSON thô** trong textarea và hiển thị bằng `<pre>`. | Chờ quyết định công thức giá (D-06), rồi làm form có cấu trúc. Trước mắt hiển thị JSON dễ đọc hơn. |
| 11 | Payment | Nằm trong FinancePage, có xử lý lỗi. | Định dạng VND bằng `Intl` + `tabular-nums`. Hiển thị trạng thái hoàn tiền rõ ràng. |
| 12 | Incident/Maintenance | Nằm trong OperationsPage, có loading và error. | Dùng Table chung, lọc theo xe. Badge loại sự cố có chữ. |
| 13 | AI Assistant | Route trỏ tới `DeferredPage`. File `AIAssistantPage.tsx` (không được route) là **bản demo**: dữ liệu viết sẵn, `alert()` báo "Đã phê duyệt thành công! Bản nháp đã được chuyển thành Đơn đặt xe chính thức". | **Không nối lại bản demo** vì nó giả lập việc phê duyệt và vi phạm quy tắc AI. Khi có `/ai/parse-booking`, thiết kế trải nghiệm riêng (mục 9.3). |

### 9.3 Trải nghiệm riêng cho AI Assistant (khi có API)

- **Nổi bật nhưng đồng bộ.**
  - Dùng một token `--ai` duy nhất, chọn trong cùng hệ màu, ví dụ indigo dịu. Không dùng gradient tím sang xanh.
  - Icon Sparkles nhất quán.
  - Mọi nội dung do AI tạo nằm trong khung có nhãn "Đề xuất của AI – cần duyệt".
- **Bố cục hai cột.**
  - Cột trái: ô nhập liệu (văn bản, sau này thêm giọng nói và ảnh).
  - Cột phải: bản nháp có cấu trúc, mỗi trường kèm mức độ tin cậy. Trường thiếu được đánh dấu.
  - Hiển thị kết quả kiểm tra lịch, xe đề xuất và báo giá theo bảng giá.
- **Hành động an toàn.**
  - Nút "Tạo đơn nháp" chỉ tạo booking `PENDING` qua API thật.
  - Không có nút nào để AI tự xác nhận, hủy đơn hay ghi nhận thanh toán.
  - Có lịch sử tương tác (`ai_interactions`).
- **Motion.** Chỉ dùng cho hiệu ứng chữ đang được tạo và lúc bản nháp xuất hiện (ease-out, khoảng 200ms). Không có hiệu ứng nền.

## 10. Kế hoạch cải thiện UI/UX theo thứ tự ưu tiên

Nguyên tắc: **không làm chậm MVP P0.** Các bước 1–3 tốn ít công và có thể làm song song với backend P0. Mọi bước đều cần được duyệt trước khi bắt đầu.

| Ưu tiên | Việc | Công cụ | Ước lượng | Phụ thuộc |
|---|---|---|---|---|
| 1 | Thay `DESIGN.md` gốc (bản Linear) bằng DESIGN.md của AI Smart Bus chuyển từ `docs/DESIGN_SYSTEM.md`; lint bằng design.md CLI | design.md spec | 1–2 giờ | Duyệt ghi đè file |
| 2 | Sửa nhanh accessibility và tính trung thực: `aria-label`, logo dùng `Link`, ẩn ô ⌘K giả, bỏ "Quản Trị Viên" mặc định, focus ring, `prefers-reduced-motion`, bỏ `transition-all` | Hallmark Floor + Emil | 2–3 giờ | Không |
| 3 | Bổ sung component nền: `Table`, `Skeleton`, `Tooltip`, `DropdownMenu` (dùng Radix đã có), `EmptyState`, `ErrorState`, và toast (cần duyệt thêm `sonner`) | shadcn pattern | 3–4 giờ | Duyệt package nếu thêm sonner |
| 4 | Token trạng thái ngữ nghĩa; thay màu hard-code trong badge, stat-card và các trang | UI/UX Pro Max `--domain color` | 3–4 giờ | Bước 1 |
| 5 | Chạy `impeccable critique` và `audit` cho Dashboard, Bookings, Schedule; xử lý các lỗi P0/P1 | Impeccable (đã cài) | 3–4 giờ | Bước 1–4; cần chạy app |
| 6 | Schedule timeline theo ngày, banner xung đột | Motion (đã có) | 4–6 giờ | API kiểm tra xung đột P0 ở backend |
| 7 | KPI dashboard vận hành (`tabular-nums`, có thể dùng CountUp copy từ react-bits) | react-bits (copy), recharts (đã có) | 2–3 giờ | API có số liệu |
| 8 | Trải nghiệm AI Assistant | Mục 9.3 | Sau P0 | API `/ai/parse-booking` (P1) |

**Thứ tự đề xuất trước 17/12/2026:** bước 1, rồi 2, rồi 3. Ba bước này tốn ít công nhất mà nâng chất lượng nhanh nhất, và không chặn backend P0. Bước 4–7 làm khi frontend có thời gian sau khi tích hợp xong P0.

---

## Bảng tổng hợp

| Repository | Đã nghiên cứu | Đã cài | Nên áp dụng | Lý do |
|---|---|---|---|---|
| nextlevelbuilder/ui-ux-pro-max-skill | ✅ README, SKILL.md, chạy thử | ✅ `.agents/skills/` (bản cũ hơn upstream) | **A** – dùng ngay, giới hạn | Tra cứu UX, chart và stack shadcn rất tốt. Bộ sinh design system gợi ý landing page và glassmorphism, không hợp admin. |
| VoltAgent/awesome-design-md | ✅ README, mẫu DESIGN.md | ⚠️ Bản Linear đang nằm ở `/DESIGN.md` | **B** – tham khảo | Mẫu viết DESIGN.md tốt. Không dùng nhận diện của thương hiệu khác cho AI Smart Bus. |
| nexu-io/open-design | ✅ README, template dashboard | ❌ | **B** – tham khảo | Template bố cục dashboard hữu ích. Ứng dụng quá lớn, và template yêu cầu bịa số liệu. |
| Leonxlnx/taste-skill | ✅ README, SKILL.md | ❌ | **C** – chưa dùng | Dành cho website công ty; cần Node 22 và Chrome; có hook nặng. |
| pbakaus/impeccable | ✅ README, SKILL.md v4.13.16 | ✅ `.agent/skills/` v4.8.0 | **A** – dùng ngay | Có mode Operate, critique/audit theo P0–P3, bộ dò lỗi không cần API key. Phải sửa DESIGN.md trước. |
| DavidHDev/react-bits | ✅ README, LICENSE, mã nguồn mẫu | ❌ | **B** – copy có chọn lọc | Phần lớn là hiệu ứng marketing và dependency nặng. Một vài component chỉ cần Motion. Giấy phép có Commons Clause. |
| emilkowalski/skills | ✅ README, 3 SKILL.md, cheatsheet | ❌ | **A** – áp dụng kiến thức | Quy tắc animation, easing, thời lượng, break-ui, chọn thư viện đúng với stack hiện tại. Chỉ là Markdown, rủi ro thấp. |
| nutlope/hallmark | ✅ README, SKILL.md | ❌ | **B** – dùng checklist | Bộ quy tắc sàn rất tốt để review. Skill này dành cho trang mới, không dùng trên thiết kế hiện có. |
| google-labs-code/design.md | ✅ README, spec | ❌ (chạy qua npx khi cần) | **A** – dùng ngay | Chuẩn hóa DESIGN.md của AI Smart Bus và lint tương phản WCAG, không đổi `package.json`. |
| greensock/gsap-skills | ✅ README, 8 SKILL.md | 🟡 7/8 skill, thiếu `gsap-plugins`; không có thư viện gsap | **B** – tham khảo | Motion đã đáp ứng nhu cầu. Không thêm thư viện animation thứ hai. |
| oso95/scroll-world | ✅ README, SKILL.md | ❌ | **C** – không dùng | Landing 3D cuộn, cần dịch vụ sinh video trả phí. |
| DavidHDev/canvas-ui | ✅ README, LICENSE | ❌ | **C** – không dùng | Hiệu ứng WebGL/WebGPU, ảnh hưởng hiệu năng và không hợp dashboard. |

---

## Xác nhận phạm vi thay đổi

- File được tạo: `docs/audit/TASK_15_UI_UX_REPOSITORY_RESEARCH.md` (duy nhất).
- Không sửa source frontend/backend, không đổi `package.json`, không cài package, không cài hay cập nhật skill.
- Không đổi branch, không commit, không push.
- `.agent/`, `.agents/`, `skills-lock.json` giữ nguyên và chưa được track.
- Dữ liệu tải về để nghiên cứu nằm trong thư mục scratchpad tạm, ngoài repository.
