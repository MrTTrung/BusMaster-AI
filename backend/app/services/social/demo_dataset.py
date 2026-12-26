"""Content of the Social Mobility DEMO (spec: docs/enterprise/SOCIAL_DEMO.md).

Everything here is invented. Company names, people and texts do not describe
anyone real; places are named only as areas ("minh họa"). Written by
app/cli/seed_social_demo.py, read back by app/services/social/network.py for
the member cards. Plain data: importing this module touches nothing.
"""

from __future__ import annotations

import zlib
from dataclasses import dataclass

DOMAIN = "demo.example.com"  # example.com is reserved (RFC 2606): nobody can own these addresses
AVATARS = 12
BASIS = {
    "approval_authority": "[DEMO] Không phải căn cứ pháp lý",
    "approval_reference": "DEMO-MINH-HOA",
    "approval_note": "Điểm dừng minh họa. Chưa được cơ quan nào phê duyệt.",
}


@dataclass(frozen=True)
class Person:
    key: str
    name: str
    area: str
    bio: str
    active: bool = True


@dataclass(frozen=True)
class DemoRoute:
    code: str
    name: str
    stops: tuple  # (code, name, address, minutes from start)


@dataclass(frozen=True)
class Operator:
    slug: str       # organization code, always "demo-..."
    name: str       # stored as "[DEMO] <name>"
    branch: tuple   # (code, name)
    admin: Person
    staff: Person
    drivers: tuple
    customers: tuple
    vehicles: tuple  # (vehicle type, seats, headline, amenities)
    routes: tuple
    questions: tuple  # (customer question, operator answer)
    remarks: tuple    # customer comments without an answer
    posts: tuple      # (category, title, excerpt, body)


def email(op: Operator, person: Person) -> str:
    return f"{person.key}.{op.slug.removeprefix('demo-')}@{DOMAIN}"


def avatar(address: str) -> str:
    return f"{zlib.crc32(address.encode()) % AVATARS + 1:02d}"


def _driver(n, name, area, bio):
    return Person(f"taixe{n}", name, area, bio)


def _customers(*rows):
    return tuple(Person(f"khach{i}", name, area, bio, *rest) for i, (name, area, bio, *rest) in enumerate(rows, 1))


LIMO, X16, X29, X45 = "Limousine 9 chỗ", "Xe 16 chỗ", "Xe 29 chỗ", "Xe 45 chỗ"
TIPS, SAFE, STORY = "Kinh nghiệm đi xe", "An toàn hành trình", "Chuyện trên đường"

OPERATORS: tuple[Operator, ...] = (
    Operator(
        "demo-may-tra", "Mây Trà Bus", ("DEMO-TN", "Văn phòng Thái Nguyên (DEMO)"),
        Person("admin", "Hoàng Thu Quỳnh", "Thái Nguyên", "Phụ trách điều hành, thích trả lời khách thật nhanh."),
        Person("nhanvien", "Lưu Minh Trí", "Thái Nguyên", "Trực tổng đài và sắp xếp điểm đón."),
        (_driver(1, "Dương Văn Phong", "Thái Nguyên", "Quen tuyến Thái Nguyên – Hà Nội, chạy êm và đúng giờ."),
         _driver(2, "Nông Quốc Việt", "Thái Nguyên", "Thích những chuyến sớm khi đường còn vắng."),
         _driver(3, "Ma Đình Khôi", "Bắc Giang", "Luôn nhắc khách thắt dây an toàn trước khi lăn bánh.")),
        _customers(("Nguyễn Khánh Vy", "Thái Nguyên", "Sinh viên, cuối tuần nào cũng về quê."),
                   ("Trần Đức Anh", "Hà Nội", "Đi công tác tuyến Thái Nguyên mỗi tháng hai lần."),
                   ("Lê Phương Uyên", "Thái Nguyên", "Mê chè và những chuyến xe sáng sớm."),
                   ("Phùng Gia Bách", "Bắc Giang", "Hay hỏi kỹ về chỗ để hành lý."),
                   ("Tống Ngọc Diệp", "Hà Nội", "Thích ngồi ghế cạnh cửa sổ."),
                   ("Vi Hải Đăng", "Thái Nguyên", "Tài khoản đang tạm khóa.", False)),
        ((LIMO, 9, "Limousine 9 chỗ cho chuyến sớm", ["Ghế ngả", "Cổng sạc USB", "Nước uống"]),
         (X16, 16, "Xe 16 chỗ gọn gàng", ["Điều hòa", "Cổng sạc USB"]),
         (X29, 29, "Xe 29 chỗ cuối tuần", ["Điều hòa", "Khoang hành lý lớn"]),
         (X45, 45, "Xe 45 chỗ cho ngày cao điểm", ["Điều hòa", "Ghế ngả", "Khoang hành lý lớn"])),
        (DemoRoute("DEMO-TN-HN", "Thái Nguyên – Hà Nội", (
            ("DEMO-TN-TT", "Trung tâm Thái Nguyên", "Khu vực trung tâm Thái Nguyên (minh họa)", 0),
            ("DEMO-PY", "Phổ Yên", "Khu vực Phổ Yên (minh họa)", 30),
            ("DEMO-SS", "Sóc Sơn", "Khu vực Sóc Sơn, Hà Nội (minh họa)", 55),
            ("DEMO-MD", "Mỹ Đình", "Khu vực Mỹ Đình, Hà Nội (minh họa)", 95))),
         DemoRoute("DEMO-TN-BG", "Thái Nguyên – Bắc Giang", (
            ("DEMO-TN-TT", "Trung tâm Thái Nguyên", "Khu vực trung tâm Thái Nguyên (minh họa)", 0),
            ("DEMO-PB", "Phú Bình", "Khu vực Phú Bình (minh họa)", 35),
            ("DEMO-BG-TT", "Trung tâm Bắc Giang", "Khu vực trung tâm Bắc Giang (minh họa)", 85)))),
        (("Mình lên ở {stop} thì nên ra trước mấy phút ạ?", "Bạn ra trước khoảng 10 phút giúp nhà xe nhé."),
         ("Vali 24 inch có để được trong khoang không nhà xe?", "Được bạn nhé, tài xế sẽ xếp giúp khi bạn lên xe."),
         ("Chuyến này còn ghế cạnh cửa sổ không ạ?", "Ghế do hệ thống tự xếp, nhà xe chưa chọn trước được bạn thông cảm nhé.")),
        ("Đi chuyến sáng tới nơi vừa kịp giờ học, cảm ơn nhà xe.", "Đường qua {stop} hôm nay thoáng, xe chạy êm."),
        ((TIPS, "Đi chuyến sớm từ Thái Nguyên: chuẩn bị gì tối hôm trước?", "Vài việc nhỏ giúp buổi sáng nhẹ nhàng hơn.",
          "Chuyến sớm thường dễ chịu vì đường vắng, nhưng chỉ khi bạn không phải vội.\n\nTối hôm trước, hãy xếp hành lý vào một túi lớn và một túi nhỏ mang theo người. Sạc đầy điện thoại và đặt hai báo thức.\n\nSáng ra, bạn chỉ cần có mặt ở điểm đón trước khoảng 10 phút."),
         (STORY, "Một buổi sáng trên cung đường qua Phổ Yên", "Ghi chép ngắn của một tài xế demo.",
          "Trời còn mờ sương khi xe rời trung tâm Thái Nguyên. Vài bạn sinh viên ngủ tiếp, một cô chú trò chuyện về vườn chè.\n\nTới Phổ Yên, nắng lên. Tôi giảm tốc, báo điểm dừng kế tiếp rồi mới mở cửa. Những việc nhỏ như vậy làm nên một chuyến đi yên ổn."),
         (SAFE, "Vì sao tài xế không dừng ngoài điểm đón?", "Lý do phía sau một lời từ chối.",
          "Dừng xe ở chỗ không được duyệt có thể gây nguy hiểm cho chính người lên xe và cho các xe phía sau.\n\nVì vậy tài xế chỉ đón, trả khách ở điểm dừng có trong lịch trình. Nếu điểm đón hơi xa nhà, hãy tính thêm thời gian di chuyển.")),
    ),
    Operator(
        "demo-sen-do", "Sen Đỏ Express", ("DEMO-HN", "Văn phòng Hà Nội (DEMO)"),
        Person("admin", "Đoàn Bảo Châu", "Hà Nội", "Quản lý lịch chạy các tuyến từ Hà Nội."),
        Person("nhanvien", "Tạ Quang Huy", "Hà Nội", "Hỗ trợ khách tìm đúng điểm đón."),
        (_driver(1, "Phạm Tiến Dũng", "Hà Nội", "Nhiều năm chạy xe đường dài, tính cẩn thận."),
         _driver(2, "Chu Văn Lộc", "Bắc Ninh", "Hay kể chuyện vui lúc dừng nghỉ."),
         _driver(3, "Ngô Trọng Nghĩa", "Hà Nội", "Giữ xe sạch, giữ nhịp chạy đều.")),
        _customers(("Đỗ Hà My", "Hà Nội", "Nhân viên văn phòng, thích đi chơi cuối tuần."),
                   ("Bùi Tuấn Kiệt", "Hải Phòng", "Đi về Hà Nội – Hải Phòng thường xuyên."),
                   ("Vũ Thảo Nguyên", "Bắc Ninh", "Hay đi cùng em nhỏ."),
                   ("Hồ Minh Nhật", "Hà Nội", "Thích xe có cổng sạc."),
                   ("Cao Diễm Hằng", "Hà Nội", "Chuyên săn chuyến giờ đẹp."),
                   ("Quách Anh Tú", "Hà Nội", "Tài khoản đang tạm khóa.", False)),
        ((X45, 45, "Xe 45 chỗ rộng rãi", ["Điều hòa", "Tivi", "Khoang hành lý lớn"]),
         (X29, 29, "Xe 29 chỗ chạy ban ngày", ["Điều hòa", "Cổng sạc USB"]),
         (X16, 16, "Xe 16 chỗ nội tỉnh", ["Điều hòa"])),
        (DemoRoute("DEMO-HN-HP", "Hà Nội – Hải Phòng", (
            ("DEMO-GB", "Giáp Bát", "Khu vực Giáp Bát, Hà Nội (minh họa)", 0),
            ("DEMO-LB", "Long Biên", "Khu vực Long Biên, Hà Nội (minh họa)", 25),
            ("DEMO-HD", "Hải Dương", "Khu vực Hải Dương (minh họa)", 70),
            ("DEMO-HP-TT", "Trung tâm Hải Phòng", "Khu vực trung tâm Hải Phòng (minh họa)", 120))),
         DemoRoute("DEMO-HN-BN", "Hà Nội – Bắc Ninh", (
            ("DEMO-GL", "Gia Lâm", "Khu vực Gia Lâm, Hà Nội (minh họa)", 0),
            ("DEMO-TS", "Từ Sơn", "Khu vực Từ Sơn (minh họa)", 30),
            ("DEMO-BN-TT", "Trung tâm Bắc Ninh", "Khu vực trung tâm Bắc Ninh (minh họa)", 60)))),
        (("Xe có dừng nghỉ giữa đường không ạ?", "Xe chỉ dừng ở các điểm trong lịch trình thôi bạn nhé."),
         ("Em bé 4 tuổi đi cùng thì tính vé thế nào ạ?", "Nhà xe tính theo số ghế sử dụng. Bạn đặt đủ ghế để bé ngồi an toàn nhé."),
         ("Từ {stop} tới điểm cuối mất khoảng bao lâu ạ?", "Bạn xem giờ dự kiến ở từng điểm trong sơ đồ tuyến phía trên nhé.")),
        ("Xe sạch, điều hòa vừa phải.", "Mình hay lên ở {stop}, lần nào cũng dễ tìm xe."),
        ((TIPS, "Đi xe khách cùng trẻ nhỏ mà vẫn thảnh thơi", "Kinh nghiệm nhỏ cho chuyến hai tiếng.",
          "Cho bé ăn nhẹ trước giờ đi khoảng một tiếng, tránh ăn quá no.\n\nMang một món đồ chơi không gây tiếng ồn, khăn ướt và túi nhỏ để rác. Chọn chuyến trùng giờ ngủ trưa của bé cũng giúp cả nhà nhẹ nhàng hơn."),
         (STORY, "Hà Nội – Hải Phòng: hai tiếng và một ổ bánh mì", "Một chuyến đi ngắn của khách demo.",
          "Tôi lên xe ở Long Biên lúc trời vừa sáng, tay cầm ổ bánh mì còn nóng.\n\nQua Hải Dương, bạn ngồi cạnh hỏi mượn dây sạc, rồi hai đứa nói chuyện tới tận lúc xe vào thành phố. Đi chung xe đôi khi vui ở chỗ đó."),
         (SAFE, "Đọc sơ đồ tuyến để không lỡ điểm xuống", "Cách theo dõi tiến độ chuyến trên ứng dụng.",
          "Mỗi chuyến có sơ đồ các điểm dừng theo thứ tự. Điểm đã qua được đánh dấu, điểm kế tiếp có giờ dự kiến.\n\nKhi xe rời điểm ngay trước điểm của bạn, hãy chuẩn bị hành lý và chờ xe dừng hẳn rồi mới đứng dậy.")),
    ),
    Operator(
        "demo-song-ngoc", "Sóng Ngọc Limousine", ("DEMO-QN", "Văn phòng Quảng Ninh (DEMO)"),
        Person("admin", "Lương Nhã Đan", "Quảng Ninh", "Chăm chút từng chuyến limousine."),
        Person("nhanvien", "Kiều Đức Thắng", "Quảng Ninh", "Theo dõi lịch xe và phản hồi khách."),
        (_driver(1, "Vương Hữu Tâm", "Quảng Ninh", "Chạy tuyến biển, thích đường ven vịnh."),
         _driver(2, "Đặng Xuân Bình", "Hà Nội", "Đón khách đúng giờ là ưu tiên số một."),
         _driver(3, "La Thành Công", "Quảng Ninh", "Hỗ trợ khách lớn tuổi rất nhiệt tình.")),
        _customers(("Phan Tường Vi", "Quảng Ninh", "Mê biển và những chuyến đi ngắn."),
                   ("Lý Hoàng Long", "Hà Nội", "Thích limousine vì rộng chân."),
                   ("Trương Mỹ Linh", "Hà Nội", "Cuối tuần thường đưa bố mẹ đi chơi."),
                   ("Đinh Nhật Minh", "Quảng Ninh", "Thích chụp ảnh đường đi."),
                   ("Mạc Yến Nhi", "Hải Phòng", "Hay đi một mình, thích chỗ yên tĩnh.")),
        ((LIMO, 9, "Limousine 9 chỗ tuyến biển", ["Ghế da", "Wi-Fi", "Nước uống"]),
         (LIMO, 9, "Limousine 9 chỗ yên tĩnh", ["Ghế ngả", "Cổng sạc USB"]),
         (X16, 16, "Xe 16 chỗ cho nhóm bạn", ["Điều hòa", "Cổng sạc USB"])),
        (DemoRoute("DEMO-HN-HL", "Hà Nội – Quảng Ninh", (
            ("DEMO-CG", "Cầu Giấy", "Khu vực Cầu Giấy, Hà Nội (minh họa)", 0),
            ("DEMO-BN-NT", "Bắc Ninh", "Khu vực Bắc Ninh (minh họa)", 45),
            ("DEMO-UB", "Uông Bí", "Khu vực Uông Bí (minh họa)", 115),
            ("DEMO-HL", "Hạ Long", "Khu vực Hạ Long (minh họa)", 155))),
         DemoRoute("DEMO-HP-HL", "Hải Phòng – Quảng Ninh", (
            ("DEMO-HP-N", "Hải Phòng", "Khu vực Hải Phòng (minh họa)", 0),
            ("DEMO-QY", "Quảng Yên", "Khu vực Quảng Yên (minh họa)", 30),
            ("DEMO-HL", "Hạ Long", "Khu vực Hạ Long (minh họa)", 65)))),
        (("Limousine này có sạc điện thoại tại ghế không ạ?", "Bạn xem mục tiện nghi trong hồ sơ xe giúp nhà xe nhé, xe nào có đều ghi rõ."),
         ("Bố mẹ mình lớn tuổi, lên xuống xe có dễ không ạ?", "Tài xế sẽ hỗ trợ bạn nhé. Bạn báo khi lên xe là được."),
         ("Tới {stop} thì khoảng mấy giờ vậy nhà xe?", "Giờ dự kiến có ở từng điểm dừng, bạn xem trong trang chuyến nhé.")),
        ("Ngồi rộng chân, ngủ một giấc là tới.", "Đoạn từ {stop} trở đi cảnh đẹp lắm mọi người ơi."),
        ((TIPS, "Chọn limousine hay xe 16 chỗ cho nhóm bốn người?", "So sánh nhanh theo nhu cầu.",
          "Nếu nhóm muốn nghỉ ngơi trên đường, limousine 9 chỗ rộng chân và yên hơn.\n\nNếu mang nhiều hành lý hoặc muốn ngồi gần nhau để trò chuyện, xe 16 chỗ thoải mái hơn. Hãy xem tiện nghi trong hồ sơ từng xe trước khi quyết định."),
         (STORY, "Đưa bố mẹ đi biển bằng chuyến xe chung", "Câu chuyện minh họa của một gia đình.",
          "Bố mẹ tôi ít khi đi xa nên hơi lo. Tôi chọn chuyến buổi sáng, ngồi hàng ghế đầu cho dễ lên xuống.\n\nBác tài nhắc từng điểm dừng, còn đợi mẹ tôi ngồi vững rồi mới chạy tiếp. Cả nhà tới nơi vẫn còn khỏe để đi dạo.")),
    ),
    Operator(
        "demo-lua-vang", "Lụa Vàng Bus", ("DEMO-BN", "Văn phòng Bắc Ninh (DEMO)"),
        Person("admin", "Nghiêm Thanh Trúc", "Bắc Ninh", "Lo cho các chuyến đi làm mỗi ngày."),
        Person("nhanvien", "Thân Văn Sáng", "Bắc Giang", "Phụ trách điểm đón khu công nghiệp."),
        (_driver(1, "Giáp Văn Quyết", "Bắc Giang", "Chạy tuyến sáng, tối về với gia đình."),
         _driver(2, "Trịnh Đình Hòa", "Bắc Ninh", "Vui tính, lái xe điềm đạm."),
         _driver(3, "Khổng Mạnh Cường", "Bắc Ninh", "Kiểm tra xe kỹ trước mỗi chuyến.")),
        _customers(("Hà Bích Ngọc", "Bắc Ninh", "Đi làm bằng xe chung mỗi tuần."),
                   ("Nguyễn Trường Giang", "Bắc Giang", "Kỹ thuật viên, hay về muộn."),
                   ("Lại Thùy Dương", "Hà Nội", "Thích chuyến buổi chiều."),
                   ("Tô Văn Hậu", "Bắc Giang", "Hay mang quà quê lên thành phố."),
                   ("Ninh Cẩm Tú", "Bắc Ninh", "Ưu tiên xe đúng giờ.")),
        ((X29, 29, "Xe 29 chỗ chuyến đi làm", ["Điều hòa", "Cổng sạc USB"]),
         (X45, 45, "Xe 45 chỗ giờ cao điểm", ["Điều hòa", "Khoang hành lý lớn"]),
         (X16, 16, "Xe 16 chỗ linh hoạt", ["Điều hòa"]),
         (X29, 29, "Xe 29 chỗ buổi chiều", ["Điều hòa", "Tivi"])),
        (DemoRoute("DEMO-BN-HN", "Bắc Ninh – Hà Nội", (
            ("DEMO-BN-C", "Bắc Ninh", "Khu vực Bắc Ninh (minh họa)", 0),
            ("DEMO-TS", "Từ Sơn", "Khu vực Từ Sơn (minh họa)", 25),
            ("DEMO-GL", "Gia Lâm", "Khu vực Gia Lâm, Hà Nội (minh họa)", 45),
            ("DEMO-HK", "Trung tâm Hà Nội", "Khu vực trung tâm Hà Nội (minh họa)", 75))),
         DemoRoute("DEMO-BG-HN", "Bắc Giang – Hà Nội", (
            ("DEMO-BG-C", "Bắc Giang", "Khu vực Bắc Giang (minh họa)", 0),
            ("DEMO-BN-C", "Bắc Ninh", "Khu vực Bắc Ninh (minh họa)", 30),
            ("DEMO-HK", "Trung tâm Hà Nội", "Khu vực trung tâm Hà Nội (minh họa)", 95)))),
        (("Mai em tan ca muộn, có chuyến nào sau giờ này không ạ?", "Bạn lọc bảng tin theo tuyến để xem hết các chuyến sắp chạy nhé."),
         ("Mang hai thùng trái cây lên xe được không nhà xe?", "Được bạn nhé, bạn ghi tên lên thùng để dễ nhận lại."),
         ("Xe có hay trễ ở {stop} không ạ?", "Khi xe chạy, trang chuyến ghi rõ giờ rời từng điểm để bạn tiện theo dõi.")),
        ("Đi làm bằng chuyến này gần như không bị trễ.", "Ghế êm hơn mình nghĩ, sẽ đi tiếp."),
        ((TIPS, "Đi làm bằng xe chung: ba thói quen giúp đỡ mệt", "Dành cho người đi về mỗi ngày.",
          "Chọn một chuyến cố định để cơ thể quen nhịp.\n\nMang tai nghe và áo khoác mỏng. Dùng thời gian trên xe để nghỉ mắt thay vì xem điện thoại suốt quãng đường."),
         (SAFE, "Năm phút kiểm tra xe trước giờ chạy", "Những việc tài xế demo làm trước khi đón khách.",
          "Lốp, đèn, phanh, gương và búa thoát hiểm là năm thứ được xem trước tiên.\n\nSau đó tới dây an toàn ở từng hàng ghế. Nếu có điều gì chưa ổn, xe chưa rời bãi."),
         (STORY, "Thùng vải và chuyến xe chiều", "Mùa quả chín trên đường về thành phố.",
          "Mẹ gửi lên một thùng vải, tôi ghi tên thật to rồi nhờ bác tài xếp gọn.\n\nXuống xe, tôi mở thùng mời mấy người ngồi cạnh. Có lẽ đó là lần xuống bến ngọt nhất.")),
    ),
    Operator(
        "demo-canh-buom", "Cánh Buồm Xanh", ("DEMO-HP", "Văn phòng Hải Phòng (DEMO)"),
        Person("admin", "Tôn Nữ Hoài An", "Hải Phòng", "Yêu phố cảng, yêu những chuyến đi đúng hẹn."),
        Person("nhanvien", "Âu Dương Khải", "Hải Phòng", "Luôn có mặt khi khách cần đổi điểm đón."),
        (_driver(1, "Mai Xuân Trường", "Hải Phòng", "Thuộc từng khúc cua trên đường ven biển."),
         _driver(2, "Lò Văn Thái", "Hải Dương", "Kiên nhẫn, không bao giờ vội."),
         _driver(3, "Phí Quang Hải", "Hải Phòng", "Thích nhạc nhẹ trên những chuyến dài.")),
        _customers(("Doãn Kim Ngân", "Hải Phòng", "Hay lên Hà Nội thăm chị gái."),
                   ("Từ Công Vinh", "Hải Phòng", "Thích đi chuyến tối."),
                   ("Âu Ngọc Hân", "Hà Nội", "Người mê hải sản."),
                   ("Khúc Thừa Dương", "Hải Dương", "Đi học xa nhà."),
                   ("Bạch Lan Chi", "Hải Phòng", "Thích đọc bình luận trước khi chọn chuyến.")),
        ((X45, 45, "Xe 45 chỗ tuyến cảng", ["Điều hòa", "Ghế ngả"]),
         (LIMO, 9, "Limousine 9 chỗ phố cảng", ["Ghế da", "Nước uống"]),
         (X29, 29, "Xe 29 chỗ gia đình", ["Điều hòa", "Khoang hành lý lớn"])),
        (DemoRoute("DEMO-HP-HN", "Hải Phòng – Hà Nội", (
            ("DEMO-HP-C", "Trung tâm Hải Phòng", "Khu vực trung tâm Hải Phòng (minh họa)", 0),
            ("DEMO-HD-C", "Hải Dương", "Khu vực Hải Dương (minh họa)", 50),
            ("DEMO-HN-LB", "Long Biên", "Khu vực Long Biên, Hà Nội (minh họa)", 100),
            ("DEMO-HN-GB", "Giáp Bát", "Khu vực Giáp Bát, Hà Nội (minh họa)", 125))),
         DemoRoute("DEMO-HP-NB", "Hải Phòng – Ninh Bình", (
            ("DEMO-HP-C", "Trung tâm Hải Phòng", "Khu vực trung tâm Hải Phòng (minh họa)", 0),
            ("DEMO-TB", "Thái Bình", "Khu vực Thái Bình (minh họa)", 75),
            ("DEMO-ND", "Nam Định", "Khu vực Nam Định (minh họa)", 110),
            ("DEMO-NB-C", "Ninh Bình", "Khu vực Ninh Bình (minh họa)", 150)))),
        (("Mang thùng xốp hải sản lên xe có được không ạ?", "Được nếu thùng kín, không rò nước. Bạn báo tài xế khi lên xe nhé."),
         ("Điểm {stop} có mái che để chờ không nhà xe?", "Nhà xe chưa có thông tin chắc chắn, bạn mang theo ô cho yên tâm nhé."),
         ("Nhóm mình 6 người ngồi gần nhau được không?", "Bạn đặt chung một lần để hệ thống xếp ghế liền nhau nếu còn chỗ nhé.")),
        ("Nhạc nhẹ, tài xế chạy điềm đạm, rất ưng.", "Lần đầu đi tuyến này, tìm điểm {stop} khá dễ."),
        ((TIPS, "Mang hải sản lên xe sao cho ai cũng dễ chịu", "Mẹo đóng gói cho chuyến hai tiếng.",
          "Dùng thùng xốp kín, lót đá gel thay cho đá viên để không rò nước. Dán kín nắp bằng băng keo.\n\nGhi tên và điểm xuống lên thùng rồi báo tài xế ngay khi lên xe."),
         (STORY, "Người ngồi ghế số bảy", "Tản văn ngắn từ tuyến ven biển.",
          "Chú ngồi ghế số bảy chuyến nào cũng nhìn ra cửa sổ. Hỏi ra mới biết chú từng lái xe tuyến này hơn hai mươi năm.\n\nChú bảo giờ được ngồi làm khách, mới thấy con đường đẹp đến thế.")),
    ),
    Operator(
        "demo-nui-cuc", "Núi Cúc Coach", ("DEMO-NB", "Văn phòng Ninh Bình (DEMO)"),
        Person("admin", "Thái Hồng Nhung", "Ninh Bình", "Kết nối những chuyến du lịch cuối tuần."),
        Person("nhanvien", "Văn Đình Phúc", "Ninh Bình", "Biết rõ giờ nào đường đông."),
        (_driver(1, "Tăng Bá Hưng", "Ninh Bình", "Hay gợi ý chỗ ngắm cảnh cho khách."),
         _driver(2, "Lục Gia Huy", "Nam Định", "Lái xe nhẹ nhàng, nói chuyện nhỏ nhẹ."),
         _driver(3, "Triệu Văn Lâm", "Ninh Bình", "Chưa bao giờ quên một lời chào khách.")),
        _customers(("Đàm Quỳnh Chi", "Hà Nội", "Đang gom góp trải nghiệm miền Bắc."),
                   ("Cù Huy Hoàng", "Ninh Bình", "Làm việc ở Hà Nội, cuối tuần về nhà."),
                   ("Giang Mỹ Tâm An", "Nam Định", "Thích xe rộng, ít dừng."),
                   ("Viên Đức Mạnh", "Hà Nội", "Đi xe đạp và đi xe khách."),
                   ("Ông Bảo Ngân", "Ninh Bình", "Hay chia sẻ kinh nghiệm đi đường.")),
        ((X29, 29, "Xe 29 chỗ du lịch", ["Điều hòa", "Khoang hành lý lớn"]),
         (X16, 16, "Xe 16 chỗ cuối tuần", ["Điều hòa", "Cổng sạc USB"]),
         (X45, 45, "Xe 45 chỗ đoàn đông", ["Điều hòa", "Tivi", "Ghế ngả"])),
        (DemoRoute("DEMO-HN-NB", "Hà Nội – Ninh Bình", (
            ("DEMO-HN-HM", "Hoàng Mai", "Khu vực Hoàng Mai, Hà Nội (minh họa)", 0),
            ("DEMO-PL", "Phủ Lý", "Khu vực Phủ Lý (minh họa)", 55),
            ("DEMO-NB-TT", "Trung tâm Ninh Bình", "Khu vực trung tâm Ninh Bình (minh họa)", 105))),
         DemoRoute("DEMO-NB-ND", "Ninh Bình – Nam Định", (
            ("DEMO-NB-TT", "Trung tâm Ninh Bình", "Khu vực trung tâm Ninh Bình (minh họa)", 0),
            ("DEMO-YY", "Ý Yên", "Khu vực Ý Yên (minh họa)", 30),
            ("DEMO-ND-TT", "Trung tâm Nam Định", "Khu vực trung tâm Nam Định (minh họa)", 60)))),
        (("Mang xe đạp gấp lên xe được không ạ?", "Xe gấp gọn để vừa khoang hành lý thì được bạn nhé."),
         ("Cuối tuần đường có đông không nhà xe?", "Sáng thứ bảy thường đông, bạn nên chọn chuyến sớm."),
         ("Từ {stop} đi tiếp vào trung tâm có xa không ạ?", "Bạn xem các điểm kế tiếp trong sơ đồ, chọn điểm gần nơi cần tới nhất nhé.")),
        ("Bác tài chỉ cho mình mấy chỗ ngắm cảnh, đáng yêu quá.", "Xe rộng, đồ đạc cả nhóm để vừa hết."),
        ((TIPS, "Một ngày ở Ninh Bình với chiếc ba lô nhỏ", "Gợi ý đồ mang theo cho chuyến đi trong ngày.",
          "Một đôi giày êm, nước uống, kem chống nắng và áo mưa mỏng là đủ.\n\nChọn chuyến đi sớm và xem trước giờ các chuyến về để không phải vội cuối ngày."),
         (SAFE, "Mang xe đạp gấp lên xe khách", "Vài lưu ý để không vướng lối đi.",
          "Gấp gọn, bọc phần xích và bàn đạp, rồi để trong khoang hành lý thay vì lối đi giữa hai hàng ghế.\n\nLối đi thông thoáng giúp mọi người ra nhanh khi cần.")),
    ),
)
BY_SLUG = {op.slug: op for op in OPERATORS}
OFFENSIVE = ("Mua tài khoản giá rẻ nhắn mình nhé!!!", "SPAM", "Quảng cáo không liên quan tới chuyến xe")


def people(op: Operator):
    """(person, role) of every account of the operator."""
    yield op.admin, "ADMIN"
    yield op.staff, "STAFF"
    for d in op.drivers:
        yield d, "DRIVER"
    for c in op.customers:
        yield c, "CUSTOMER"


# ---- demo-busmaster -----------------------------------------------------------------
# The main demo company. The organization already exists on staging with rows created by
# scripts/seed_staging_demo.py (1 ADMIN, 2 STAFF, 5 DRIVER, 8 CUSTOMER, 6 vehicles). This
# adds the rest, so that it has 2 ADMIN, 3 STAFF, 15 DRIVER, 30 CUSTOMER and 20 vehicles.


_L9, _S16, _S29, _S45 = "Limousine 9 chỗ", "Xe 16 chỗ", "Xe 29 chỗ", "Xe 45 chỗ"
BUSMASTER = Operator(
    slug="demo-busmaster", name="Nhà xe BusMaster", branch=("DEMO-TN", "Chi nhánh Thái Nguyên (DEMO)"),
    admin=Person("admin", "Đoàn Hải Yến", "Hà Nội", "Điều phối đội xe, đọc mọi góp ý vào cuối ngày."),
    staff=Person("nhanvien", "Lương Bích Ngọc", "Thái Nguyên", "Trực tổng đài buổi sáng, hay nhắc khách mang áo khoác."),
    drivers=(
        _driver(1, "Hoàng Trọng Nghĩa", "Thái Nguyên", "Mười năm chạy tuyến Thái Nguyên – Hà Nội."),
        _driver(2, "Vi Văn Thành", "Hà Nội", "Thích những chuyến đi biển sáng sớm."),
        _driver(3, "Đào Quang Huy", "Bắc Ninh", "Chạy tuyến ngắn, thuộc từng điểm đón."),
        _driver(4, "Triệu Đình Lâm", "Bắc Giang", "Ít nói, lái êm, luôn tới sớm năm phút."),
        _driver(5, "Phan Hữu Lộc", "Quảng Ninh", "Quen đường ven biển, hay kể chuyện Hạ Long."),
        _driver(6, "Ngô Thế Anh", "Thái Nguyên", "Chuyên đưa khách ra sân bay đúng giờ."),
        _driver(7, "Tạ Đức Mạnh", "Hà Nội", "Kiểm tra lốp và phanh trước mỗi chuyến."),
        _driver(8, "Lục Văn Bình", "Thái Nguyên", "Giúp người lớn tuổi lên xuống xe là chuyện thường ngày."),
        _driver(9, "Chu Minh Đức", "Hải Phòng", "Đi qua cầu Bính không biết bao nhiêu lần."),
        _driver(10, "Giáp Văn Toàn", "Bắc Giang", "Mùa vải nào cũng chở đầy khách về quê."),
    ),
    customers=_customers(
        ("Bùi Thảo Nguyên", "Thái Nguyên", "Sinh viên năm ba, về nhà mỗi cuối tuần."),
        ("Đỗ Tuấn Kiệt", "Hà Nội", "Kỹ sư phần mềm, làm việc ngay trên xe."),
        ("Nguyễn Hoài An", "Hải Phòng", "Đi Hà Nội khám bệnh cho mẹ hằng tháng."),
        ("Trần Quỳnh Chi", "Bắc Ninh", "Đi làm bằng xe chung cho đỡ mệt."),
        ("Lê Minh Quân", "Hà Nội", "Mê biển, tháng nào cũng ghé Hạ Long."),
        ("Phạm Thu Trà", "Thái Nguyên", "Bán chè online, hay gửi hàng ra Hà Nội."),
        ("Vũ Đăng Khoa", "Quảng Ninh", "Hướng dẫn viên du lịch tự do."),
        ("Hà Ngọc Mai", "Bắc Giang", "Về quê mùa vải là vui nhất."),
        ("Đặng Quốc Hưng", "Hà Nội", "Đi công tác nhiều, thích ghế đầu."),
        ("Lý Thanh Tâm", "Thái Nguyên", "Hay đưa con nhỏ đi cùng."),
        ("Trương Gia Hân", "Hải Phòng", "Chụp ảnh dọc đường, thích ghế cửa sổ."),
        ("Mạc Văn Dũng", "Hải Phòng", "Đi tuyến này từ hồi còn đường cũ."),
        ("Cù Thị Hiền", "Bắc Ninh", "Kế toán, thích nhà xe ghi giờ rõ ràng."),
        ("Ninh Đức Thắng", "Hà Nội", "Đi sân bay lúc nửa đêm là chuyện thường."),
        ("Hứa Bảo Trân", "Thái Nguyên", "Thực tập ở Hà Nội, đi về trong ngày."),
        ("Doãn Tiến Đạt", "Hà Nội", "Đi xe đạp ra điểm đón rồi lên xe."),
        ("Khổng Mỹ Linh", "Quảng Ninh", "Mang hải sản biếu bạn bè, luôn đóng gói kỹ."),
        ("Tô Hoàng Phúc", "Hà Nội", "Đang tập ngủ được trên xe."),
        ("Thân Thị Nhung", "Bắc Giang", "Giáo viên, đi chuyến chiều thứ sáu."),
        ("Quách Anh Tú", "Hà Nội", "Hay đi cùng nhóm bốn người."),
        ("La Kim Oanh", "Thái Nguyên", "Thích xe yên tĩnh để nghe sách nói."),
        ("Viên Hồng Sơn", "Hà Nội", "Mới dùng thử đặt chỗ đi chung."),
    ),
    vehicles=(
        (_S16, 16, "Xe 16 chỗ tuyến Thái Nguyên", ["Điều hòa", "Cổng sạc USB"]),
        (_S29, 29, "Xe 29 chỗ đi Hải Phòng", ["Điều hòa", "Wi-Fi"]),
        (_S16, 16, "Xe 16 chỗ gọn nhẹ đi Bắc Ninh", ["Điều hòa"]),
        (_S16, 16, "Xe 16 chỗ về Bắc Giang", ["Điều hòa", "Khoang hành lý"]),
        (_L9, 9, "Limousine đi Hạ Long", ["Ghế da", "Wi-Fi", "Nước uống"]),
        (_L9, 9, "Limousine đưa đón sân bay", ["Ghế da", "Cổng sạc USB", "Khoang hành lý"]),
        (_S45, 45, "Xe 45 chỗ đường dài", ["Điều hòa", "Ghế ngả", "Khoang hành lý lớn"]),
        (_S29, 29, "Xe 29 chỗ ghế êm", ["Điều hòa", "Tivi"]),
        (_S45, 45, "Xe 45 chỗ cho ngày đông khách", ["Điều hòa", "Ghế ngả"]),
        (_S29, 29, "Xe 29 chỗ chạy chiều", ["Điều hòa", "Rèm che nắng"]),
        (_L9, 9, "Limousine yên tĩnh", ["Ghế da", "Đèn đọc sách"]),
        (_S16, 16, "Xe 16 chỗ dự phòng", ["Điều hòa"]),
        (_S29, 29, "Xe 29 chỗ có Wi-Fi", ["Điều hòa", "Wi-Fi", "Cổng sạc USB"]),
        (_S45, 45, "Xe 45 chỗ tuyến biển", ["Điều hòa", "Wi-Fi"]),
    ),
    routes=(
        DemoRoute("DEMO-BM-TNHN", "Thái Nguyên – Hà Nội", (
            ("DEMO-BM-TN", "Trung tâm Thái Nguyên", "Khu vực trung tâm Thái Nguyên (minh họa)", 0),
            ("DEMO-BM-PY", "Phổ Yên", "Khu vực Phổ Yên, Thái Nguyên (minh họa)", 30),
            ("DEMO-BM-MD", "Mỹ Đình", "Khu vực Mỹ Đình, Hà Nội (minh họa)", 95))),
        DemoRoute("DEMO-BM-HNHP", "Hà Nội – Hải Phòng", (
            ("DEMO-BM-LB", "Long Biên", "Khu vực Long Biên, Hà Nội (minh họa)", 0),
            ("DEMO-BM-HD", "Hải Dương", "Khu vực trung tâm Hải Dương (minh họa)", 55),
            ("DEMO-BM-HP", "Trung tâm Hải Phòng", "Khu vực trung tâm Hải Phòng (minh họa)", 115))),
        DemoRoute("DEMO-BM-HNBN", "Hà Nội – Bắc Ninh", (
            ("DEMO-BM-LB", "Long Biên", "Khu vực Long Biên, Hà Nội (minh họa)", 0),
            ("DEMO-BM-TS", "Từ Sơn", "Khu vực Từ Sơn, Bắc Ninh (minh họa)", 30),
            ("DEMO-BM-BN", "Trung tâm Bắc Ninh", "Khu vực trung tâm Bắc Ninh (minh họa)", 60))),
        DemoRoute("DEMO-BM-TNBG", "Thái Nguyên – Bắc Giang", (
            ("DEMO-BM-TN", "Trung tâm Thái Nguyên", "Khu vực trung tâm Thái Nguyên (minh họa)", 0),
            ("DEMO-BM-PB", "Phú Bình", "Khu vực Phú Bình, Thái Nguyên (minh họa)", 40),
            ("DEMO-BM-BG", "Trung tâm Bắc Giang", "Khu vực trung tâm Bắc Giang (minh họa)", 85))),
        DemoRoute("DEMO-BM-HNQN", "Hà Nội – Quảng Ninh", (
            ("DEMO-BM-MD", "Mỹ Đình", "Khu vực Mỹ Đình, Hà Nội (minh họa)", 0),
            ("DEMO-BM-BN", "Trung tâm Bắc Ninh", "Khu vực trung tâm Bắc Ninh (minh họa)", 50),
            ("DEMO-BM-UB", "Uông Bí", "Khu vực Uông Bí, Quảng Ninh (minh họa)", 120),
            ("DEMO-BM-HL", "Hạ Long", "Khu vực Hạ Long, Quảng Ninh (minh họa)", 165))),
        DemoRoute("DEMO-BM-TNNB", "Thái Nguyên – Hà Nội – sân bay Nội Bài", (
            ("DEMO-BM-TN", "Trung tâm Thái Nguyên", "Khu vực trung tâm Thái Nguyên (minh họa)", 0),
            ("DEMO-BM-SS", "Sóc Sơn", "Khu vực Sóc Sơn, Hà Nội (minh họa)", 55),
            ("DEMO-BM-MD", "Mỹ Đình", "Khu vực Mỹ Đình, Hà Nội (minh họa)", 95),
            ("DEMO-BM-NB", "Sân bay Nội Bài", "Khu vực sân bay Nội Bài, Hà Nội (minh họa)", 135))),
    ),
    questions=(
        ("Điểm đón {stop} nằm phía nào đường vậy nhà xe?", "Bạn chờ đúng biển điểm dừng {stop}, tài xế dừng tại đó ạ."),
        ("Cho mình hỏi xe có dừng ở {stop} lâu không?", "Xe dừng đủ cho khách lên xuống thôi ạ, bạn có mặt trước giờ giúp nhà xe."),
        ("Mang xe đẩy em bé lên được không ạ?", "Được ạ, xe đẩy gấp gọn để ở khoang hành lý nhé."),
        ("Trên xe có chỗ sạc laptop không?", "Xe có cổng USB, chưa có ổ điện lớn ạ."),
        ("Nhóm mình bốn người ngồi gần nhau được chứ?", "Bạn đến sớm một chút để tài xế xếp chỗ giúp nhé."),
        ("Người già đi một mình có ai hỗ trợ không?", "Có ạ, tài xế sẽ giúp bác lên xuống và xách đồ."),
        ("Gửi kèm một thùng chè về Hà Nội được không?", "Hành lý đi cùng khách thì được ạ, nhà xe không nhận hàng gửi riêng."),
        ("Trời mưa thì xe có chạy chậm hơn không?", "Mưa lớn xe sẽ giảm tốc cho an toàn, giờ tới có thể trễ một chút ạ."),
        ("Xuống ở {stop} rồi bắt xe buýt tiếp có tiện không?", "Khu vực đó khá dễ bắt xe, bạn hỏi thêm tài xế khi lên xe nhé."),
        ("Bé năm tuổi có cần một ghế riêng không ạ?", "Để an toàn, bạn nên đặt cho bé một ghế riêng ạ."),
        ("Say xe thì nên chọn ghế nào?", "Bạn chọn ghế phía trước, gần cửa sổ sẽ dễ chịu hơn."),
        ("Mình tới trễ năm phút thì xe có chờ không?", "Xe chạy theo lịch nên bạn cố gắng tới sớm giúp nhà xe ạ."),
        ("Có Wi-Fi không hay phải dùng 4G?", "Tiện nghi của xe có ghi trong hồ sơ xe, bạn bấm vào tên xe để xem nhé."),
        ("Vali cỡ lớn để ở đâu vậy ạ?", "Vali lớn để khoang hành lý, tài xế sẽ xếp giúp."),
        ("Chuyến này có hay kẹt xe đoạn vào Hà Nội không?", "Giờ cao điểm có thể chậm, bạn nên chừa thêm thời gian nhé."),
        ("Mang mèo trong lồng vận chuyển được không?", "Bạn để trong lồng kín và báo tài xế trước khi lên xe giúp nhà xe ạ."),
        ("Ăn sáng trên xe được không nhỉ?", "Đồ ăn nhẹ ít mùi thì được ạ, mong bạn giữ sạch giúp xe sau."),
        ("Bạn mình lên ở {stop} còn mình lên từ đầu tuyến được không?", "Được ạ, mỗi người chọn điểm đón của mình khi đặt chỗ."),
        ("Cuối tuần chuyến này có đông không?", "Số ghế còn lại hiện ngay trên bài đăng chuyến, bạn xem giúp nhé."),
        ("Có áo mưa cho khách mượn lúc xuống xe không?", "Nhà xe chưa có, bạn mang theo giúp ạ."),
    ),
    remarks=(
        "Đi tuyến này lần thứ ba, lần nào cũng đúng giờ.", "Tài xế nhắc thắt dây an toàn từ đầu, yên tâm hẳn.",
        "Qua {stop} đường thoáng, xe chạy êm ru.", "Ghế ngả vừa phải, ngủ được một giấc ngon.",
        "Mình để quên ô trên xe, nhắn nhà xe là được giữ hộ. Cảm ơn nhiều!", "Chuyến sớm mà xe vẫn sạch và thơm.",
        "Điểm {stop} dễ tìm, đứng đúng biển là thấy xe.", "Lần đầu cho bố mẹ đi, hai cụ khen tài xế nhẹ nhàng.",
        "Hôm nay hơi trễ vài phút nhưng nhà xe có báo trước.", "Wi-Fi lúc được lúc không, bù lại xe rất yên tĩnh.",
        "Đi làm về bằng chuyến này đỡ hẳn cái mệt lái xe.", "Mong nhà xe thêm chuyến tối chủ nhật.",
        "Ngồi cạnh cửa sổ ngắm đồng lúa thích thật.", "Bạn nào đi chuyến này chờ mình ở {stop} với nhé!",
        "Hành lý được xếp gọn, xuống xe lấy rất nhanh.", "Xem được xe đã qua điểm nào nên người nhà ra đón vừa kịp.",
        "Chỗ để chân rộng hơn mình tưởng.", "Vừa đặt chuyến khác xong, giao diện dễ dùng.",
    ),
    posts=(
        ("Tin vận hành", "Thêm chuyến sáng Thái Nguyên – Hà Nội", "Lựa chọn mới cho người đi làm và sinh viên.",
         "Nhà xe mở thêm chuyến sáng để bà con kịp giờ làm. Giờ chạy và điểm đón hiện trên bài đăng của từng chuyến.\n\nBạn xem số ghế còn lại ngay trên bảng tin trước khi chọn chỗ."),
        ("Tin vận hành", "Tuyến Hà Nội – Quảng Ninh có điểm dừng Uông Bí", "Khách Uông Bí không phải đi vòng nữa.",
         "Từ nay chuyến đi Hạ Long dừng ở Uông Bí. Khách lên hoặc xuống đúng biển điểm dừng.\n\nĐoạn này đường đẹp, bạn nhớ chọn ghế cạnh cửa sổ."),
        ("Tin vận hành", "Xe đi sân bay Nội Bài: nên chọn chuyến nào?", "Cách tính giờ để không phải chạy.",
         "Hãy lấy giờ bay trừ đi hai tiếng, rồi chọn chuyến tới sân bay trước mốc đó. Nếu mang nhiều hành lý, bạn trừ thêm ba mươi phút.\n\nTuyến Thái Nguyên – Hà Nội – sân bay Nội Bài ghi rõ giờ tới dự kiến ở từng điểm."),
        ("Tin vận hành", "Còn ghế hay hết ghế: xem ở đâu?", "Con số trên bài đăng chuyến được đếm từ chỗ đã giữ.",
         "Mỗi bài đăng chuyến ghi số ghế còn lại cho cả tuyến. Con số này thay đổi khi có người giữ hoặc hủy chỗ.\n\nNếu chuyến bạn chọn đã đầy, lọc theo tuyến để xem chuyến gần giờ đó."),
        ("Tin vận hành", "Vì sao có chuyến bị hủy?", "Nhà xe giải thích để bạn chủ động hơn.",
         "Chuyến có thể bị hủy khi xe cần kiểm tra kỹ thuật hoặc thời tiết xấu. Khi đó chuyến không còn trên bảng tin.\n\nBạn theo dõi nhà xe để nhận thông báo khi có chuyến mới."),
        ("Chuyện trên đường", "Năm giờ sáng ở bến Thái Nguyên", "Tài xế kể về chuyến đầu ngày.",
         "Trời còn mờ sương, quán nước đầu bến đã đỏ lửa. Tôi đi một vòng quanh xe, gõ từng chiếc lốp rồi mới mở cửa.\n\nKhách đầu tiên hôm ấy là một bác mang hai túi chè, nhờ tôi để ở chỗ khô nhất."),
        ("Chuyện trên đường", "Một chuyến biển ngày gió", "Ghi chép ngắn từ tuyến Quảng Ninh.",
         "Gió lớn nên tôi chạy chậm hơn mọi hôm. Cả xe yên lặng nhìn ra biển, đến lúc tới Hạ Long mới có người reo lên.\n\nTới trễ mười phút, không ai phàn nàn."),
        ("Chuyện trên đường", "Bác khách quen của tuyến Bắc Giang", "Người luôn ngồi hàng ghế thứ hai.",
         "Tuần nào bác cũng đi đúng chuyến ấy để thăm cháu. Bác nhớ tên con tôi, còn tôi nhớ bác hay say xe nên luôn để dành ghế phía trước.\n\nĐi mãi một tuyến, khách dần thành người quen."),
        ("Chuyện trên đường", "Chuyến cuối trước giao thừa", "Ai cũng muốn về nhà sớm.",
         "Xe đầy quà và tiếng cười. Có bạn sinh viên ôm cành đào suốt hai tiếng, không dám ngủ vì sợ gãy hoa.\n\nTiễn người khách cuối cùng, tôi mới quay xe về nhà mình."),
        ("Kinh nghiệm đi xe", "Gói đồ gọn cho chuyến hai ngày", "Một ba lô là đủ.",
         "Cuộn quần áo thay vì gấp, để đồ hay dùng ở ngăn trên cùng. Sạc, giấy tờ và nước nên ở ngay bên người.\n\nBa lô vừa dưới chân thì khi xuống xe bạn không phải chờ lấy hành lý."),
        ("Kinh nghiệm đi xe", "Đi xe đường dài mà không đau lưng", "Vài động tác nhỏ ngay tại ghế.",
         "Kê một chiếc khăn cuộn sau thắt lưng. Cứ ba mươi phút, xoay cổ chân và vươn vai một lần.\n\nKhi xe dừng ở điểm đón, bạn đứng dậy một chút cho giãn người."),
        ("Kinh nghiệm đi xe", "Đưa ông bà đi xe khách", "Chuẩn bị trước để cả nhà yên tâm.",
         "Chọn chuyến ban ngày và ghế gần cửa. Viết số điện thoại người đón vào mảnh giấy để trong túi áo của ông bà.\n\nNói trước với tài xế, họ sẽ hỗ trợ lúc lên xuống xe."),
        ("Kinh nghiệm đi xe", "Làm việc trên xe: được và không được", "Tận dụng hai tiếng ngồi xe.",
         "Đọc tài liệu và trả lời tin nhắn thì ổn. Việc cần gõ nhiều nên để lại, vì xe rung dễ mỏi mắt.\n\nTải sẵn tệp cần đọc, vì sóng điện thoại có đoạn yếu."),
        ("Kinh nghiệm đi xe", "Lần đầu đi chung xe với người lạ", "Những phép lịch sự nhỏ.",
         "Nghe nhạc bằng tai nghe, nói điện thoại nhỏ tiếng và hỏi người bên cạnh trước khi ngả ghế.\n\nĐến điểm dừng sớm vài phút là cách tôn trọng cả xe."),
        ("Kinh nghiệm đi xe", "Mang đặc sản làm quà mà không ám mùi", "Mẹo của khách tuyến biển.",
         "Đồ khô nên hút chân không. Đồ tươi để trong thùng xốp, dán kín mép rồi bọc thêm một lớp túi.\n\nBáo tài xế để thùng được xếp đúng chỗ."),
        ("Kinh nghiệm đi xe", "Chọn ghế theo thói quen của bạn", "Đầu xe, giữa xe hay cuối xe?",
         "Dễ say xe thì ngồi phía trước. Muốn ngủ thì chọn hàng giữa. Đi theo nhóm thì hàng cuối ngồi cạnh nhau tiện hơn.\n\nBạn hay xuống giữa đường thì nên ngồi gần cửa."),
        ("An toàn hành trình", "Ba việc tài xế làm trước khi nổ máy", "Kiểm tra ngắn nhưng không bỏ qua.",
         "Nhìn lốp, thử phanh, bật đủ đèn. Sau đó mới tới điều hòa và âm thanh.\n\nNếu một mục chưa ổn, xe chưa rời bến."),
        ("An toàn hành trình", "Trời mưa, hãy cho tài xế thêm thời gian", "Tới trễ vài phút vẫn hơn đi vội.",
         "Đường ướt làm quãng phanh dài hơn. Tài xế sẽ giữ khoảng cách và giảm tốc.\n\nBạn báo người đón về khả năng tới trễ để không ai phải sốt ruột."),
        ("An toàn hành trình", "Trẻ nhỏ trên xe khách", "Giữ bé an toàn và vui vẻ.",
         "Mỗi bé một ghế, có dây an toàn. Mang theo sách tô màu và ít đồ ăn nhẹ.\n\nKhông để bé đứng trên ghế khi xe đang chạy."),
        ("An toàn hành trình", "Chờ xe ban đêm sao cho an toàn", "Đứng chỗ sáng, đúng điểm dừng.",
         "Chọn chỗ có đèn, đứng trong lề và để hành lý phía trước mặt. Chỉ lên xe khi biển số tuyến và giờ chạy khớp với chuyến của bạn.\n\nNhắn cho người nhà khi đã lên xe."),
    ),
)
BY_SLUG[BUSMASTER.slug] = BUSMASTER


def is_fictional(address: str) -> bool:
    """Accounts created by the two demo seeds; both use reserved example.com addresses."""
    return address.endswith("@" + DOMAIN) or (address.startswith("demo.") and address.endswith("@example.com"))
