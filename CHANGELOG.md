# Thay đổi

## 0.2.1 (2026-12-06): vn-tax-desk 2027

- `vn-tax-desk`: thêm lượt kiểm 10 và 10b (đối chiếu hội thảo MISA "Chính sách thuế mới 2027"): bảng kê 02/TNDN chỉ 5 trường hợp, mua chịu từ 5 triệu cần hợp đồng + biên bản bàn giao, nhân viên trả bằng thẻ cá nhân cần ủy quyền trong quy chế, loại trừ thuế suất 15%/17% với DN liên kết (Luật 67 Điều 18 k4), tiêu chí DNNVV NĐ 80/2021, ngày thông qua luật sửa đổi 20/11/2026, checklist 2027. Nhãn V-, chìa 1.

## 0.2.0 (2026-12-01): research desk

- Thêm `vn-research-desk`: market insight Việt Nam (file chính + case study Vingroup), lấy từ vault của Diem Chu ngày 01/12/2026. Các link tới ghi chú còn trong vault được ghi *(vault Diem Chu)*.
- Thêm `tools/news-radar/`: mã nguồn, cấu hình, 46 bài kiểm tra offline, script chạy hằng ngày. Không có thư mục `data/`. Thư mục ghi ghi chú chỉnh được bằng `RADAR_VAULT`; danh sách theo dõi bỏ nhóm "Family".
- Repo được xác định là repo riêng của core team (GOVERNANCE §4).

## 0.1.0 (2026-12-01): pilot

- Thêm `vn-tax-desk`: sổ văn bản thuế (12 nhóm, các lượt kiểm 1–9, đến 30/11/2026), module TNCN, module GTGT, thẻ cho các thuế khác, mẫu công văn.
- Thêm `vn-legal-desk`: sổ văn bản (đang trống), **sổ xử phạt v0.1** (27/11/2026; 8 nghị định xử phạt mới năm 2026), lịch kiểm hằng tháng.
- Thêm 2 trợ lý nghiên cứu: `tax-researcher`, `law-researcher`.
- Mọi dòng nhập vào đều mới có **chìa 1** (một người kiểm). Chưa dòng nào là V✓✓.
