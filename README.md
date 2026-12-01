# KVM Shared Desks

Kho desk của **core team** (3 người), **riêng tư, không public**. Mỗi người dùng Claude riêng của mình, nhưng mọi người cùng dùng một bộ **desk nghiệp vụ**: cách làm việc, sổ đăng ký văn bản luật có link chính thức, và nhãn kiểm chứng V/U.

**Phiên bản 0.2.0 (01/12/2026)** gồm 3 desk:

| Desk | Làm gì | Dữ liệu |
|---|---|---|
| `vn-tax-desk` | Nghiên cứu thuế Việt Nam: 12 nhóm thuế, module sâu cho TNCN và GTGT, mẫu công văn | [desks/vn/tax/](plugins/vn-desks/desks/vn/tax/) |
| `vn-legal-desk` | Nghiên cứu pháp luật Việt Nam ngoài thuế; **sổ xử phạt** theo lĩnh vực, kiểm lại hằng tháng | [desks/vn/legal/](plugins/vn-desks/desks/vn/legal/) |
| `vn-research-desk` | Market insight Việt Nam (thị trường vốn, grant, quỹ, ngành, case study doanh nghiệp niêm yết) và **News Radar** (báo cáo tin mỗi sáng) | [desks/vn/research/](plugins/vn-desks/desks/vn/research/) · [tools/news-radar/](tools/news-radar/) |

Mỗi desk có thêm một trợ lý nghiên cứu (`tax-researcher`, `law-researcher`), chỉ đọc, chuyên tìm văn bản gốc và trích dẫn. Quy tắc chung của mọi desk: [desk-standard](plugins/vn-desks/desks/_shared/desk-standard.md).

## Cài vào Claude Code của bạn (một lần)

1. Chấp nhận lời mời vào repo trên GitHub. Máy của bạn cần đăng nhập được GitHub, vì repo là riêng tư.
2. Trong Claude Code, gõ:
   ```
   /plugin marketplace add jane-chu-vn/kvm-shared-desks
   /plugin install vn-desks@kvm-shared-desks
   ```
3. Khởi động lại Claude Code. Sau đó hỏi thử: *"vn tax desk: ngưỡng doanh thu miễn thuế TNDN năm 2026 là bao nhiêu?"*

**Lấy bản mới mỗi tháng:** `/plugin marketplace update kvm-shared-desks`

## Muốn sửa hoặc thêm nội dung

Đọc [CONTRIBUTING.md](CONTRIBUTING.md). Tóm tắt: không sửa thẳng vào nhánh chính. Mỗi thay đổi đi qua một "đề nghị sửa" (pull request), có link 📜, câu trích và ngày kiểm, và cần **một người khác duyệt** (quy tắc hai chìa).

## Ba điều không bao giờ được làm

1. Đưa dữ liệu khách hàng hay dữ liệu cá nhân lên repo: tên khách, mã số thuế, số tiền hợp đồng, hồ sơ, email, số điện thoại; hoặc khóa API, mật khẩu.
2. Đưa văn bản luật dạng PDF hay Word lên repo. Chỉ lưu link và câu trích ngắn.
3. Dùng nội dung desk như ý kiến tư vấn chính thức. Đây là nghiên cứu có AI hỗ trợ, cần luật sư hoặc đại lý thuế rà soát.

Nội quy đầy đủ: [GOVERNANCE.md](GOVERNANCE.md) · Thay đổi: [CHANGELOG.md](CHANGELOG.md) · Kiểm lần hai: [TWO-KEY-CHECKS.md](TWO-KEY-CHECKS.md)
