# Cách đóng góp

## Cách dễ nhất: nhờ Claude của bạn

Mở Claude Code **trong thư mục repo này** (bản bạn đã tải về máy), rồi nói:

> "Đề nghị sửa vn-tax-desk: [điều bạn tìm thấy, kèm link nếu có]. Tạo nhánh mới, sửa dòng trong sổ, ghi verification-log, rồi mở pull request."

Claude sẽ:
1. Tạo một nhánh mới, đặt tên kiểu `tax/nd-xxx-2026`.
2. Sửa hoặc thêm dòng trong sổ, gồm văn bản, điều, câu trích ngắn, link 📜, ngày kiểm và nhãn V / V- / U.
3. Ghi một dòng vào `verification-log.md` của desk đó.
4. Rà xem có lọt tên khách, số tiền hay dữ liệu cá nhân không.
5. Mở pull request, ghi người duyệt là người kiểm lần hai.

Bạn đọc lại rồi đồng ý. Claude không tự gộp vào nhánh chính.

## Không dùng Claude Code?

Sửa file ngay trên trang GitHub (nút bút chì), chọn "Create a new branch", rồi mở pull request.

## Danh sách kiểm trước khi gửi

- [ ] Mỗi điểm mới có link 📜 chính thức (hoặc ghi rõ 🔎 nguồn thứ cấp và nhãn U)
- [ ] Có câu trích ngắn và ngày kiểm
- [ ] Đã xem văn bản còn hiệu lực chưa và có văn bản sửa đổi mới nhất không
- [ ] Không có tên khách, mã số thuế, số tiền thật, email, số điện thoại
- [ ] Không đính kèm PDF hay Word

## Người duyệt (chìa 2)

Tự mở link 📜 và đối chiếu câu trích cùng các con số. Nếu đúng: duyệt pull request và thêm dòng vào `TWO-KEY-CHECKS.md`. Nếu sai: ghi nhận xét ngay trong pull request.
