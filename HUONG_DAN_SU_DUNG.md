# Hướng dẫn sử dụng: bộ công cụ “CSV toạ độ Việt Nam” trong QGIS

Plugin **csv2shp_vn 2.1.0** · thử trên **QGIS 3.36.0** · cập nhật 16/09/2026

Cả 21 hình trong tài liệu đều được chụp trực tiếp từ QGIS (điều khiển qua cổng 9876)
trong lúc chạy công cụ trên file mẫu `RTK_HP_demo3000.csv` (3000 điểm đo RTK).
Mọi con số trong bài đều là kết quả của chính lần chạy đó, không phải số minh hoạ.

> [!WARNING]
> **Đọc mục này trước khi xuất toạ độ VN-2000 quốc gia.** Bản 2.1.0 (giống 2.0.0) có lỗi: với một số
> cách đặt tham số, toạ độ VN-2000 quốc gia ghi ra bị **lệch khoảng 224 m** mà công cụ
> không báo gì. Hướng dẫn này chỉ dùng những cách đặt đã đo và cho kết quả đúng. Bảng đo
> chi tiết nằm ở [mục 10](#10-lỗi-đã-biết-ở-bản-210).

---

## Mục lục

0. [Chọn nhanh cấu hình](#0-chọn-nhanh-cấu-hình)
1. [Cài đặt plugin](#1-cài-đặt-plugin)
2. [Mở công cụ trong QGIS](#2-mở-công-cụ-trong-qgis)
3. [Chuẩn bị dữ liệu](#3-chuẩn-bị-dữ-liệu)
4. [Bước 1: Phân tích CSV](#4-bước-1-phân-tích-csv)
5. [Bước 2: Chuyển CSV sang lớp điểm](#5-bước-2-chuyển-csv-sang-lớp-điểm)
6. [Bước 3: Kiểm tra kết quả](#6-bước-3-kiểm-tra-kết-quả)
7. [Giải kinh tuyến trục từ lớp có sẵn](#7-giải-kinh-tuyến-trục-từ-lớp-có-sẵn)
8. [Chạy hàng loạt nhiều file](#8-chạy-hàng-loạt-nhiều-file)
9. [Gọi từ Python Console](#9-gọi-từ-python-console)
10. [Lỗi đã biết ở bản 2.1.0](#10-lỗi-đã-biết-ở-bản-210)
11. [Xử lý sự cố thường gặp](#11-xử-lý-sự-cố-thường-gặp)

---

## 0. Chọn nhanh cấu hình

| Bạn cần | Cột X / Cột Y | Hệ toạ độ NGUỒN | Hệ toạ độ ĐẦU RA | Định dạng | Bản 2.1.0 |
|---|---|---|---|---|---|
| **Toạ độ VN-2000 quốc gia** (hồ sơ địa chính) | `lon` / `lat` | Chọn hệ có sẵn → `EPSG:4326` | Dựng múi chiếu → kinh tuyến trục, múi, **VN-2000 quốc gia** | **GeoPackage** | ✅ sai số 0,000 m |
| Giữ nguyên hệ của máy RTK (WGS84 TM) | để trống | Tự dò từ dữ liệu | Dựng múi chiếu → kinh tuyến trục, múi, **WGS84 TM** | Shapefile hoặc GeoPackage | ✅ 0,001 m |
| Kinh/vĩ độ cho WebGIS, Google Earth | để trống | Tự dò từ dữ liệu | Chọn hệ có sẵn → `EPSG:4326` | tuỳ ý | ✅ 0,001 m |
| VN-2000 quốc gia, file chỉ có X/Y (không có kinh/vĩ độ) | — | — | — | — | ⚠ đi hai bước, xem [mục 10.3](#103-cách-làm-đúng-trong-lúc-chờ-bản-sửa) |
| VN-2000 quốc gia, **bắt buộc Shapefile** | — | — | — | — | ⚠ chưa có cách đúng hoàn toàn, xem [mục 10.3](#103-cách-làm-đúng-trong-lúc-chờ-bản-sửa) |

**Không** để *Tự dò* cho hệ nguồn khi đầu ra là VN-2000 quốc gia. Đây chính là lỗi B ở mục 10.

---

## 1. Cài đặt plugin

Sản phẩm chỉ gồm **một file `dist/csv2shp_vn.zip`** cài vào QGIS; không có chương trình
nào chạy riêng ngoài QGIS.

1. **Plugins → Manage and Install Plugins…**
2. Chọn thẻ **Install from ZIP** (1), trỏ tới `dist/csv2shp_vn.zip` (2), bấm
   **Install Plugin** (3).

![Cài plugin từ file ZIP](docs_img/huong_dan/hinh_01_cai_dat_zip.png)

*Hình 1. Cài plugin từ file ZIP.*

3. Kiểm tra lại ở thẻ **Installed** (1): gõ `CSV toa do` vào ô lọc (2). Plugin
   **CSV toa do Viet Nam** (3) phải được đánh dấu và có *Installed version* **2.1.0**.

![Plugin đã cài](docs_img/huong_dan/hinh_02_plugin_da_cai.png)

*Hình 2. Plugin đã cài, phiên bản 2.1.0.*

> [!NOTE]
> Máy nào từng dùng `CSV2SHP_VN.exe` (bản có cửa sổ riêng): không cần chương trình đó
> nữa. Cứ cài file ZIP như trên, QGIS tự gỡ plugin cũ rồi cài bản mới.

---

## 2. Mở công cụ trong QGIS

Có ba cách, cùng mở một hộp thoại:

1. **Processing Toolbox**: menu **Processing → Toolbox** (`Ctrl+Alt+T`), kéo xuống nhóm
   **CSV toa do Viet Nam** (tên nhà cung cấp, viết không dấu) → **CSV toạ độ Việt Nam**,
   rồi nhấp đúp vào tên thuật toán.
2. **Menu Vector → CSV toạ độ Việt Nam**, chọn một trong ba mục.
3. **Nút trên thanh công cụ Vector** (biểu tượng ghim trên nền bản đồ xanh): mở thẳng
   thuật toán 2, là việc làm thường xuyên nhất.

![Ba cách mở công cụ](docs_img/huong_dan/hinh_03_processing_toolbox.png)

*Hình 3. Ba cách mở công cụ: Processing Toolbox (1), menu Vector (2), nút trên thanh công cụ (3).*

| Thuật toán | Dùng khi |
|---|---|
| **1. Phân tích CSV** | muốn biết file có những cột gì và đang ở hệ toạ độ nào. Không ghi lớp. |
| **2. CSV sang lớp điểm** | chuyển CSV thành lớp điểm, có đổi hệ toạ độ. |
| **3. Giải kinh tuyến trục từ lớp có sẵn** | có một lớp với trường X/Y nhưng không rõ nó dùng kinh tuyến trục nào. |

Chạy hàng loạt, ghép vào Model hay gọi từ Python thì vẫn dùng Processing Toolbox
(mục 8, 9).

---

## 3. Chuẩn bị dữ liệu

Công cụ đọc file CSV chứa toạ độ điểm. File mẫu gồm 12 cột, 3000 dòng, bảng mã UTF-8
(có BOM), phân cách bằng dấu phẩy:

| Cột | Ý nghĩa thật (theo giá trị) |
|---|---|
| `lat`, `lon` | vĩ độ, kinh độ WGS84 (độ thập phân) |
| `lat1`, `lon1` | **Northing / Easting** WGS84 TM, kinh tuyến trục 107°45′, múi 3° (mét) |
| `elev`, `ele1` | độ cao |
| `Fiexed` | trạng thái nghiệm RTK (toàn bộ là `Fixed`) |
| `h` | giờ đo (12:07:27 → 12:46:43) |
| `wgs` | `WGS84:107.75:3` = WGS84 TM, KTT 107,75°, múi 3° |

![Bảng thuộc tính của CSV gốc](docs_img/huong_dan/hinh_04_csv_goc.png)

*Hình 4. CSV gốc mở trong QGIS. (A) `lat`/`lon` là độ; (B) `lat1`/`lon1` mang tên
“vĩ độ/kinh độ” nhưng chứa 2 334 464 và 472 702, tức là toạ độ mét.*

Đây là tình huống rất hay gặp: **tên cột sai**. Vĩ độ không thể bằng 2 334 464, nên
công cụ dò cột theo miền giá trị chứ không tin tên cột.

> [!NOTE]
> Nếu mở CSV bằng cách kéo-thả vào QGIS (như hình 4), mọi cột đều là **chuỗi**
> (các số canh trái). Việc này không ảnh hưởng đến thuật toán 1 và 2 vì chúng đọc thẳng
> file CSV, nhưng **có** ảnh hưởng đến thuật toán 3 ([mục 7](#7-giải-kinh-tuyến-trục-từ-lớp-có-sẵn)).

---

## 4. Bước 1: Phân tích CSV

Nên chạy bước này đầu tiên với mọi file mới: nó cho **bằng chứng bằng số** trước khi bạn
chọn hệ toạ độ.

### 4.1. Đặt tham số

![Hộp thoại thuật toán 1](docs_img/huong_dan/hinh_05_tt1_hop_thoai.png)

*Hình 5. Hộp thoại “1. Phân tích CSV”.*

1. **File CSV**: chọn file cần phân tích.
2. **Advanced Parameters**: *Bảng mã*, *Dấu phân cách* để **Tự dò**; *Số dòng lập hồ sơ*
   mặc định 50 000 là đủ.
3. **Báo cáo phân tích**: nơi ghi file HTML (để trống thì QGIS tạo file tạm).
4. Bấm **Run**.

### 4.2. Đọc nhật ký

![Nhật ký thuật toán 1](docs_img/huong_dan/hinh_06_tt1_nhat_ky.png)

*Hình 6. Tab Log sau khi chạy (khoảng 1 giây với 3000 dòng).*

1. Kết luận: hệ nguồn là **VN TM 107°45′ / múi 3° / WGS84 TM**, sai số khớp **0,0004 m**,
   *“khớp rất tốt, kết luận đáng tin cậy”*.
2. Các đầu ra: `X_COL = lon1`, `Y_COL = lat1`, `SRC_CRS_LABEL`…
3. QGIS báo đã có báo cáo HTML.

> [!IMPORTANT]
> Đầu ra `SRC_CRS` (chuỗi `PROJ4:+proj=tmerc …`) **đừng** dán sang ô hệ toạ độ của
> thuật toán 2, và đừng nối nó sang thuật toán 2 trong Model. QGIS tự ghép chuỗi này thành
> EPSG:5899 (VN-2000 quốc gia), khiến lớp kết quả lệch ≈ 224 m (lỗi A, mục 10).
> Chỉ dùng **nhãn** `SRC_CRS_LABEL` để biết kinh tuyến trục, múi và datum.

### 4.3. Mở báo cáo HTML

Báo cáo xuất hiện ở bảng **Results Viewer** (1). Nhấp đúp vào dòng đó, hoặc bấm đường
dẫn (2), để mở bằng trình duyệt.

![Results Viewer](docs_img/huong_dan/hinh_07_tt1_results_viewer.png)

*Hình 7. Bảng Results Viewer.*

![Báo cáo phân tích CSV](docs_img/huong_dan/hinh_08_tt1_bao_cao.png)

*Hình 8. Báo cáo HTML của thuật toán 1.*

Cách đọc báo cáo:

- **Kết luận**: `lon1` (#4) là X, `lat1` (#3) là Y, dữ liệu là *toạ độ mét (chiếu)*.
- **Xếp hạng phương án kinh tuyến trục**: công cụ chiếu kinh/vĩ độ trong file sang từng
  múi rồi so với X/Y cũng trong file. Phương án ★ tái lập đúng X/Y với sai số
  **0,0004 m**. Phương án kế tiếp (cùng kinh tuyến, nhưng là VN-2000 quốc gia) sai
  **224,0751 m**. Cột *sai số sau khi trừ lệch đều* chỉ còn 0,0005 m, nghĩa là đúng kinh
  tuyến và múi nhưng **sai datum**, lệch đều dX/dY = −194,281 / 111,645 m.
- **Kiểm tra ngược**: X/Y chuyển ngược về kinh/vĩ độ nằm trong Việt Nam và sát kinh tuyến trục.
- **Hồ sơ từng cột**: kiểu, miền giá trị, số ô trống và giá trị mẫu của 12 cột.

> **Kết luận từ bước 1 cho file mẫu:** máy RTK xuất **WGS84 TM**, KTT **107°45′**,
> múi **3°**. File có đủ `lat/lon`, nên ở bước 2 ta đi từ `lat/lon` để có toạ độ VN-2000
> quốc gia đúng.

---

## 5. Bước 2: Chuyển CSV sang lớp điểm

Ví dụ dưới đây là cấu hình dùng cho **hồ sơ VN-2000 quốc gia** (dòng đầu bảng ở mục 0).

### 5.1. Tham số chính

![Tham số chính của thuật toán 2](docs_img/huong_dan/hinh_09_tt2_tham_so_chinh.png)

*Hình 9. Tham số chính. Các vùng nét đứt là ô công cụ bỏ qua ở chế độ đã chọn.*

1. **File CSV nguồn**: `RTK_HP_demo3000.csv`.
2. **Cột X / Cột Y**: gõ `lon` và `lat` (tên cột, không phân biệt hoa thường, hoặc số thứ tự
   đếm từ 0). Để trống cả hai thì công cụ tự dò, nhưng với file mẫu nó sẽ chọn `lon1/lat1`.
3. **Hệ toạ độ NGUỒN**: *Chọn hệ toạ độ có sẵn (EPSG…)* → `EPSG:4326 - WGS 84`.
   Ba ô “→ kinh tuyến trục / bề rộng múi / datum” bên dưới bị bỏ qua ở chế độ này.
4. **Hệ toạ độ ĐẦU RA**: *Dựng múi chiếu TM Việt Nam*. Ô “→ hệ toạ độ” ngay dưới bị bỏ qua.
5. Ba ô của múi chiếu đầu ra:
   - **kinh tuyến trục**: `107°45′ (107.7500)`. Danh sách có kèm gợi ý tỉnh, nhưng chỉ là
     gợi ý; với hồ sơ địa chính hãy đối chiếu quyết định của Sở TN&MT địa phương;
   - **bề rộng múi**: `3°`;
   - **datum**: `VN-2000 quốc gia (có 7 tham số dịch datum)`.
6. **Lớp điểm đầu ra**: `…/ket_qua/RTK_HP_VN2000.gpkg`, **GeoPackage** (xem 5.4).

Ba chế độ xác định hệ toạ độ:

| Chế độ | Ô được đọc | Ghi chú |
|---|---|---|
| Tự dò từ dữ liệu *(chỉ có ở NGUỒN)* | không | CSV phải có **cả** kinh/vĩ độ lẫn toạ độ mét |
| Chọn hệ toạ độ có sẵn (EPSG…) | → hệ toạ độ | dùng cho `EPSG:4326` hoặc mã EPSG chuẩn |
| Dựng múi chiếu TM Việt Nam | → kinh tuyến trục, → bề rộng múi, → datum | dùng cho mọi múi VN-2000 / WGS84 TM |

### 5.2. Tham số nâng cao

![Tham số nâng cao](docs_img/huong_dan/hinh_10_tt2_tham_so_nang_cao.png)

*Hình 10. Nhóm Advanced Parameters. Ba ô đầu thường để mặc định (Tự dò, 50 000 dòng).*

1. **Bảng mã khi ghi Shapefile**: `UTF-8 (giữ được dấu tiếng Việt)`. Khi chạy từ hộp
   thoại, lựa chọn này hiện **bị bỏ qua** (lỗi D), xem 5.4.
2. **Quy tắc đặt tên trường**: *Tự động theo định dạng đầu ra*. Shapefile sẽ bị cắt tên
   ≤ 10 ký tự và bỏ dấu; GeoPackage/PostGIS giữ nguyên tên gốc.
3. **Chỉ giữ các cột này / Bỏ các cột này**: danh sách tên hoặc số thứ tự, cách nhau dấu
   phẩy, ví dụ `lat,lon,Fiexed,wgs`. Để trống = giữ tất cả.
4. **Sửa trường / thêm trường mới**: bấm `…` để mở bảng (xem 5.3).
5. **Thêm 2 trường toạ độ theo hệ đầu ra**: bật để có thêm trường `x`, `y` (hoặc `lon`,
   `lat` nếu đầu ra là kinh/vĩ độ). Nên bật: bước 6.3 cần hai trường này.
6. **Dừng nếu kiểm tra ngược hệ toạ độ báo lỗi**: mặc định tắt (chỉ cảnh báo). Nên bật
   khi chạy hàng loạt.

### 5.3. Bảng sửa trường / thêm trường mới

![Bảng sửa trường](docs_img/huong_dan/hinh_11_tt2_bang_sua_truong.png)

*Hình 11. Bảng 6 cột: Cột nguồn · Tên xuất ra · Kiểu C/N/D/L · Độ rộng · Thập phân · Giá trị cố định.*

- (A) **Có** *Cột nguồn* thì **sửa** trường đó: `Fiexed` → `trang_thai`, kiểu `C`, rộng 12.
  Ô nào để trống thì giữ nguyên.
- (B) **Trống** *Cột nguồn* thì **thêm trường mới**, mọi bản ghi mang cùng một giá trị:
  `nguon = Máy RTK cầm tay` (kiểu `C`, rộng 30); `ngay_nhap = 20260916` (kiểu `D`,
  viết dạng `YYYYMMDD`).
- Kiểu trường: `C` chuỗi · `N` số · `D` ngày · `L` luận lý.
- (1) **Add Row** thêm dòng · (2) **OK** hoặc nút ◀ để quay lại hộp thoại.

### 5.4. Chọn định dạng đầu ra và bảng mã

Bấm nút `…` cạnh ô *Lớp điểm đầu ra* (1):

![Menu đầu ra](docs_img/huong_dan/hinh_12_tt2_menu_dau_ra.png)

*Hình 12. Menu của ô đầu ra.*

- (2) **Save to GeoPackage…**: **khuyên dùng**. GeoPackage giữ đủ 7 tham số dịch datum,
  luôn là UTF-8 và không giới hạn tên trường 10 ký tự.
- (3) **Change File Encoding (windows-1252)…**: nếu buộc phải ghi Shapefile, hãy chọn
  **UTF-8** ở đây trước khi chạy (QGIS nhớ lựa chọn cho lần sau). Nếu không, khi chạy từ
  hộp thoại, chữ “Máy RTK **cầm** tay” sẽ bị ghi thành “Máy RTK **c?m** tay” và không khôi
  phục được (đã đo, lỗi D).

### 5.5. Chạy và đọc nhật ký

Bấm **Run**. Với file mẫu, việc ghi 3000 điểm mất 0,51 giây.

![Nhật ký thuật toán 2](docs_img/huong_dan/hinh_13_tt2_nhat_ky.png)

*Hình 13. Nhật ký thuật toán 2.*

1. `Từ : EPSG:4326` → `Sang: VN TM 107°45′ / múi 3° / VN-2000 quốc gia`.
2. Các trường đã sửa/thêm: `trang_thai`, `nguon`, `ngay_nhap`.
3. `…dựng bằng WKT1_GDAL, khớp 0.0000 m.`: công cụ đã chiếu thử một điểm giữa khu đo bằng
   hai cách và chỉ nhận hệ toạ độ khi hai kết quả khớp dưới 1 mm.
4. `Đã ghi 3000 điểm -> …/RTK_HP_VN2000.gpkg`. Lớp tự nạp vào dự án.

> Dòng “Đổi tên 1 trường cho hợp chuẩn DBF” vẫn hiện với GeoPackage. Đây là phép đổi tên
> `Fiexed → trang_thai` bạn tự khai ở 5.3, không phải do giới hạn DBF.

---

## 6. Bước 3: Kiểm tra kết quả

### 6.1. Bảng thuộc tính

![Bảng thuộc tính lớp kết quả](docs_img/huong_dan/hinh_14_ket_qua_bang_thuoc_tinh.png)

*Hình 14. Lớp `RTK_HP_VN2000`: các cột đã được sắp lại cho dễ so sánh.*

- (A) `lon1/lat1`: toạ độ **WGS84 TM** do máy RTK ghi: 472 702,143 / 2 334 464,036.
- (B) `x/y`: toạ độ **VN-2000 quốc gia** công cụ tính ra: 472 507,862 / 2 334 575,681.
  Hai cặp số lệch **dX = −194,281 m, dY = +111,645 m (224,08 m)**, đúng bằng độ lệch datum
  mà báo cáo ở bước 1 đã dự báo. Nếu (A) và (B) **giống hệt nhau** thì đầu ra **chưa**
  được dịch datum (lỗi B).
- (C) Trường đã sửa/thêm: `trang_thai`, `nguon` (còn nguyên dấu), `ngay_nhap` (kiểu ngày).

### 6.2. Xem trên bản đồ nền

![Bản đồ kết quả](docs_img/huong_dan/hinh_15_ket_qua_ban_do.jpg)

*Hình 15. 3000 điểm trên ảnh vệ tinh (Esri World Imagery), lưới toạ độ VN-2000.*

Máy RTK đứng yên ở mũi bờ kè từ 12:07 đến 12:27 (1780 điểm nằm trong bán kính 3 m), rồi
đo một tuyến đi–về trên mặt nước, điểm xa nhất cách trạm 231,7 m (lúc 12:33), và trở lại
điểm xuất phát lúc 12:46. Điểm đầu nằm đúng mũi kè trên ảnh.

Để có ảnh nền: *Browser → XYZ Tiles → New Connection*, URL
`https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}`,
**Max. Zoom Level = 18**. Ở khu đo này, mức 19 trả về ô “Map data not yet available”.
Ảnh vệ tinh có sai số vị trí riêng (thường vài mét), nên chỉ dùng để phát hiện lỗi cỡ
chục – trăm mét, không dùng để kiểm tra độ chính xác RTK.

### 6.3. Tự kiểm tra bằng số (khuyên làm với mọi lô hồ sơ)

Chạy **thuật toán 3** trên chính lớp kết quả:

- *Trường X / Y* = `x` / `y` (hai trường sinh ra khi bật ô số 5 ở mục 5.2);
- *Trường kinh độ / vĩ độ* = `lon` / `lat` (kinh/vĩ độ **gốc** từ máy). **Không** để trống:
  nếu lấy kinh/vĩ độ từ hình học thì không phát hiện được lỗi B.

Kết quả đã đo trên file mẫu:

| Lớp đem kiểm tra | Thuật toán 3 trả lời | Sai số khớp |
|---|---|---|
| Lớp đúng (cách ở mục 5) | **VN TM 107°45′ / múi 3° / VN-2000 quốc gia** | 0,0000 m |
| Lớp dính lỗi B (nguồn *Tự dò* → VN-2000) | VN TM 107°45′ / múi 3° / **WGS84 TM** ← sai | 0,0004 m |

Nếu câu trả lời không phải *VN-2000 quốc gia* thì các con số trong lớp **chưa** phải
toạ độ VN-2000.

### 6.4. Cái bẫy 224 m

![Cái bẫy 224 m](docs_img/huong_dan/hinh_16_bay_224m.jpg)

*Hình 16. Cùng một file CSV. Xanh: X/Y được hiểu đúng là WGS84 TM. Đỏ: X/Y bị khai là
VN-2000 quốc gia. Lớp đỏ nằm lệch 224 m về phía đông–đông nam.*

Ở Việt Nam có hai thứ cùng được gọi là “VN-2000”:

- **VN-2000 quốc gia**: có 7 tham số dịch datum (QĐ 05/2007/QĐ-BTNMT), dùng cho hồ sơ
  địa chính;
- **WGS84 TM**: phép chiếu TM đặt thẳng trên ellipsoid WGS84, **không** dịch datum.
  Phần lớn máy RTK cầm tay xuất ra kiểu này.

Chọn nhầm thì cả lớp lệch khoảng 190–230 m, và như hình 16 cho thấy, cả hai lớp đều nằm
gọn trên mặt nước, nhìn qua **không** thấy sai. Chỉ con số *sai số khớp* ở bước 1 (0,0004 m
so với 224 m) mới cho biết lớp nào đúng.

---

## 7. Giải kinh tuyến trục từ lớp có sẵn

Dùng khi đã có một lớp (Shapefile, GeoPackage…) với hai trường X, Y do máy đo ghi ra
nhưng không rõ lô dữ liệu dùng kinh tuyến trục nào.

### 7.1. Điều kiện: trường toạ độ phải là **số**

![Ô trường trống](docs_img/huong_dan/hinh_17_tt3_truong_rong.png)

*Hình 17. Chọn lớp CSV nạp bằng kéo-thả (1) thì hai ô Trường X/Y (2) trống trơn, vì
mọi cột của lớp đó là chuỗi.*

Hai cách xử lý:

- nạp CSV qua **Layer → Add Layer → Add Delimited Text Layer…**, bật *Detect field
  types*. Khi đó `lat`, `lon`, `lat1`, `lon1`… có kiểu `double` (đã kiểm tra);
- hoặc dùng lớp kết quả của thuật toán 2, các trường số đã có kiểu đúng.

### 7.2. Đặt tham số và chạy

![Hộp thoại thuật toán 3](docs_img/huong_dan/hinh_18_tt3_hop_thoai.png)

*Hình 18. Hộp thoại “3. Giải kinh tuyến trục từ lớp có sẵn”.*

1. **Lớp nguồn**: `RTK_HP_VN2000`.
2. **Trường X / Y (máy đo ghi)**: `lon1` / `lat1`.
3. **Trường kinh độ / vĩ độ**: để trống thì lấy từ hình học của lớp (lớp phải có hệ toạ độ
   đúng). Nếu bảng có sẵn cột kinh/vĩ độ gốc thì nên chọn vào hai ô này.
4. **Báo cáo xếp hạng**: file HTML.
5. **Run**. Nhóm nâng cao (múi 3°/6°, kiểu datum, 500 điểm mẫu) thường để mặc định.

![Nhật ký thuật toán 3](docs_img/huong_dan/hinh_19_tt3_nhat_ky.png)

*Hình 19. Nhật ký thuật toán 3 (0,91 giây).*

1. Dùng 500 điểm, khớp nhất: **VN TM 107°45′ / múi 3° / WGS84 TM**, sai số **0,0008 m**.
2. `BEST_CRS_LABEL`, `RMS`, `CENTERED_RMS` (sai số sau khi trừ lệch đều: 0,0004 m).

(!) `BEST_CRS` là chuỗi `PROJ4:` giống ở bước 1. **Đừng** dán nó vào ô hệ toạ độ của thuật
toán 2, dù phần mô tả trong hộp thoại nói là dán được (lỗi A). Hãy đọc nhãn rồi đặt ở chế
độ *Dựng múi chiếu TM Việt Nam*: kinh tuyến trục 107°45′, múi 3°, datum WGS84 TM.

![Báo cáo thuật toán 3](docs_img/huong_dan/hinh_20_tt3_bao_cao.png)

*Hình 20. Báo cáo xếp hạng của thuật toán 3.*

Cách đọc báo cáo:

- *Sai số so với X/Y* ≈ 0: phương án đó tái lập đúng X/Y trong bảng.
- *Sai số so với X/Y* lớn nhưng *sai số sau khi trừ lệch đều* ≈ 0: đúng kinh tuyến và múi
  nhưng **sai datum** (dòng thứ hai: 224,07 m và 0,0005 m) hoặc sai false easting/northing.
- Cả hai đều lớn (hàng chục km, như các dòng 107°30′ và 108°00′): sai kinh tuyến trục.

---

## 8. Chạy hàng loạt nhiều file

Nhấp phải vào thuật toán 2 trong Toolbox → **Execute as Batch Process…** (hoặc nút
*Run as Batch Process…* trong hộp thoại thường).

![Chạy hàng loạt](docs_img/huong_dan/hinh_21_batch.png)

*Hình 21. Hộp thoại Batch với hai file CSV. Các cột bị bỏ qua ở cấu hình này đã được ẩn cho gọn.*

1. Dòng **Autofill…**: điền một giá trị cho cả cột, ví dụ cùng kinh tuyến trục cho mọi file.
2. Mỗi dòng là một file CSV với bộ tham số riêng. Đặt cột *Lớp điểm đầu ra* thành
   `.gpkg` cho từng dòng.
3. Nút ➕ thêm dòng; nút 📂 và 💾 bên cạnh dùng để mở/lưu cả bảng batch ra file JSON.
4. **Load layers on completion**: bật nếu muốn nạp mọi kết quả vào dự án.
5. **Run**.

Nên bật *Dừng nếu kiểm tra ngược hệ toạ độ báo lỗi* (bấm nút *Toggle advanced mode* để
hiện các cột nâng cao), để một file sai không lẫn vào lô kết quả.

---

## 9. Gọi từ Python Console

Mở **Plugins → Python Console** rồi chạy đoạn mã sau. Đoạn mã đã chạy thử và cho
x = 472 507,862, y = 2 334 575,681 ở điểm đầu tiên, đúng như mục 6.1.

```python
import processing

CSV = r"D:/9 claude/rtk-gnss/RTK_HP_demo3000.csv"

# 1. Phân tích trước để xem bằng chứng
info = processing.run("csv2shp_vn:analyzecsv", {
    "INPUT": CSV,
    "OUTPUT_HTML_FILE": r"D:/9 claude/rtk-gnss/ket_qua/phan_tich.html",
})
print(info["SRC_CRS_LABEL"], info["MATCH_RMS"], "m")
# -> VN TM 107°45' / múi 3° / WGS84 TM (...) 0.0004... m

# 2. Sang VN-2000 quốc gia: đi từ cột kinh/vĩ độ, ghi GeoPackage
res = processing.run("csv2shp_vn:csvtopoints", {
    "INPUT": CSV,
    "X_FIELD": "lon", "Y_FIELD": "lat",
    "SRC_MODE": 1,              # 1 = chọn hệ có sẵn
    "SRC_CRS": "EPSG:4326",
    "DST_MODE": 1,              # đầu ra: 0 = chọn hệ có sẵn, 1 = dựng múi chiếu
    "DST_MERIDIAN": 16,         # 107°45' (bảng chỉ số bên dưới)
    "DST_ZONE": 0,              # 0 = 3°, 1 = 6°
    "DST_DATUM": 1,             # 0 = WGS84 TM, 1 = VN-2000 quốc gia
    "ADD_XY": True,
    "OUTPUT": r"D:/9 claude/rtk-gnss/ket_qua/RTK_HP_VN2000.gpkg",
})
print(res["N_WRITTEN"], "điểm ->", res["OUTPUT"])
```

> [!WARNING]
> Ví dụ ở mục 5 của README (`"SRC_MODE": 1, "SRC_CRS": info["SRC_CRS"]`) cho lớp lệch
> ≈ 224–225 m (lỗi A). Đừng dùng cho tới khi lỗi được sửa.

**Chỉ số tham số dạng danh sách** (đếm từ 0):

| Tham số | Giá trị |
|---|---|
| `SRC_MODE` | 0 = Tự dò · 1 = Chọn hệ có sẵn · 2 = Dựng múi chiếu TM Việt Nam |
| `DST_MODE` | 0 = Chọn hệ có sẵn · 1 = Dựng múi chiếu TM Việt Nam |
| `*_ZONE` | 0 = 3° · 1 = 6° |
| `*_DATUM` | 0 = WGS84 TM · 1 = VN-2000 quốc gia |
| `ENCODING_OUT` | 0 = UTF-8 · 1 = theo QGIS |
| `NAME_MODE` | 0 = Tự động · 1 = Chuẩn DBF · 2 = Giữ nguyên |

`*_MERIDIAN`:

| Chỉ số | KTT | Chỉ số | KTT | Chỉ số | KTT |
|---|---|---|---|---|---|
| 0 | 102°00′ | 7 | 105°00′ | 14 | 107°15′ |
| 1 | 102°10′ | 8 | 105°30′ | 15 | 107°30′ |
| 2 | 102°30′ | 9 | 105°45′ | **16** | **107°45′** |
| 3 | 103°00′ | 10 | 106°00′ | 17 | 108°00′ |
| 4 | 104°00′ | 11 | 106°15′ | 18 | 108°15′ |
| 5 | 104°30′ | 12 | 106°30′ | 19 | 108°30′ |
| 6 | 104°45′ | 13 | 107°00′ | 20 | 109°00′ |

Bảng matrix `FIELD_OVERRIDES` truyền dạng danh sách phẳng, 6 ô một dòng:
`["Fiexed", "trang_thai", "C", "12", "0", "", "", "nguon", "C", "30", "0", "Máy RTK cầm tay"]`.

---

## 10. Lỗi đã biết ở bản 2.1.0

### 10.1. Bảng đo

Đo ngày 16/09/2026 trên QGIS 3.36.0 (PROJ 9.3.1), dùng 300 điểm đầu của file mẫu.
Tái lập bằng `tests/t_datum_matrix.py` (chạy trong QGIS). Bản 2.1.0 chỉ đổi cách đóng
gói (bỏ bản `.exe`, thêm menu), không đổi phần tính toán; đo lại trên 2.1.0 cho đúng
từng con số như bản 2.0.0.

- **Sai số giá trị**: toạ độ ghi trong file so với toạ độ đúng (pyproj chiếu `lat/lon` gốc).
- **Sai số hiển thị**: mở lại lớp, QGIS chiếu về WGS84, so với `lat/lon` gốc.

| Nguồn → Đầu ra | Shapefile (giá trị / hiển thị) | GeoPackage (giá trị / hiển thị) |
|---|---|---|
| Tự dò (WGS84 TM) → WGS84 TM | ✅ 0,001 / 0,001 m | ✅ 0,001 / 0,001 m |
| Tự dò → EPSG:4326 | ✅ 0,001 / 0,001 m | ✅ 0,001 / 0,001 m |
| **Tự dò → VN-2000 quốc gia** | ❌ **224,076** / 0,001 m | ❌ **224,076 / 224,325** m |
| `lat/lon` (EPSG:4326) → VN-2000 quốc gia | ❌ 0,000 / **224,323** m | ✅ **0,000 / 0,001 m** |
| Tự dò → EPSG:5899 | ❌ 224,616 / 224,863 m | ❌ 224,616 / 224,863 m |
| `lat/lon` → EPSG:5899 | ✅ 0,000 / 0,001 m | ✅ 0,000 / 0,001 m |
| Chuỗi `PROJ4:` của bước 1 → EPSG:4326 (README mục 5) | ❌ 224,863 / 224,863 m | ❌ 224,863 / 224,863 m |
| Dấu tiếng Việt, Shapefile **chạy từ hộp thoại** | ❌ `.cpg` = 1252, “cầm” → “c?m” | (GeoPackage luôn UTF-8) |

Dòng “Tự dò → VN-2000 quốc gia, Shapefile” là dòng nguy hiểm nhất: bản đồ **trông đúng**
(hiển thị 0,001 m) nhưng các con số trong file **sai 224 m**. Bài kiểm tra
`tests/t_in_qgis.py` hiện chỉ đo phần hiển thị nên vẫn báo đạt.

### 10.2. Nguyên nhân

| Lỗi | Nguyên nhân | Hậu quả |
|---|---|---|
| **A** | QGIS tự ghép chuỗi `PROJ4:+proj=tmerc … +ellps=WGS84 …` thành **EPSG:5899**; `from_qgis_crs()` lại ưu tiên mã EPSG | nối bước 1 → bước 2 (Python, Model, dán `BEST_CRS`) cho lớp lệch 224 m |
| **B** | chuỗi PROJ của WGS84 TM không khai datum (thiếu `+towgs84=0,…`), nên pyproj coi là “datum không rõ” và **bỏ qua** phép dịch khi đổi sang VN-2000 | nguồn WGS84 TM → VN-2000 ghi ra y nguyên số WGS84 TM |
| **C** | trình ghi Shapefile của QGIS viết `.prj` dạng ESRI, không chứa `TOWGS84` | mở lại Shapefile VN-2000 quốc gia thì QGIS vẽ lệch 224 m (và che mất lỗi B) |
| **D** | khi chạy từ hộp thoại, bảng mã của ô đầu ra (mặc định *System*) đè lên thiết lập UTF-8 của công cụ | Shapefile ghi theo windows-1252, mất dấu tiếng Việt |

Thêm một lưu ý: EPSG:5899 trong PROJ dùng **dấu góc xoay ngược** với bộ 7 tham số của công
cụ, hai cách chênh **0,75 m** tại khu đo này.

### 10.3. Cách làm đúng trong lúc chờ bản sửa

| Tình huống | Cách làm (đã đo) |
|---|---|
| CSV có `lat/lon` | Nguồn = `lat/lon`, EPSG:4326 → Dựng múi chiếu VN-2000 quốc gia → **GeoPackage** (mục 5). Sai số 0,000 m. |
| CSV **chỉ có** X/Y theo múi TM của máy RTK | **Hai bước.** (1) Nguồn = *Dựng múi chiếu* (KTT, múi, **WGS84 TM**) → đầu ra `EPSG:4326`, bật *Thêm 2 trường toạ độ*, ghi ra **`.csv`**. (2) Chạy lại với file CSV vừa tạo: X/Y = `lon`/`lat`, nguồn EPSG:4326 → VN-2000 quốc gia → GeoPackage. Sai số lớn nhất 0,0007 m. Nếu file gốc đã có cột tên `lon`/`lat` (kể cả đặt sai tên), hai trường mới sẽ là `lon_1`/`lat_1`. |
| Bắt buộc nộp Shapefile VN-2000 | Chưa có cách đúng hoàn toàn. Nếu chấp nhận quy ước góc xoay của PROJ (chênh 0,75 m như trên): nguồn `lat/lon` → *Chọn hệ có sẵn* **EPSG:5899** (VN-2000 / TM-3 107-45; đổi mã theo múi của bạn) → Shapefile, nhớ chọn UTF-8 như 5.4. |
| Giữ WGS84 TM hoặc ra kinh/vĩ độ | Dùng được bình thường, cả Shapefile lẫn GeoPackage. |
| Shapefile có chữ tiếng Việt | Chọn *Change File Encoding → UTF-8* (5.4), hoặc chạy bằng Python Console (`processing.run` với đường dẫn dạng chuỗi ghi đúng UTF-8). |

Luôn kết thúc bằng phép tự kiểm tra ở [mục 6.3](#63-tự-kiểm-tra-bằng-số-khuyên-làm-với-mọi-lô-hồ-sơ).

---

## 11. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân / cách xử lý |
|---|---|
| “Không tìm thấy cột 'X'. Các cột có trong file: …” | Gõ sai tên cột. Tên không phân biệt hoa thường; có thể gõ số thứ tự (đếm từ 0). |
| “Không tự dò được hệ toạ độ nguồn” | File không có **đồng thời** kinh/vĩ độ và toạ độ mét. Chọn hệ nguồn thủ công. |
| “Không tự dò được cột toạ độ” | Không cột nào có miền giá trị hợp lệ. Kiểm tra dấu phân cách/bảng mã trong *Advanced Parameters*, hoặc chỉ định Cột X/Y. |
| “CẢNH BÁO: Kinh độ / Vĩ độ sau khi chuyển ngược = … ngoài Việt Nam” | X/Y chuyển ngược không rơi vào Việt Nam: sai kinh tuyến trục, đảo cột X/Y, hoặc X/Y không phải toạ độ TM. |
| “CẢNH BÁO: Dữ liệu cách kinh tuyến trục … nhiều khả năng nhầm múi” | Dữ liệu nằm ngoài bề rộng múi đã chọn: kiểm tra lại múi 3°/6° và kinh tuyến trục. |
| “EPSG:xxxx trong QGIS lệch … m so với cách tính của công cụ” | QGIS và pyproj chọn hai phép chuyển datum khác nhau cho cùng mã EPSG VN-2000 (README nêu 0,5–0,8 m). Với EPSG:5899 ở file mẫu thì không có cảnh báo này. Dù có cảnh báo hay không, khi chọn mã EPSG thì toạ độ được tính theo phép chuyển của PROJ, chênh 0,75 m so với bộ 7 tham số của công cụ (mục 10.2). |
| Thuật toán 3: ô Trường X/Y trống | Trường là chuỗi. Xem [mục 7.1](#71-điều-kiện-trường-toạ-độ-phải-là-số). |
| Shapefile mất dấu (“c?m”) | Xem [mục 5.4](#54-chọn-định-dạng-đầu-ra-và-bảng-mã). Dữ liệu đã mất không khôi phục được; phải chạy lại. |
| Thư mục đầu ra chưa có | Công cụ tự tạo thư mục (nhật ký ghi “Đã tạo thư mục đầu ra …”). |
| Ảnh nền báo “Map data not yet available” | Hạ *Max. Zoom Level* của lớp XYZ xuống 18. |
| Shapefile > 2 GB hoặc > 255 trường | Giới hạn của định dạng. Dùng GeoPackage. |
| Đẩy nhanh vào PostGIS | Chọn *Save to Database Table…* ở ô đầu ra, hoặc dùng `ogr2ogr … -gt 65536` (README mục 8). |

---

*Ảnh nền ở hình 15–16: Esri World Imagery (Esri, Maxar, Earthstar Geographics).
Tệp kết quả của các lần chạy trong tài liệu nằm ở `D:\9 claude\rtk-gnss\ket_qua\`.*
