# CSV toạ độ Việt Nam — bộ thuật toán Processing cho QGIS

Một plugin QGIS duy nhất (bản 2.1.0) gồm ba thuật toán xử lý CSV toạ độ điểm
với hệ toạ độ Việt Nam (VN-2000 / WGS84 TM, múi 3° và 6°). Không có chương trình
nào chạy ngoài QGIS: cài một file ZIP là dùng được.

Vì là thuật toán Processing chuẩn nên chúng chạy được **Run as Batch Process**
cho cả thư mục CSV, nhúng được vào **Model**, gọi được từ **Python Console** và
từ dòng lệnh **`qgis_process`** — những thứ mà một hộp thoại riêng không làm được.

```
Processing Toolbox                         Menu Vector
└── CSV toa do Viet Nam                    └── CSV toạ độ Việt Nam
    └── CSV toạ độ Việt Nam                    ├── 1. Phân tích CSV…
        ├── 1. Phân tích CSV (…)               ├── 2. CSV sang lớp điểm…   (+ nút trên thanh công cụ Vector)
        ├── 2. CSV sang lớp điểm (…)           └── 3. Giải kinh tuyến trục từ lớp có sẵn…
        └── 3. Giải kinh tuyến trục từ lớp có sẵn
```

Menu và nút chỉ mở đúng hộp thoại Processing của thuật toán, không có hộp thoại
riêng nào khác.

Hướng dẫn từng bước có hình: [HUONG_DAN_SU_DUNG.md](HUONG_DAN_SU_DUNG.md)
(bản Word: `HUONG_DAN_SU_DUNG.docx`).

---

## 1. Cài đặt

QGIS → **Plugins → Manage and Install Plugins… → Install from ZIP** → chọn
`dist/csv2shp_vn.zip`. Không cần cài thêm thư viện: plugin dùng `pyproj`/`osgeo`
và trình ghi vector của chính QGIS. Cài đè lên bản cũ được; QGIS tự gỡ bản cũ.

Đóng gói lại sau khi sửa mã:

```bash
python build.py
```

Lệnh này nén thư mục `qgis_plugin/csv2shp_vn` thành `dist/csv2shp_vn.zip`.
Lớp lõi đã nằm sẵn trong plugin (`qgis_plugin/csv2shp_vn/core`), nên không còn
bước chép mã nào trước khi nén. `python build.py icon` vẽ lại `icon.png` (cần PyQt5).

---

## 2. Thuật toán 1 — Phân tích CSV

Quét file và trả về **báo cáo HTML** hiện ngay trong bảng *Kết quả* của QGIS:
hồ sơ từng cột, cặp cột toạ độ dò được, hệ toạ độ nguồn giải được, và bảng xếp
hạng các phương án kinh tuyến trục.

**Dò cột theo miền giá trị, không tin tên cột.** File thực tế hay đặt tên sai.
Ví dụ chính file `RTK_HP.csv`:

| Cột | Tên gợi ý | Giá trị thật | Thực chất là |
|---|---|---|---|
| `lat1` | vĩ độ | 2 334 464 | **Northing** |
| `lon1` | kinh độ | 472 702 | **Easting** |

Vĩ độ không thể bằng 2 334 464, nên công cụ bác tên cột và kết luận theo giá trị.

**Tự giải kinh tuyến trục.** Nếu CSV có *đồng thời* kinh/vĩ độ và toạ độ mét,
công cụ thử lần lượt mọi kinh tuyến trục Việt Nam × múi 3°/6° × 2 kiểu datum rồi
chọn tổ hợp tái lập đúng X/Y trong file:

```
Cột X = lon1     Cột Y = lat1
Hệ toạ độ = VN TM 107°45' / múi 3° / WGS84 TM (không dịch datum)
  · Sai số khớp so với X/Y trong file = 0.0004 m
  · OK: khớp rất tốt, kết luận đáng tin cậy.

Các phương án khác:
    224.0751 m   VN TM 107°45' / múi 3° / VN-2000 quốc gia
    617.4897 m   VN TM 107°45' / múi 6° / VN-2000 quốc gia
    700.4570 m   VN TM 107°45' / múi 6° / WGS84 TM
```

0,0004 m so với 224 m là bằng chứng đo được, không phải phỏng đoán.

Các đầu ra *Cột X*, *Cột Y*, *Hệ toạ độ nguồn* nối thẳng được sang thuật toán 2
trong một Model — chuỗi **phân tích → chuyển đổi** chạy tự động, không phải gõ
lại kinh tuyến trục bằng tay.

> ### Cái bẫy 190–230 m
> Ở Việt Nam có hai thứ đều bị gọi là "VN-2000":
>
> - **VN-2000 quốc gia** — có 7 tham số dịch datum (QĐ 05/2007/QĐ-BTNMT), dùng cho hồ sơ địa chính nộp nhà nước.
> - **WGS84 TM** — chiếu Transverse Mercator thẳng trên ellipsoid WGS84, *không* dịch datum. Phần lớn máy RTK cầm tay xuất ra kiểu này.
>
> Hai hệ lệch nhau khoảng 190–230 m. Chọn nhầm là lệch cả lớp dữ liệu mà nhìn bản
> đồ vẫn thấy "trông có vẻ đúng".

---

## 3. Thuật toán 2 — CSV sang lớp điểm

Đầu ra là **feature sink** chuẩn của Processing, nên chọn tự do: Shapefile,
GeoPackage, PostGIS, GeoJSON, hoặc lớp tạm trong bộ nhớ — và lớp tự nạp vào dự án
khi xong.

### Tham số chính

| Tham số | Ghi chú |
|---|---|
| File CSV nguồn | |
| Cột X / Cột Y | **để trống = tự dò**; nhập được tên cột hoặc số thứ tự |
| Hệ toạ độ NGUỒN | Tự dò từ dữ liệu / Chọn hệ có sẵn / Dựng múi chiếu TM Việt Nam |
| Hệ toạ độ ĐẦU RA | Chọn hệ có sẵn / Dựng múi chiếu TM Việt Nam |
| Lớp điểm đầu ra | |

Processing không ẩn/hiện tham số theo lựa chọn khác được, nên các ô phụ thuộc
được thụt đầu bằng `→` và chỉ được đọc khi đúng chế độ của nó.

### Tham số nâng cao

| Tham số | Tác dụng |
|---|---|
| Bảng mã / Dấu phân cách | để *Tự dò* trừ khi file lạ |
| Số dòng lập hồ sơ cột | mặc định 50 000 |
| Bảng mã khi ghi Shapefile | mặc định UTF-8 — xem mục 6 |
| Quy tắc đặt tên trường | Tự động theo định dạng / Chuẩn DBF / Giữ nguyên |
| Chỉ giữ các cột này | `lat,lon,Fiexed,wgs` |
| Bỏ các cột này | |
| Sửa trường / thêm trường mới | bảng 6 cột, xem dưới |
| Thêm 2 trường toạ độ theo hệ đầu ra | |
| Dừng nếu kiểm tra ngược hệ toạ độ báo lỗi | mặc định tắt, chỉ cảnh báo |

Bảng **Sửa trường / thêm trường mới** có 6 cột:

| Cột nguồn | Tên xuất ra | Kiểu | Độ rộng | Thập phân | Giá trị cố định |
|---|---|---|---|---|---|
| `Fiexed` | `trang_thai` | C | 12 | 0 | |
| *(trống)* | `nguon` | C | 30 | 0 | `RTK Hải Phòng` |
| *(trống)* | `ngay_nhap` | D | 8 | 0 | `20260913` |

Để trống *Cột nguồn* nghĩa là **thêm trường mới** với một giá trị cố định cho mọi
bản ghi — tiện để đánh dấu lô dữ liệu khi nhập vào CSDL. Điền *Cột nguồn* thì
sửa trường sẵn có; ô nào để trống thì giữ nguyên giá trị cũ.

### Quy tắc đặt tên trường

Shapefile có ba giới hạn chết người mà QGIS chỉ báo *sau khi* đã ghi: tên trường
tối đa **10 ký tự**, chuỗi tối đa **254 ký tự**, tên trường có dấu làm hỏng nhiều
phần mềm đọc DBF. Chế độ **Tự động** xử lý cả ba *trước* khi ghi khi đầu ra là
`.shp` (tự đánh số khi cắt tên gây trùng: `Ghi_chu_ch`, `Ghi_chu__1`), và
**giữ nguyên tên gốc** khi đầu ra là GeoPackage/PostGIS — ở đó
`Ghi chú chi tiết công trình` là tên hợp lệ.

---

## 4. Thuật toán 3 — Giải kinh tuyến trục từ lớp có sẵn

Cho một lớp đã có trong dự án với **hai trường X, Y do máy đo ghi ra**, thuật
toán trả lời: *lô dữ liệu này dùng kinh tuyến trục nào?*

Kinh/vĩ độ để đối chiếu lấy từ hai trường bạn chỉ định, hoặc — nếu để trống — từ
chính hình học của lớp. Kết quả *Hệ toạ độ khớp nhất* dán thẳng được vào ô hệ
toạ độ của thuật toán 2.

> ⚠ **Bản 2.1.0 chưa dán được an toàn.** Chuỗi `PROJ4:` trả về bị QGIS ghép thành
> EPSG:5899 (VN-2000 quốc gia), lớp kết quả lệch ≈ 224 m. Tạm thời hãy đọc nhãn
> *Hệ toạ độ khớp nhất* rồi chọn *Dựng múi chiếu TM Việt Nam* ở thuật toán 2 —
> xem `HUONG_DAN_SU_DUNG.md`, mục 10.

---

## 5. Gọi từ Python Console

```python
import processing

# 1. Phan tich truoc de xem bang chung
info = processing.run("csv2shp_vn:analyzecsv", {
    "INPUT": r"D:/7ThaiBinh/CSDL/rtk_mobile/RTK_HP.csv",
})
print(info["SRC_CRS_LABEL"], info["MATCH_RMS"], "m")

# 2. Chuyen doi, dung lai ket qua do duoc o buoc 1
processing.run("csv2shp_vn:csvtopoints", {
    "INPUT":    r"D:/7ThaiBinh/CSDL/rtk_mobile/RTK_HP.csv",
    "X_FIELD":  info["X_COL"],
    "Y_FIELD":  info["Y_COL"],
    "SRC_MODE": 1,                 # 1 = chon he toa do co san
    "SRC_CRS":  info["SRC_CRS"],   # "PROJ4:+proj=tmerc ..." dung lai duoc
    "DST_MODE": 0,                 # 0 = chon he toa do co san
    "DST_CRS":  "EPSG:4326",
    "OUTPUT":   "TEMPORARY_OUTPUT",
})
```

> ⚠ **Đo ngày 16/09/2026: ví dụ trên cho lớp lệch ≈ 224–225 m** (lỗi A trong
> `HUONG_DAN_SU_DUNG.md`, mục 10). Cho tới khi sửa, dùng đoạn mã ở mục 9 của
> hướng dẫn: đi từ cột `lon`/`lat` với `SRC_MODE: 1`, `SRC_CRS: "EPSG:4326"`,
> và ghi GeoPackage khi đầu ra là VN-2000 quốc gia.

Từ dòng lệnh, tham số dạng bảng truyền qua JSON:

```bash
qgis_process run csv2shp_vn:csvtopoints - < params.json
```

---

## 6. Hai chỗ dễ mất dữ liệu mà công cụ chặn sẵn

> ⚠ **Chưa chặn hết.** Đo lại ngày 16/09/2026 (bản 2.0.0 và 2.1.0 giống nhau):
> nguồn WGS84 TM → VN-2000 quốc gia ghi ra toạ độ sai 224 m, file `.prj` của
> Shapefile mất `TOWGS84`, và Shapefile ghi từ hộp thoại vẫn theo bảng mã 1252.
> Bảng đo và cách làm đúng: `HUONG_DAN_SU_DUNG.md`, mục 10; tái lập bằng
> `tests/t_datum_matrix.py`.

### Hệ toạ độ bị QGIS "nhận diện" thành hệ khác

QGIS có thói quen ghép một chuỗi PROJ sang mã EPSG gần giống. Với Việt Nam, hệ
**WGS84 TM** (không dịch datum) bị ghép thành **EPSG:5899 VN-2000 / TM-3 107-45**
(*có* 7 tham số dịch datum). Đo thử ở 18 kinh tuyến trục:

| Cách dựng hệ toạ độ | WGS84 TM | VN-2000 quốc gia |
|---|---|---|
| `fromProj()` | **lệch 224–225 m** | 0,75 m |
| `createFromWkt(WKT1_ESRI)` | **0,0000 m** | lệch 224 m |
| `createFromWkt(WKT1_GDAL)` | lệch 225 m | **0,0000 m** |

Không cách nào đúng cho cả hai. Nên công cụ **không tin vào một cách dựng cố
định**: nó thử lần lượt, mỗi lần chiếu thử một điểm giữa khu đo bằng cả hai
đường rồi so bằng số, và chỉ nhận cách nào khớp dưới 1 mm. Không cách nào đạt thì
báo lỗi kèm con số đo được, thay vì ghi ra một lớp lệch 200 m không ai biết.

Nhật ký ghi rõ cách đã dùng:

```
Hệ toạ độ VN TM 107°45' / múi 3° / WGS84 TM dựng bằng WKT1_ESRI, khớp 0.0000 m.
```

### Dấu tiếng Việt trong giá trị thuộc tính

Shapefile mặc định ghi theo bảng mã hệ thống. Trên Windows tiếng Việt đó là
CP1252: `RTK Hải Phòng` thành `RTK H?i Ph\xf2ng` — mất chữ, không khôi phục được.
Công cụ ép **UTF-8** và ghi kèm `.cpg`. Đổi được ở tham số nâng cao *Bảng mã khi
ghi Shapefile* nếu bạn có lý do.

> Lưu ý về `.prj`: **WKT1_ESRI không diễn tả được `TOWGS84`**. Viết hệ VN-2000
> quốc gia ra dạng đó là mất 7 tham số dịch datum, đọc lại lệch 190–230 m.
> `transform.crs_to_wkt()` nay tự chọn WKT1_GDAL khi hệ có tham số dịch datum.

---

## 7. Kiểm tra

| Lệnh | Kiểm gì |
|---|---|
| `python-qgis.bat tests\t_detect.py` | lõi: dò cột, giải kinh tuyến trục (không mở QGIS) |
| `python-qgis.bat tests\t_convert.py` | lõi: dựng trường, đọc và chuyển hệ toạ độ 3000 bản ghi |
| `python-qgis.bat -u tests\t_in_qgis.py` | cả ba thuật toán trong một QGIS chạy nền, nạp plugin thẳng từ mã nguồn |
| `exec(open(r"…\tests\t_datum_matrix.py", encoding="utf-8").read(), {"__name__": "__main__"})` trong Python Console của QGIS | sai số **giá trị** và **hiển thị** của từng đường chuyển đổi, cùng bảng mã Shapefile khi chạy từ hộp thoại (hiện đạt 7/15) |

`python-qgis.bat` nằm ở `C:\Program Files\QGIS 3.36.0\bin\`.

```bash
"C:\Program Files\QGIS 3.36.0\bin\python-qgis.bat" -u tests\t_in_qgis.py
```

`t_in_qgis.py` chạy trong QGIS thật, không mock. Phép đo quan trọng nhất: ghi lớp ra **cả hai
kiểu datum**, nạp lại bằng QGIS, chiếu ngược về WGS84 rồi so với kinh/vĩ độ gốc
trong CSV — nếu hệ toạ độ ghi kèm lớp sai thì chỗ này lệch 190–230 m.

```
[OK]  WGS84 TM: 3000 diem, CRS=WGS84_TM3_10745
[OK]  WGS84 TM: chieu nguoc ve WGS84 lech lon nhat 0.0007 m
[OK]  VN-2000 quoc gia: 3000 diem, CRS=VN2000_TM3_10745
[OK]  VN-2000 quoc gia: chieu nguoc ve WGS84 lech lon nhat 0.0007 m
```

0,0007 m còn lại chính là sai số sẵn có trong dữ liệu nguồn (0,0004 m).

Bài này chỉ đo phần hiển thị, nên vẫn đạt dù toạ độ VN-2000 ghi ra sai 224 m
(hai lỗi triệt tiêu nhau khi mở lại Shapefile). `t_datum_matrix.py` đo cả giá trị.

---

## 8. Đẩy dữ liệu vào PostGIS

QGIS đẩy CSV vào PostGIS chậm vì mỗi điểm một câu `INSERT` riêng. Có hai cách
nhanh hơn:

**Cách 1** — chọn thẳng PostGIS làm đầu ra của thuật toán 2 (nút `…` bên cạnh ô
*Lớp điểm đầu ra* → *Save to Database Table*).

**Cách 2** — xuất Shapefile rồi nạp bằng `ogr2ogr`, gom nhiều bản ghi vào một
giao dịch:

```bash
ogr2ogr -f PostgreSQL PG:"host=localhost dbname=gis user=postgres" rtk.shp -nln rtk_points -lco GEOMETRY_NAME=geom -lco FID=gid -lco SPATIAL_INDEX=GIST -nlt POINT -progress -gt 65536
```

`-gt 65536` là phần quan trọng: gom 65 536 bản ghi mỗi giao dịch thay vì mặc
định 20 000.

---

## 9. Cấu trúc mã nguồn

```
csv2shp_vn/
├── qgis_plugin/csv2shp_vn/    ← toàn bộ sản phẩm, nén nguyên thư mục này thành ZIP
│   ├── metadata.txt
│   ├── plugin.py              đăng ký provider + menu Vector + nút thanh công cụ
│   ├── provider.py
│   ├── algs/
│   │   ├── common.py          tương thích API QGIS, khối tham số CRS, cầu nối CrsSpec
│   │   ├── report.py          dựng báo cáo HTML
│   │   ├── analyze.py         thuật toán 1
│   │   ├── tosink.py          thuật toán 2
│   │   └── meridian.py        thuật toán 3
│   └── core/                  lớp lõi, không import gì từ qgis.*
│       ├── vncrs.py           danh mục hệ toạ độ VN, sinh chuỗi proj4, nhãn hiển thị
│       ├── transform.py       chuyển hệ toạ độ + sinh WKT — tự chọn pyproj hoặc osgeo
│       ├── sniff.py           dò bảng mã / dấu phân cách, lập hồ sơ cột
│       ├── detect.py          dò cột X/Y theo miền giá trị, giải kinh tuyến trục
│       ├── schema.py          trường DBF: cắt tên, khử trùng, bỏ dấu, ép kiểu
│       └── convert.py         đọc CSV → bản ghi đã chuyển hệ toạ độ
├── tests/                     t_detect, t_convert, t_in_qgis, t_datum_matrix
├── docs_img/huong_dan/        21 hình của hướng dẫn
├── dist/csv2shp_vn.zip        file cài vào QGIS
├── HUONG_DAN_SU_DUNG.md/.docx
└── build.py                   python build.py [zip | icon]
```

Lõi không import gì từ `qgis.*`, nên kiểm được bằng Python của QGIS mà không cần
mở QGIS. Việc chuyển hệ toạ độ tự chọn `pyproj`, không có thì dùng `osgeo.osr`.
Việc ghi lớp do trình ghi vector của QGIS đảm nhiệm.

---

## 10. Không còn bản chạy độc lập (từ 2.1.0)

Bản 2.1.0 bỏ hẳn giao diện PyQt5 chạy ngoài QGIS, file `CSV2SHP_VN.exe` và trình
*Cài vào QGIS…* đi kèm. Mọi việc làm trong QGIS: ba thuật toán Processing, mở từ
Toolbox, menu **Vector → CSV toạ độ Việt Nam** hoặc nút trên thanh công cụ Vector.

Mã cũ (`csv2shp/gui`, `standalone/`, `_build/`, file `.exe`/`.rar`, ảnh chụp giao
diện cũ, bản ZIP 2.0.0) được chuyển nguyên vẹn sang
`..\_luu_tru_ban_doc_lap_2.0.0\`, nằm ngoài thư mục sản phẩm. Kiểm tra xong có thể
xoá thư mục đó.

Máy nào đã dùng bản `.exe`: chỉ cần cài `dist/csv2shp_vn.zip` như mục 1, QGIS tự
thay plugin cũ.

---

## 11. Giới hạn hiện tại

- Chỉ xuất **điểm**. Chưa làm đường/vùng từ CSV (WKT).
- Bảng gợi ý tỉnh → kinh tuyến trục trong `vncrs.py::MERIDIAN_HINTS` chỉ có vài
  tỉnh chắc chắn, và **chỉ là gợi ý hiển thị** — công cụ không bao giờ tự áp dụng.
  Với hồ sơ địa chính, hãy đối chiếu kinh tuyến trục với quyết định của Sở TN&MT
  địa phương. Cách đáng tin nhất vẫn là để công cụ tự dò từ dữ liệu có sẵn X/Y.
- Shapefile giới hạn 2 GB mỗi file và 255 trường — dữ liệu lớn hơn nên dùng
  GeoPackage.
- Khi chọn thẳng mã EPSG của một múi VN-2000 (ví dụ EPSG:5899), toạ độ được tính
  theo phép dịch datum của PROJ cho mã đó. Tại file mẫu, kết quả chênh **0,75 m**
  so với bộ 7 tham số trong `vncrs.py` (PROJ dùng dấu góc xoay ngược lại). Công cụ
  chỉ cảnh báo khi QGIS và pyproj chọn hai phép chuyển khác nhau cho cùng mã EPSG.
- Các lỗi datum/bảng mã đã đo: xem `HUONG_DAN_SU_DUNG.md`, mục 10.
