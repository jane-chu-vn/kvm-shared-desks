"""HCMC business dialogue archive: list page, post page and Q&A appendix. Made-up data only, no internet."""
import unittest

from radar import doithoai as d

LIST = '''
<div class="list_items"><h3 class="name"><a href="
   https://doithoaidn.hochiminhcity.gov.vn/index.php/noidung/xem/
   501"> TÀI LIỆU NỘI DUNG HỎI - ĐÁP TẠI HỘI NGHỊ ĐỐI THOẠI DOANH NGHIỆP - CHÍNH QUYỀN THÀNH PHỐ - CHUYÊN ĐỀ VỀ LĨNH VỰC THUẾ (NGÀY 05/12/2026) </a></h3></div>
<h3><a href="https://doithoaidn.hochiminhcity.gov.vn/index.php/noidung/xem/
   501"> TÀI LIỆU NỘI DUNG HỎI - ĐÁP TẠI HỘI NGHỊ ĐỐI THOẠI DOANH NGHIỆP - CHÍNH QUYỀN THÀNH PHỐ - CHUYÊN ĐỀ VỀ LĨNH VỰC THUẾ (NGÀY 05/12/2026) </a></h3>
<!-- <a href="https://doithoaidn.hochiminhcity.gov.vn/index.php/noidung/xem/
   501" class="view">Xem chi tiết >> --></div>
<time><span class="time"> 10/12/2026 </span></time>
<h3><a href="https://doithoaidn.hochiminhcity.gov.vn/index.php/noidung/xem/500"> THƯ MỜI THAM DỰ HỘI NGHỊ ĐỐI THOẠI DOANH NGHIỆP - CHÍNH QUYỀN THÀNH PHỐ - CHUYÊN ĐỀ VỀ CHÍNH SÁCH BHXH (NGÀY 05/12/2026) </a></h3>
<time><span class="time"> 20/11/2026 </span></time>
'''

POST = '''<h2>TÀI LIỆU</h2><p>Tài liệu <a href="https://drive.google.com/file/d/AbC_123-x/view?usp=sharing">tại đây</a>
và <a href="https://drive.google.com/drive/folders/FoLd_9">thư mục</a>, đăng ký: https://forms.gle/xyz123</p> Trở về'''

APPENDIX = '''<<<PAGE 1>>>
Phụ lục 1
1. CÔNG TY TNHH MẪU THỬ A
MST: 0300000001
Địa chỉ: Phường Mẫu, TP.HCM
Câu hỏi 1.1 (1):
Thời điểm lập hóa đơn khi bán hàng online là khi nào?
Thuế Thành phố trả lời:
Theo Điều 7 Nghị định số 254/2026/NĐ-CP ngày 30/6/2026, thời điểm lập hóa đơn là khi chuyển giao quyền sở hữu.
<<<PAGE 2>>>
2
 CÔNG TY CỔ PHẦN MẪU THỬ B
MST: 0300000002
Câu hỏi 2 (2):
Người lao động thử việc có phải tham gia BHXH không?
ITPC tổng hợp câu trả lời của Sở Nội vụ tại Hội nghị:
Căn cứ Luật Bảo hiểm xã hội số 41/2024/QH15 và Thông tư 56/2024/TT-NHNN3 ...
'''


class Dialogue(unittest.TestCase):
    def test_list_kinds_dates_and_topics(self):
        posts = {p["id"]: p for p in d.parse_list(LIST)}
        self.assertEqual(set(posts), {"500", "501"})
        self.assertEqual(posts["501"]["kind"], "qa")
        self.assertEqual(posts["501"]["posted"], "2026-12-10")  # the post's own date, past its "Xem chi tiết" link
        self.assertEqual(posts["501"]["dialogue_date"], "2026-12-05")
        self.assertEqual(posts["501"]["topic"], "Thuế")
        self.assertEqual(posts["500"]["kind"], "invite")
        self.assertEqual(posts["500"]["topic"], "Chính sách BHXH")
        items = d.feed_items(LIST)
        self.assertEqual(len(items), 2)
        self.assertTrue(items[0]["link"].endswith("/noidung/xem/501"))

    def test_post_links(self):
        n = d.parse_notice(POST)
        self.assertEqual(n["files"], ["AbC_123-x"])
        self.assertEqual(n["folders"], ["FoLd_9"])
        self.assertEqual(n["forms"], ["https://forms.gle/xyz123"])

    def test_questions(self):
        qs = d.parse_questions(APPENDIX)
        self.assertEqual(len(qs), 2)
        a, b = qs
        self.assertEqual((a["company"], a["mst"], a["agency"]), ("CÔNG TY TNHH MẪU THỬ A", "0300000001", "Thuế Thành phố"))
        self.assertIn("hóa đơn khi bán hàng online", a["question"])
        self.assertEqual(a["laws"], ["Nghị định 254/2026/NĐ-CP"])
        self.assertEqual(b["company"], "CÔNG TY CỔ PHẦN MẪU THỬ B")  # header without a number
        self.assertEqual(b["agency"], "Sở Nội vụ")  # "ITPC tổng hợp câu trả lời của ..."
        self.assertIn("Thông tư 56/2024/TT-NHNN", b["laws"])  # footnote digit dropped

    def test_garbled_font(self):
        self.assertTrue(d.garbled("ӪY BAN NH‰N Dӑ Ĉӝc lұp Tӵ do Hҥnh phúc " * 40))
        self.assertFalse(d.garbled(APPENDIX * 5))


if __name__ == "__main__":
    unittest.main()
