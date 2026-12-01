import unittest
from datetime import timezone, timedelta

from radar.browser import parse_portal_dom

TZ = timezone(timedelta(hours=7))
DOM = '''<div class="content"><a href="/p/chitit?dDocName=A1">Tập trung triển khai mô hình CCP trong năm 2027 <span class="time"> 06/11/2026 </span></a></div>
<div class="ct-content-item"><a href="/p/chitit?dDocName=A1"></a><a class="x" href="/p/chitit?dDocName=B2">UBCKNN cấp Giấy chứng nhận chào bán trái phiếu</a><div><span class="time">09/11/2026 </span></div></div>
<a href="/p/other?x=1">Menu link that is not an article, long enough text</a>'''


class PortalDom(unittest.TestCase):
    def test_articles_dates_and_filter(self):
        items = parse_portal_dom(DOM, "https://ssc.gov.vn", r"chitit\?dDocName=", TZ)
        by = {i["link"][-2:]: i for i in items}
        self.assertEqual(set(by), {"A1", "B2"})
        self.assertEqual(by["A1"]["title"], "Tập trung triển khai mô hình CCP trong năm 2027")
        self.assertTrue(by["A1"]["published"].startswith("2026-11-06"))
        self.assertTrue(by["B2"]["published"].startswith("2026-11-09"))

    def test_own_date_pattern_vifc(self):
        dom = ('<a href="/vi/news/vifc-hcmc-cong-bo-7-thanh-vien-moi"><div><p class="text-sm">Ngày đăng: 23/11/2026</p>'
               '<h2>VIFC-HCMC CÔNG BỐ 7 THÀNH VIÊN MỚI</h2></div></a><a href="/vi">Trang chủ của trung tâm tài chính</a>')
        items = parse_portal_dom(dom, "https://vifc.gov.vn", r"^/vi/news/[a-z0-9-]+", TZ,
                                 r"Ngày đăng:\s*(\d{1,2})/(\d{1,2})/(\d{4})")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["title"], "VIFC-HCMC CÔNG BỐ 7 THÀNH VIÊN MỚI")
        self.assertTrue(items[0]["published"].startswith("2026-11-23"))
        self.assertEqual(items[0]["link"], "https://vifc.gov.vn/vi/news/vifc-hcmc-cong-bo-7-thanh-vien-moi")

    def test_itpc_bracket_date_and_clean_link(self):
        u = ("https://itpc.hochiminhcity.gov.vn/news/itpc/-/asset_publisher/MFd2/content/ils-forum-2026"
             "?inheritRedirect=false&amp;redirect=https%3A%2F%2Fitpc")
        dom = (f'<a href="{u}"><img src="x"/></a> <a href="{u}">Diễn đàn Hỗ trợ Pháp lý Đầu tư 2026</a>'
               ' <span> (25/11/2026)</span> <br/>'
               f'<a href="{u.replace("ils-forum-2026", "xanh-eu")}">Chuyển đổi xanh sang EU (23/11/2026) Tóm tắt bài</a>'
               '<a href="https://itpc.hochiminhcity.gov.vn/events/-/asset_publisher/L9/content/no-date">Sự kiện không có ngày đăng</a>')
        items = parse_portal_dom(dom, "https://itpc.hochiminhcity.gov.vn", r"/-/asset_publisher/[A-Za-z0-9]+/content/", TZ,
                                 r"\((\d{1,2})/(\d{1,2})/(\d{4})\)", strip_query=True)
        by = {i["link"].rsplit("/", 1)[-1]: i for i in items}
        self.assertEqual(by["ils-forum-2026"]["title"], "Diễn đàn Hỗ trợ Pháp lý Đầu tư 2026")
        self.assertTrue(by["ils-forum-2026"]["published"].startswith("2026-11-25"))
        self.assertEqual(by["xanh-eu"]["title"], "Chuyển đổi xanh sang EU")
        self.assertEqual(by["xanh-eu"]["summary"], "Tóm tắt bài")
        self.assertEqual(by["ils-forum-2026"]["summary"], "")
        self.assertTrue(by["xanh-eu"]["published"].startswith("2026-11-23"))
        self.assertIsNone(by["no-date"]["published"])


if __name__ == "__main__":
    unittest.main()
