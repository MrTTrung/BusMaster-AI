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
