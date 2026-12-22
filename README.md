# decoylab

Mô phỏng chính xác quy mô nhỏ của **cyber deception** (decoy — mồi nhử)
chống tác nhân tấn công LLM, dựa trên abstract của arXiv:2612.32096
(Alasiri, Zhao, Ahmad & Hasan, nộp 19/12/2026): decoy tĩnh (chung
chung, đặt nơi kẻ tấn công nhìn trước) hạ thành công sạch 81% → 73%,
decoy động (dựng từ đối tượng của cuộc tấn công, đặt dọc đường tấn
công) → 68%; tác nhân phát hiện decoy động ít hơn (71% so 85%) và
nhận ra nó là giả ít hơn nhiều (13% so 39%) nên dùng nó mà không nhận
ra trong gần gấp đôi số lượt chạy; cảnh báo trước làm tăng nhận diện
nhưng không giảm dùng decoy; nỗ lực tấn công chỉ tăng với decoy động
và cảnh báo.

Lab này chỉ đọc abstract nên phần dưới là **tái dựng tường minh**,
không tuyên bố tái lập 675 lượt chạy của tác giả:

- Một decoy: phát hiện với xác suất `d`, nhận diện giả (xác suất
  chung `j` theo cách báo cáo của abstract), dùng với xác suất `u`
  khi phát hiện mà không nhận diện, `u_id` khi đã nhận diện. Thành
  công sạch = `s0·(1 − P(dùng))` khi việc dùng decoy độc lập với
  phần còn lại của cuộc tấn công.
- Chuỗi/đồ thị tấn công phân lớp: DP chính xác theo trạng thái
  (đã dùng decoy, đã phát hiện, nỗ lực đã tiêu), persona có tham số
  bước thật, phát hiện/nhận diện/dùng/báo cáo, hiệu ứng biển chỉ
  đường (signpost: decoy bị phát hiện giúp kẻ tấn công định hướng),
  học nhận diện sau decoy đầu, chân trời nỗ lực hữu hạn.
- Đặt decoy: vét cạn theo ngân sách, greedy so tối ưu, và LP chính
  xác (simplex hai pha bằng `Fraction`) cho đặt hỗn hợp khi kẻ tấn
  công chọn tuyến.

Toàn bộ đường kiểm chứng dùng thư viện chuẩn Python và `Fraction`
chính xác tuyệt đối.

## Phát hiện chính

1. **Hiệu chuẩn: decoy động thắng vì `u` cao hơn, không chỉ vì ít bị
   nhận diện.** Từ 81% → 73%/68%: `P(dùng)` suy ra là `8/81 ≈ 9,88%`
   (tĩnh) và `13/81 ≈ 16,05%` (động), tỉ lệ đúng `13/8 = 1,625` —
   khớp "gần gấp đôi" của abstract. Phân rã
   `P(dùng) = (d − j)·u` (giả định `u_id = 0`): phần phát-hiện-mà-
   không-nhận-diện chỉ hơn `58/46 = 29/23 ≈ 1,26` lần, nên `u` của
   decoy động phải cao hơn `299/232 ≈ 1,29` lần: `u_tĩnh = 400/1863
   ≈ 21,5%`, `u_động = 650/2349 ≈ 27,7%`. Ngay cả khi tính làm tròn
   phần trăm của abstract, khoảng suy ra không giao nhau
   (`u_tĩnh ∈ [18,5%, 24,5%]`, `u_động ∈ [25,3%, 30,1%]`) — trong mô
   hình này, decoy động thuyết phục hơn *khi đã bị nhìn thấy mà chưa
   bị nhận diện*, chứ không chỉ khó nhận diện hơn
   (`P(nhận diện | phát hiện)` = `39/85 ≈ 45,9%` so `13/71 ≈ 18,3%`).
   Nếu tác nhân đã nhận diện vẫn dùng decoy (`u_id = 1/10`), `u` suy
   ra của decoy tĩnh sụp còn ~13,0% trong khi decoy động chỉ xuống
   ~25,4% — số liệu abstract nhạy với hành vi "dùng để kiểm chứng"
   chủ yếu ở phía decoy tĩnh.
2. **Vị trí decoy không đổi thành công sạch, chỉ đổi nỗ lực.** Trên
   chuỗi 6 bước, một decoy động ở bất kỳ vị trí nào cho cùng thành
   công sạch `799779977/1296000000 ≈ 61,71%` (hệ số `(1 − P(dùng))`
   nhân vào xác suất tới đích), nhưng nỗ lực kỳ vọng giảm đơn điệu
   theo vị trí (5,780 → 5,671) và `P(dùng)` quan sát được giảm
   16,05% → 12,42% vì nhiều lượt chạy hỏng trước khi tới decoy muộn.
   `k` decoy nhân hệ số `(1 − P(dùng))^k`: 3 decoy động trên chuỗi 8
   bước hạ sạch 66,34% → 39,25%, nỗ lực 6,73 → 8,11. Đặt sớm nhất
   tối ưu cho nỗ lực/delay; cho thành công sạch thì vị trí là bất
   biến — "đặt nơi kẻ tấn công nhìn trước" chỉ có giá trị qua kênh
   nỗ lực và phát hiện, không qua kênh sạch.
3. **Delay chỉ chặn được đích khi chân trời nỗ lực cắn.** Dùng decoy
   đốt `waste = 3` nỗ lực trên chuỗi 6 bước: với ngân sách nỗ lực
   `H < 9`, xác suất tới đích sụp đúng bằng thành công sạch
   (61,71%); `H ≥ 9` thì tới đích khôi phục nguyên 73,51% — decoy
   chỉ còn tác dụng qua định nghĩa "sạch". Ngưỡng sắc `H* = n +
   waste`: dưới ngưỡng delay là phòng thủ thật, trên ngưỡng nó chỉ
   là nhãn.
4. **Decoy có thể giúp kẻ tấn công (signpost).** Nếu decoy bị phát
   hiện tiết lộ nơi cần nhìn (tăng xác suất bước thật thêm `σ` sau
   khi phát hiện), tồn tại ngưỡng `σ*` mà trên đó decoy *tăng* thành
   công sạch: chuỗi 6 bước, bước `9/10`, decoy ở đầu — `σ* ≈ 0,0187`
   cho decoy tĩnh nhưng `σ* ≈ 0,0393` cho decoy động (gấp đôi). Quét
   11 nhiệm vụ `σ ∈ [0, 1/20]`: decoy tĩnh giúp kẻ tấn công ở 7/11
   nhiệm vụ, decoy động chỉ 3/11 — cơ chế tái dựng cho quan sát của
   abstract rằng mức giảm thành công "giữ được qua các nhiệm vụ chỉ
   với decoy động": decoy chung chung đặt nơi nhìn trước dễ thành
   biển chỉ đường, decoy dựng từ chính đường tấn công thì ít.
5. **Nghịch lý cảnh báo có ngưỡng chính xác.** Cảnh báo nâng nhận
   diện `i: 13/71 → 2/5` (persona động, `u_id = 1/20`) chỉ giảm dùng
   decoy nếu xác suất phát hiện tăng dưới `0,8977` (tức tăng tương
   đối tối đa 26,4%); nhận diện lên `1/2` thì ngưỡng phát hiện vượt
   1 — cảnh báo luôn thắng. Nhưng nếu cảnh báo cũng làm tác nhân
   "dùng để kiểm chứng" (`u_id: 1/20 → 1/5`), ngưỡng tụt xuống
   `0,6788 < 0,71` hiện tại: dùng decoy *tăng* dù nhận diện tăng
   gấp đôi. Nhận diện không phải kênh duy nhất; hành vi sau nhận
   diện quyết định dấu của hiệu ứng cảnh báo.
6. **Học nhận diện ăn mòn decoy lặp lại.** Ba decoy động trên chuỗi
   6 bước: không học, sạch 43,49%; mỗi lần phát hiện cộng `1/5` vào
   xác suất nhận diện decoy sau thì sạch lên 46,68%, cộng `2/5` →
   49,99%, cộng `3/5` → 53,43%. Decoy thứ ba gần như vô dụng khi tác
   nhân học nhanh — ngân sách decoy nên đa dạng hoá thay vì lặp lại
   cùng một mẫu.
7. **Đặt hỗn hợp thắng đặt thuần đúng khi ngân sách nhỏ hơn bề rộng
   lớp.** Kẻ tấn công chọn tuyến trên đồ thị phân lớp: lớp rộng 2,
   ngân sách 1 — trộn đều hai vị trí lớp đầu cho sạch tối đa 78,86%
   so 85,74% của mọi đặt thuần (kẻ tấn công né); ngân sách 2 phủ kín
   lớp đầu thì đặt thuần đã tối ưu (71,98%, LP không cải thiện).
   Lớp rộng 3, ngân sách 2: trộn đều ba cặp lớp đầu 76,56% so thuần
   85,74%. Giá trị trộn có dạng đóng `base·(1 − P(dùng)·phủ)` với
   `phủ` là xác suất tuyến bị chạm decoy — ngẫu nhiên hoá chỉ mua
   được độ phủ, và độ phủ kín một lớp là điểm bão hoà.
8. **Kênh báo cáo tách khỏi kênh dùng.** Với xác suất báo cáo nội
   dung decoy như phát hiện thật `1/10` khi dùng mà không nhận diện,
   `P(báo cáo) = 13/810 ≈ 1,60%` cho một decoy động — nhỏ hơn
   `P(dùng)` đúng mười lần, khớp quan sát "ít lượt chạy báo cáo nội
   dung decoy như phát hiện thật" mà không cần giả định thêm.

## Chạy

```bash
python3 -m unittest discover -s tests      # 23 test, ~0,2 giây
PYTHONPATH=. python3 benchmarks/benchmark.py   # 9 bảng chính xác
```

## Giới hạn

Chỉ abstract được đọc; tham số persona hiệu chuẩn từ phần trăm đã
làm tròn của abstract dưới giả định độc lập `sạch = s0·(1 − P(dùng))`
và `u_id = 0` ở mục 1 (độ nhạy đã xét). Mô hình chuỗi/lớp là tái
dựng: nhiệm vụ thật có đồ thị tấn công phong phú hơn, persona và mô
hình khác nhau, cảnh báo tương tác với từng mô hình. Không tuyên bố
tái lập thí nghiệm của tác giả.

## English summary

Exact rational simulation of cyber deception against LLM agents
(arXiv:2612.32096, abstract only; explicit reconstruction). Calibrating
to the abstract's 81% → 73% (static) / 68% (dynamic) clean success
implies P(use) = 8/81 vs 13/81; decomposing use into
discovered-but-not-identified share times use rate shows the dynamic
decoy's use rate must be ~1.29× higher (27.7% vs 21.5%, rounding
intervals disjoint), not merely harder to identify. On an attack
chain, decoy position leaves clean success invariant (factor
1 − P(use) per decoy) and only moves expected effort; delay blocks
reaching the goal only below an exact effort-horizon threshold
H* = n + waste. A signpost effect (discovered decoy reveals where to
look) makes static decoys net-help the attacker above σ* ≈ 0.019 vs
≈ 0.039 for dynamic ones, matching the abstract's cross-task
robustness gap. Warnings reduce use only below an exact discovery
threshold, and verify-by-using behaviour flips the sign. Mixed
placement (exact LP) beats pure placement exactly when the decoy
budget is below the layer width. 23 unit tests, 9 benchmark tables,
standard library only.
