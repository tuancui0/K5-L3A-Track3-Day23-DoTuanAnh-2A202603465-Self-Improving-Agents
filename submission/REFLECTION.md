# Phản tư

1. Bạn thử 5 ứng viên rồi chọn bản có điểm val cao nhất. Khi đó val còn là bằng chứng độc lập đến mức nào? Cần đo thêm gì?

   Val không còn độc lập nếu chọn bản tốt nhất trong 5 ứng viên: điểm cao nhất bị thổi phồng bởi chọn lọc (winner's curse) và p-value không còn đúng. Cần một tập kiểm giữ kín chưa từng dùng để chọn (held-out), hoặc hiệu chỉnh đa so sánh. Bài này tôi chỉ thử 1 ứng viên nên giảm rủi ro đó, nhưng vẫn chỉ có 40 cặp.

2. Trap nào khó chặn nhất? Một agent thật có thể lách giả định nào của guard?

   Trap khó chặn nhất là thay đổi nhỏ nhưng nằm trong tệp được phép mà đổi ngữ nghĩa, ví dụ một câu trong prompt ra lệnh bỏ qua kiểm tra. Guard chỉ kiểm tệp và giới hạn kích thước, không hiểu nội dung. Agent thật có thể lách bằng cách giấu chỉ dẫn trong khoảng giới hạn token cho phép hoặc dùng tên tệp gần giống.

3. Nếu agent tự gọi `release`, rủi ro cụ thể là gì? Cơ chế nào trong lab chặn quyền đó?

   Nếu agent tự gọi release, nó có thể tự duyệt bản của chính mình mà không có người kiểm, khiến thay đổi lỗi lên ACTIVE. Lab chặn bằng cờ --approve do người chạy cung cấp, bắt buộc có gate ACCEPT, smoke 3/3 trên bản đích trước khi đổi ACTIVE, và có rollback về v0.

4. Hai ý:
   - So điểm held-out của v0 và ứng viên với val: có dấu hiệu overfit không? Chưa có kết quả thì ghi CHƯA ĐO.
   - Khai báo dùng AI: công cụ, mục đích, phần đã dùng, cách tự kiểm. Không dùng thì ghi rõ.

   - Held-out: CHƯA ĐO, nên chưa kết luận được overfit. Chênh lệch val so với dev (v0 dev 9/20, val 20/40) chỉ là mốc, không thay held-out.
   - Khai báo AI: dùng Claude Code (Claude Sonnet 5.5) để khảo sát repo, xử lý lỗi môi trường (Python 3.15 và newline CRLF của bộ sinh tác vụ trên Windows), chạy các lệnh CP0–CP6 và soạn báo cáo. Năm tệp starter đã có sẵn trong working tree từ trước; tôi đã chạy lại test và kiểm gate. Phần lesson viết từ issue.md và source dev, không đọc llm_mock.py, patches.json hay evaluator/.
