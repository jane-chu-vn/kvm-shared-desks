# Nội quy nhóm (bản nháp v0.1, chờ 3 thành viên đồng ý)

## 1. Vai trò

| Desk | Người phụ trách (duyệt cuối, chạy kiểm hằng tháng) | Người kiểm lần hai mặc định |
|---|---|---|
| `vn-tax-desk` | Diem Chu | Thành viên 2 hoặc 3 (khi tham gia) |
| `vn-legal-desk` | Diem Chu | Thành viên 2 hoặc 3 (khi tham gia) |
| `vn-research-desk` (market insight + News Radar) | Diem Chu | Thành viên 2 hoặc 3 (khi tham gia) |
| Kho (quyền Admin, phát hành) | Diem Chu | – |

Giai đoạn đầu (từ 01/12/2026), Diem Chu xây dựng trước, 2 thành viên còn lại đóng góp dần. Mọi thành viên đều được đề nghị sửa ở mọi desk. Khi một thành viên đã đóng góp đều, nhóm có thể chuyển vai trò phụ trách một desk cho người đó.

**Trong lúc chỉ có một người xây dựng:** các dòng chỉ có chìa 1, chưa có V✓✓. Việc đầu tiên của mỗi thành viên mới là kiểm lần hai 5 dòng (xem gợi ý trong [TWO-KEY-CHECKS.md](TWO-KEY-CHECKS.md)).

## 2. Quy tắc hai chìa (chất lượng)

- **Chìa 1:** người thêm hoặc sửa một dòng phải ghi văn bản, điều khoản, câu trích ngắn, link 📜 và ngày kiểm, kèm nhãn **V / V- / U**.
- **Chìa 2:** một thành viên **khác** tự mở link 📜, đối chiếu câu trích và con số, rồi ghi vào [TWO-KEY-CHECKS.md](TWO-KEY-CHECKS.md). Dòng có cả hai chìa được gọi là **V✓✓**.
- Các dòng nhập ngày 01/12/2026 mới có chìa 1. Chúng giữ nhãn cũ và chờ chìa 2.
- Chưa có chìa 2 thì vẫn dùng được, nhưng trước khi đưa cho khách, người dùng phải tự mở link 📜.
- Hai người không thống nhất được thì người phụ trách desk quyết định, và ghi cả hai cách hiểu vào phần "Conflicts" của sổ.

## 3. Nhịp làm việc

- **Ngày làm việc đầu tiên mỗi tháng:** người phụ trách `vn-legal-desk` chạy kiểm sổ xử phạt (§5 của sổ). Người phụ trách `vn-tax-desk` chạy kiểm các dòng quá 90 ngày.
- **Phát hành hằng tháng:** gộp các thay đổi đã duyệt, tăng số phiên bản (0.1.0 → 0.2.0), ghi [CHANGELOG.md](CHANGELOG.md). Thành viên chạy `/plugin marketplace update kvm-shared-desks`.

## 4. Bảo mật và dữ liệu

- Đây là repo **riêng của core team, không public**. Repo được chứa: kiến thức pháp lý và thị trường, phương pháp nội bộ, mã nguồn công cụ (News Radar), mẫu trống.
- **Không bao giờ có:** dữ liệu khách hàng thật hoặc danh sách lead có tên, dữ liệu cá nhân, số tiền hợp đồng thật, khóa API, mật khẩu, file PDF hay Word của văn bản.
- Dữ liệu riêng và dữ liệu do radar tạo ra (`tools/news-radar/data/`) nằm trên máy từng người, ngoài repo.
- Tìm kiếm trên web chỉ dùng từ khóa chung, không đưa tên khách vào.
- Không đưa repo ra public, và không mời thêm người ngoài core team, khi cả 3 người chưa đồng ý.

## 5. Sở hữu và trách nhiệm (cần 3 người thống nhất)

- Nội dung do ai đóng góp thì ghi công người đó. Cả nhóm được dùng nội dung cho công việc của mình.
- Chỉ đưa nội dung ra ngoài nhóm khi cả 3 người đồng ý.
- Mỗi người tự chịu trách nhiệm với khách của mình. Đầu ra gửi khách phải có câu miễn trừ ("không phải ý kiến tư vấn chính thức").
- Một thành viên rời nhóm thì bị gỡ quyền truy cập repo. Phần đã đóng góp ở lại trong repo.
- ⚠️ Các điểm sở hữu trí tuệ và trách nhiệm ở mục này là **bản nháp, chưa kiểm pháp lý**. Nếu nhóm mở rộng hoặc thu phí, cần một thỏa thuận góp nội dung bằng văn bản.
