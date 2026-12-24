"""Initial BusMaster Journal content (SM-K): categories and editorial drafts.

Every article is seeded as a DRAFT and carries at least one editorial note
``[[BIÊN TẬP: ...]]``. The blog service refuses to submit or approve a post
that still contains such a note, so a person must read, complete and clean
each article before it can go through the usual review (BR-22..25).

Legal references were checked on 2026-12-24 against public sources; the laws
have since been amended (see the notes), so the editor re-checks the current
consolidated text before submitting. No fine amounts are quoted on purpose.
"""

from __future__ import annotations

CATEGORIES: tuple[str, ...] = (
    "Đánh giá xe",
    "Tin tức xe",
    "Kinh nghiệm du lịch",
    "An toàn giao thông",
    "Bảo dưỡng",
    "Hành trình và tuyến đường",
)

LEGAL_DISCLAIMER = (
    "Lưu ý: Bài viết chỉ nhằm cung cấp thông tin tham khảo cho hành khách, không phải văn bản "
    "pháp luật chính thức và không thay thế tư vấn pháp lý. Quy định có thể đã được sửa đổi; "
    "vui lòng đối chiếu văn bản hợp nhất mới nhất trên Cơ sở dữ liệu quốc gia về văn bản pháp luật "
    "(vbpl.vn) hoặc Cổng Thông tin điện tử Chính phủ (chinhphu.vn)."
)

_LAW_36 = (
    "Luật Trật tự, an toàn giao thông đường bộ số 36/2024/QH15, thông qua ngày 27/6/2024, "
    "hiệu lực từ 01/01/2025; đã được sửa đổi, bổ sung (trong đó có Luật số 118/2025/QH15). "
    "Văn bản hợp nhất: https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/3/55-vbhn-vpqh.pdf"
)
_LAW_35 = (
    "Luật Đường bộ số 35/2024/QH15, thông qua ngày 27/6/2024, hiệu lực từ 01/01/2025; "
    "đã được sửa đổi, bổ sung. Văn bản hợp nhất: https://moc.gov.vn/Images/FileVanBan/BXD_29-VBHN-BXD_12062026.pdf"
)
_DECREE_168 = (
    "Nghị định số 168/2024/NĐ-CP quy định xử phạt vi phạm hành chính về trật tự, an toàn giao thông "
    "trong lĩnh vực giao thông đường bộ, hiệu lực từ 01/01/2025 (đã có văn bản sửa đổi, bổ sung)."
)
_VBPL = "Cơ sở dữ liệu quốc gia về văn bản pháp luật: https://vbpl.vn"


def _body(*paragraphs: str, sources: tuple[str, ...] = (), legal: bool = False) -> str:
    parts = list(paragraphs)
    if legal:
        parts.append(LEGAL_DISCLAIMER)
    if sources:
        parts.append("Nguồn tham khảo:\n" + "\n".join(f"- {s}" for s in sources))
    return "\n\n".join(parts)


# key: stable identifier, written to the audit entry; it keeps the seed idempotent
# even after the editor renames the draft.
ARTICLES: tuple[dict, ...] = (
    {
        "key": "journal-2026-vehicle-review-criteria",
        "category": "Đánh giá xe",
        "title": "Tiêu chí BusMaster dùng khi đánh giá một mẫu xe khách",
        "excerpt": "Sức chứa, tiện nghi, an toàn và chi phí vận hành: bộ tiêu chí chung cho mọi bài đánh giá xe.",
        "body": _body(
            "Mỗi bài đánh giá xe trên BusMaster Journal dựa trên cùng một bộ tiêu chí để hành khách và "
            "doanh nghiệp dễ so sánh giữa các mẫu xe.",
            "1. Sức chứa và bố trí ghế: số ghế thực tế, khoảng để chân, chỗ để hành lý.\n"
            "2. Tiện nghi: điều hòa, cổng sạc, wifi, rèm, nhà vệ sinh (nếu có).\n"
            "3. An toàn: dây đai an toàn tại từng ghế, búa thoát hiểm, bình chữa cháy, lối thoát hiểm, "
            "thiết bị giám sát hành trình.\n"
            "4. Vận hành: mức tiêu hao nhiên liệu, chi phí bảo dưỡng theo số liệu thực tế của đội xe.\n"
            "5. Trải nghiệm hành khách: độ êm, độ ồn, phản hồi đã được kiểm duyệt từ khách hàng.",
            "Số liệu trong bài đánh giá phải lấy từ hồ sơ xe đã được duyệt và sổ chi phí của đội xe, "
            "không ước đoán.",
            "[[BIÊN TẬP: Chọn một xe có hồ sơ đã duyệt, bổ sung ảnh thật, số liệu tiêu hao nhiên liệu và "
            "chi phí bảo dưỡng thực tế, ghi tài liệu kỹ thuật của nhà sản xuất làm nguồn, rồi xóa ghi chú này.]]",
            sources=("Tài liệu kỹ thuật của nhà sản xuất cho mẫu xe được đánh giá [[BIÊN TẬP: ghi tên và đường dẫn]]",),
        ),
    },
    {
        "key": "journal-2026-road-laws-2025",
        "category": "Tin tức xe",
        "title": "Hai luật mới về đường bộ có hiệu lực từ 01/01/2025: hành khách cần biết gì",
        "excerpt": "Luật Trật tự, an toàn giao thông đường bộ và Luật Đường bộ thay thế Luật Giao thông đường bộ 2008.",
        "body": _body(
            "Từ ngày 01/01/2025, Luật Trật tự, an toàn giao thông đường bộ (số 36/2024/QH15) và Luật Đường bộ "
            "(số 35/2024/QH15) có hiệu lực, thay thế Luật Giao thông đường bộ năm 2008. Cùng ngày, Nghị định "
            "168/2024/NĐ-CP về xử phạt vi phạm hành chính trong lĩnh vực giao thông đường bộ bắt đầu áp dụng, "
            "trong đó có cơ chế trừ điểm giấy phép lái xe.",
            "Với hành khách đi xe hợp đồng hoặc xe đi chung, một số điểm đáng chú ý:\n"
            "- Người được chở trên xe ô tô phải thắt dây đai an toàn tại những chỗ có trang bị dây đai.\n"
            "- Luật quy định giới hạn thời gian lái xe của người lái xe ô tô kinh doanh vận tải trong ngày, "
            "trong tuần và thời gian lái xe liên tục.\n"
            "- Xe kinh doanh vận tải phải lắp thiết bị giám sát hành trình theo quy định.",
            "[[BIÊN TẬP: Đối chiếu từng ý trên với văn bản hợp nhất mới nhất (các luật đã được sửa đổi năm 2025, "
            "Nghị định 168/2024/NĐ-CP đã có nghị định sửa đổi), ghi rõ số điều khoản, rồi xóa ghi chú này.]]",
            sources=(_LAW_36, _LAW_35, _DECREE_168, _VBPL),
            legal=True,
        ),
    },
    {
        "key": "journal-2026-group-trip-checklist",
        "category": "Kinh nghiệm du lịch",
        "title": "Chuẩn bị cho chuyến đi đoàn bằng xe khách: danh sách kiểm tra",
        "excerpt": "Những việc nên làm trước ngày khởi hành để chuyến đi đoàn suôn sẻ.",
        "body": _body(
            "Trước ngày đi:\n"
            "- Chốt số khách và chọn cỡ xe còn dư vài ghế cho hành lý xách tay.\n"
            "- Gửi yêu cầu thuê xe sớm, ghi rõ điểm đón, điểm đến, giờ đi và giờ về.\n"
            "- Chuẩn bị danh sách hành khách và số điện thoại người phụ trách đoàn.\n"
            "- Hỏi nhà xe về chỗ để hành lý cồng kềnh, xe đẩy trẻ em, thiết bị hỗ trợ người khuyết tật.",
            "Trong ngày đi:\n"
            "- Có mặt tại điểm đón sớm 10–15 phút.\n"
            "- Kiểm tra lại số khách trước khi xe chạy và sau mỗi điểm dừng nghỉ.\n"
            "- Thắt dây đai an toàn và giữ lối đi thông thoáng.",
            "Đơn thuê xe chỉ được chốt khi nhà xe xác nhận; bạn có thể theo dõi trạng thái trong mục "
            "“Đơn thuê xe”.",
            "[[BIÊN TẬP: Bổ sung kinh nghiệm thực tế của đội xe (ví dụ điểm dừng nghỉ quen thuộc), rồi xóa ghi chú này.]]",
        ),
    },
    {
        "key": "journal-2026-passenger-safety",
        "category": "An toàn giao thông",
        "title": "An toàn khi đi xe khách: những điều hành khách nên làm",
        "excerpt": "Dây đai an toàn, chỗ ngồi cho trẻ em và cách xử lý khi có sự cố.",
        "body": _body(
            "Thắt dây đai an toàn: Luật Trật tự, an toàn giao thông đường bộ yêu cầu người lái xe và người được "
            "chở trên xe ô tô thắt dây đai an toàn tại những chỗ có trang bị dây đai khi tham gia giao thông.",
            "Đi cùng trẻ em: Luật có quy định riêng về việc chở trẻ em dưới 10 tuổi và chiều cao dưới 1,35 mét "
            "trên xe ô tô (vị trí ngồi và thiết bị an toàn phù hợp). Hãy hỏi nhà xe trước nếu bạn cần ghế cho trẻ.",
            "Khi xe đang chạy: không đứng hoặc đi lại khi không cần thiết, không để hành lý chắn lối đi, "
            "ghi nhớ vị trí búa thoát hiểm và cửa thoát hiểm.",
            "Khi có sự cố: giữ bình tĩnh, làm theo hướng dẫn của tài xế, gọi 112 (cứu nạn), 113 (công an) "
            "hoặc 115 (cấp cứu) khi cần.",
            "[[BIÊN TẬP: Ghi số điều, khoản của quy định về dây đai an toàn và chở trẻ em theo văn bản hợp nhất "
            "mới nhất, kiểm tra quy định về trẻ em áp dụng cho loại xe nào, rồi xóa ghi chú này.]]",
            sources=(_LAW_36, _VBPL),
            legal=True,
        ),
    },
    {
        "key": "journal-2026-maintenance-basics",
        "category": "Bảo dưỡng",
        "title": "Bảo dưỡng định kỳ xe khách: các hạng mục đội xe theo dõi",
        "excerpt": "Vì sao bảo dưỡng theo lịch quan trọng và đội xe ghi nhận những gì.",
        "body": _body(
            "Bảo dưỡng định kỳ giúp xe vận hành an toàn và giảm hỏng hóc dọc đường. Lịch bảo dưỡng của mỗi xe "
            "dựa trên số km hoặc thời gian theo khuyến cáo của nhà sản xuất, tùy điều kiện nào đến trước.",
            "Các hạng mục thường được kiểm tra: dầu động cơ và lọc dầu, hệ thống phanh, lốp và áp suất lốp, "
            "hệ thống lái và treo, đèn chiếu sáng và tín hiệu, điều hòa, dây đai an toàn và thiết bị thoát hiểm.",
            "Trên BusMaster, mỗi lần bảo dưỡng được ghi vào lịch sử xe; xe đang bảo dưỡng không được xếp vào "
            "chuyến, để tránh trùng lịch.",
            "[[BIÊN TẬP: Bổ sung chu kỳ bảo dưỡng thực tế của đội xe theo sổ tay nhà sản xuất của từng dòng xe, "
            "ghi tài liệu đó làm nguồn, rồi xóa ghi chú này.]]",
            sources=("Sổ tay bảo dưỡng của nhà sản xuất từng dòng xe [[BIÊN TẬP: ghi tên tài liệu]]",),
        ),
    },
    {
        "key": "journal-2026-long-trip-planning",
        "category": "Hành trình và tuyến đường",
        "title": "Lên lịch trình cho chuyến đi dài: thời gian chạy xe và dừng nghỉ",
        "excerpt": "Vì sao lịch trình đường dài cần tính đến giờ lái xe của tài xế.",
        "body": _body(
            "Khi lên lịch trình cho chuyến đi dài, ngoài quãng đường và tốc độ, cần tính đến thời gian lái xe "
            "của tài xế. Luật Trật tự, an toàn giao thông đường bộ giới hạn thời gian lái xe trong ngày, trong "
            "tuần và thời gian lái xe liên tục đối với người lái xe ô tô kinh doanh vận tải.",
            "Vì vậy, chuyến đi dài có thể cần điểm dừng nghỉ theo kế hoạch hoặc hai tài xế. Nhà xe sẽ tư vấn "
            "khi xác nhận đơn; lịch trình do AI gợi ý luôn cần người điều hành duyệt.",
            "Mẹo: chọn giờ khởi hành tránh giờ cao điểm ra khỏi thành phố và dự trù thời gian cho các điểm tham quan.",
            "[[BIÊN TẬP: Ghi giới hạn thời gian lái xe cụ thể theo điều khoản hiện hành (Điều 64 bản gốc đã được "
            "sửa đổi năm 2025), rồi xóa ghi chú này.]]",
            sources=(_LAW_36, _VBPL),
            legal=True,
        ),
    },
)
