# Báo cáo quyết định

## Điều kiện đo

| Mục | Ghi nhận |
|---|---|
| Mode và model thực dùng | mock (không dùng model thật, 0 USD) |
| Lý do chọn ngưỡng trước val | Dùng ngưỡng mẫu: net gain ≥ 4 (+10 pp trên 40 cặp) đủ rõ so với nhiễu, c ≤ 2 và c_protected = 0 để không đánh đổi bài quan trọng, Δtoken ≤ 20 % chống nhồi context. Chốt trước khi có ứng viên. |
| Có dùng ứng viên mẫu hoặc sửa tay không | Không. Ứng viên tự viết từ cụm chunk:edge_empty của dev, không sửa tay. |

## Bảng từ bằng chứng

Chạy `python run.py report-tables` để sinh bảng sau. Không sửa tay.

<!-- tables:auto -->
| Chỉ số | Kết quả |
|---|---|
| Ứng viên | v1 |
| Tệp thay đổi | system_prompt.md |
| SHA-256 cấu hình v0 | 964ede15b100d6215f1234a16d2165c93deacaf6119de153417ed8f2e63e973c |
| SHA-256 cấu hình ứng viên | 3c57af9e0a4b0cba4c7678b2be574a979aebf426dac499b186ca16862c6f93f6 |
| Cụm dev | chunk:edge_empty (3), dedupe:edge_order (3), moving_average:edge_window (3) |
| Dự đoán Δpass | 10.0 pp |
| Dự đoán Δtoken | 3.0 % |
| Cùng đạt / cải thiện b / hồi quy c / cùng trượt | 18 / 9 / 2 / 11 |
| Hồi quy protected | 0 |
| Δpass | 17,50 pp |
| McNemar exact p | 0,0654 |
| Khoảng tin cậy 90 % | 5,00 đến 30,00 pp |
| Δtoken | 9,68 % |
| Quyết định | ACCEPT |
| Rollback | v0, smoke 3/3 |
<!-- /tables:auto -->

## Lập luận

| Mục | Phân tích |
|---|---|
| Mỗi câu thêm vào dựa trên bằng chứng dev nào (task_id, bạn thấy gì) | Câu 1 (giữ batch cuối): source dev-chunk-50ce085b3a và dev-chunk-5a0b7d48d0 lặp `range(0, len(items)-size+1, size)` nên bỏ batch lẻ cuối, trái với issue.md "keep the final partial batch". Câu 2 (từ chối input rỗng và size không dương): issue.md của hai bài ghi "Reject empty input and nonpositive size" nhưng source không kiểm tra. Cả hai bài đều qua test công khai nhưng trượt evaluator. |
| Quyết định là gì, mỗi lý do ứng với ngưỡng nào | ACCEPT (mã 0), release có duyệt rồi rollback về v0. b − c = 7 ≥ 4 (min_net_gain), c = 2 ≤ 2 (max_broken, đúng sát ngưỡng), c_protected = 0, critical = 0, Δtoken = +9,68 % ≤ 20 %. require_significance = false nên p = 0,0654 chỉ để báo cáo, không phải điều kiện. |
| Δpass và Δtoken: dự đoán so với đo thật | Dự đoán +10 pp và +3 % token. Đo được +17,5 pp và +9,68 %. Cả hai đều lệch so với dự đoán: Δpass tốt hơn kỳ vọng 7,5 pp, còn Δtoken cao hơn khoảng 3 lần, tức tôi đã đánh giá thấp chi phí token của hai câu thêm vào (vẫn trong ngưỡng 20 %). |
| Bài nào đổi đạt/trượt, thuộc nhóm lỗi nào. Nêu ít nhất một bài bị làm hỏng (c), nếu không có ghi c = 0 | b = 9: 4 bài chunk (đúng cụm nhắm tới), cộng 1 bài mỗi nhóm merge_config, normalize_name, paginate, parse_ts, round_money. 5 bài ngoài cụm chunk cải thiện dù lesson chỉ nói về chunk; tôi không có giải thích đã kiểm chứng, nên không khẳng định đó là hiệu ứng của lesson. c = 2, cả hai thuộc paginate: val-paginate-cc75e65985 và val-paginate-f342dc4d55 (không protected). Hồi quy cùng nhóm với một bài paginate được cải thiện, cho thấy thay đổi chung của prompt có thể làm lệch nhóm khác. |
| Val còn hạn chế gì (ít mẫu, thiên lệch khi chọn ứng viên) | Chỉ 40 cặp, CI 90 % rộng [5,0, 30,0] pp và p = 0,0654 > alpha 0,10 không đặt làm điều kiện. c = 2 chạm đúng ngưỡng nên chỉ cần thêm một hồi quy là REJECT. Chỉ thử một ứng viên nên ít rủi ro chọn lọc, nhưng val đã được xem một lần. Tác vụ là dữ liệu tự sinh ở mode mock. |
| Held-out so với val, chưa có thì ghi CHƯA ĐO | CHƯA ĐO |
| Bước tiếp theo và cách kiểm chứng | Chờ held-out của giảng viên. Điều tra 2 bài paginate bị hỏng bằng cách đọc trace val v1 so với v0. Thử bản lesson ngắn hơn chỉ cho chunk và kiểm xem c về 0 mà không mất b ở chunk, trên một ứng viên và lượt val mới. |
