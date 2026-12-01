/*
 * Dung lai file ../HUONG_DAN_SU_DUNG.docx cho plugin "CSV toa do Viet Nam" 3.0.0.
 *
 *   npm install docx        (chi lan dau, can Node.js)
 *   node make_guide.js
 *
 * Anh minh hoa nam o img/ (chup tu QGIS that). Sua noi dung trong bien `body`
 * ben duoi roi chay lai. Sua truc tiep trong Word cung duoc, nhung lan sau chay
 * script nay se ghi de - hoac sua o day, hoac sua trong Word, dung ca hai.
 */
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, BorderStyle,
  Table, TableRow, TableCell, WidthType, ShadingType, LevelFormat, PageNumber,
  Footer, convertMillimetersToTwip, ImageRun,
} = require("docx");

const OUT = "D:\\9 claude\\rtk-gnss\\csv2shp_vn\\HUONG_DAN_SU_DUNG.docx";
const FONT = "Calibri";
const MONO = "Consolas";
const BLUE = "1B6CA8";
const DARK = "0F3F63";
const W = 9072;                       // be ngang vung chu (A4, le 2,5 cm)

// ---- van ban co **dam**, *nghieng* va `ma lenh`
function rt(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0, m;
  while ((m = re.exec(text)) !== null) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), ...base }));
    const t = m[0];
    if (t.startsWith("**")) out.push(new TextRun({ text: t.slice(2, -2), bold: true, ...base }));
    else if (t.startsWith("*")) out.push(new TextRun({ text: t.slice(1, -1), italics: true, ...base }));
    else out.push(new TextRun({ text: t.slice(1, -1), font: MONO, size: 20, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const h3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const p = (t) => new Paragraph({ children: rt(t) });
const li = (t) => new Paragraph({ children: rt(t), bullet: { level: 0 }, spacing: { after: 60 } });
const step = (t, inst) => new Paragraph({
  children: rt(t), numbering: { reference: "buoc", level: 0, instance: inst },
  spacing: { after: 60 },
});

// khung nho mau nhat cho luu y
function note(t) {
  return new Paragraph({
    children: rt(t),
    shading: { type: ShadingType.CLEAR, fill: "FFF4D6" },
    spacing: { before: 120, after: 140 },
    border: {
      top: { style: BorderStyle.SINGLE, size: 2, color: "E4CE8F" },
      bottom: { style: BorderStyle.SINGLE, size: 2, color: "E4CE8F" },
      left: { style: BorderStyle.SINGLE, size: 12, color: "E0A82E" },
      right: { style: BorderStyle.SINGLE, size: 2, color: "E4CE8F" },
    },
    indent: { left: 60, right: 60 },
  });
}

function code(lines) {
  return lines.map((ln, i) => new Paragraph({
    children: [new TextRun({ text: ln || " ", font: MONO, size: 18 })],
    shading: { type: ShadingType.CLEAR, fill: "F4F6F8" },
    spacing: { before: i === 0 ? 120 : 0, after: i === lines.length - 1 ? 140 : 0, line: 240 },
    indent: { left: 120, right: 120 },
  }));
}

function cell(text, { w, head = false, mono = false } = {}) {
  return new TableCell({
    width: { size: w, type: WidthType.DXA },
    shading: head ? { type: ShadingType.CLEAR, fill: "EEF3F8" } : undefined,
    margins: { top: 60, bottom: 60, left: 100, right: 100 },
    children: [new Paragraph({
      spacing: { after: 0 },
      children: mono
        ? [new TextRun({ text, font: MONO, size: 18 })]
        : rt(text, head ? { bold: true } : {}),
    })],
  });
}

function table(headers, rows, widths, monoFirst = false) {
  return new Table({
    columnWidths: widths,
    width: { size: W, type: WidthType.DXA },
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((t, i) => cell(t, { w: widths[i], head: true })),
      }),
      ...rows.map((r) => new TableRow({
        children: r.map((t, i) => cell(t, { w: widths[i], mono: monoFirst && i === 0 })),
      })),
    ],
  });
}

// ---- hinh minh hoa: anh chup tu QGIS that (thu muc img/)
const IMG = require("path").join(__dirname, "img");
let figNo = 0;
function pngSize(buf) { return { w: buf.readUInt32BE(16), h: buf.readUInt32BE(20) }; }
function fig(file, cm, caption) {
  const data = fs.readFileSync(require("path").join(IMG, file));
  const s = pngSize(data);
  const w = cm * 28.3465;                          // cm -> pt
  return [
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 160, after: 40 },
      keepNext: true,
      children: [new ImageRun({
        type: "png", data,
        transformation: { width: Math.round(w), height: Math.round(w * s.h / s.w) },
      })],
    }),
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { after: 220 },
      children: [new TextRun({
        text: "Hình " + (++figNo) + ". " + caption,
        size: 18, italics: true, color: "5F6368",
      })],
    }),
  ];
}

const spacer = () => new Paragraph({ text: "", spacing: { after: 80 } });

// ------------------------------------------------------------------ noi dung
const body = [
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 40 },
    children: [new TextRun({ text: "HƯỚNG DẪN SỬ DỤNG", bold: true, size: 24, color: BLUE })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 60 },
    children: [new TextRun({ text: "CSV toạ độ Việt Nam 3.0.0", bold: true, size: 44, color: DARK })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 40 },
    children: [new TextRun({
      text: "Plugin QGIS: đọc bảng toạ độ, dò hệ toạ độ VN-2000 / WGS 84 TM, xuất lớp điểm",
      size: 22, color: "444444",
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 320 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: BLUE, space: 8 } },
    children: [new TextRun({
      text: "Bản 3.0.0 · Dùng với QGIS 3.22 trở lên · Cập nhật 18/09/2026",
      size: 20, color: "5F6368",
    })],
  }),

  // --------------------------------------------------------------- muc luc
  new Paragraph({ spacing: { after: 100 }, children: [new TextRun({ text: "MỤC LỤC", bold: true, size: 24, color: BLUE })] }),
  ...[
    "1.  Giới thiệu",
    "2.  Cài đặt",
    "3.  Mở công cụ",
    "4.  Bảng điều khiển: năm bước",
    "5.  Hệ toạ độ Việt Nam trong QGIS",
    "6.  Hai cái bẫy toạ độ",
    "7.  Chọn định dạng đầu ra",
    "8.  Tự kiểm tra sau khi ghi",
    "9.  Chạy hàng loạt và tự động hoá",
    "10. Xử lý sự cố",
    "11. Phụ lục",
  ].map((t) => new Paragraph({
    spacing: { after: 20 }, indent: { left: 240 },
    children: [new TextRun({ text: t, size: 22 })],
  })),

  // ------------------------------------------------------------------ 1
  h1("1. Giới thiệu"),
  h2("1.1. Công cụ này làm gì"),
  p("Plugin đọc bảng toạ độ đo đạc (CSV, TXT, Excel, DBF, GeoPackage…), tự dò cột X/Y, " +
    "tự nhận hệ toạ độ VN-2000 hay WGS 84 TM của máy RTK, rồi xuất ra lớp điểm theo hệ toạ độ " +
    "bạn chọn. Sau khi ghi, công cụ **đọc lại chính file vừa ghi để đo sai số**, nên bạn biết " +
    "ngay kết quả đúng hay sai thay vì phải tin suông."),
  li("Toàn bộ chạy **trong QGIS**: một bảng điều khiển gắn trong cửa sổ QGIS và bốn thuật toán trong Processing."),
  li("Thêm sẵn **39 hệ toạ độ Việt Nam** vào QGIS để mọi công cụ khác của QGIS cũng dùng được."),
  li("Nhận được dữ liệu thực tế: bảng mã cũ, dấu phẩy thập phân kiểu Excel tiếng Việt, mã số có số 0 ở đầu."),
  h2("1.2. Máy cần có gì"),
  li("**QGIS 3.22 trở lên** (khuyên dùng bản Long Term Version, tải ở qgis.org)."),
  li("Windows: cài bằng file **.exe** (mục 2.1). Máy Linux hoặc macOS: cài bằng file **.zip** (mục 2.2)."),
  li("Không cần quyền quản trị, không phải cài thêm Python hay thư viện nào."),
  h2("1.3. Khác gì bản 2.x"),
  li("Bản 2.x có một cửa sổ chạy riêng ngoài QGIS. Bản 3.0 **bỏ hẳn cửa sổ riêng** — làm việc ngay trong QGIS."),
  li("Các hệ VN-2000 / WGS 84 TM được thêm vào **danh sách hệ toạ độ của QGIS**, dùng được ở mọi hộp chọn hệ toạ độ."),
  li("Bốn thuật toán Processing: chạy hàng loạt, ghép vào Model, gọi từ Python."),
  li("Thêm bảng sửa trường thuộc tính và bước tự kiểm tra sau khi ghi (cả toạ độ lẫn giá trị thuộc tính)."),
  li("Tham số kiểu bản 2.x vẫn đọc được, nên Model và script cũ **không phải viết lại**."),

  // ------------------------------------------------------------------ 2
  h1("2. Cài đặt"),
  h2("2.1. Cách 1 – Dùng file cài đặt (khuyên dùng cho Windows)"),
  p("Bạn cần hai file: `CaiDat_CSV2SHP_VN_3.0.0.exe` và tờ hướng dẫn ngắn `CACH_CAI.txt`."),
  h3("2.1.1. Ba bước"),
  step("**Đóng QGIS.** Bắt buộc — QGIS ghi đè file cấu hình của nó khi thoát, cài lúc QGIS đang mở thì plugin sẽ không được bật.", 1),
  step("Bấm đúp vào file `CaiDat_CSV2SHP_VN_3.0.0.exe`.", 1),
  step("Bấm nút xanh **CÀI ĐẶT VÀO QGIS**, chờ vài giây. Xong.", 1),
  p("Cửa sổ cài đặt tự tìm QGIS và các hồ sơ (profile) trên máy, tự chép plugin vào và **tự bật plugin** " +
    "trong QGIS. Nếu QGIS đang mở, nút cài bị làm mờ kèm dòng cảnh báo màu đỏ; đóng QGIS xong cửa sổ tự " +
    "nhận ra và nút sáng lại. Máy có nhiều hồ sơ QGIS thì tích chọn những hồ sơ muốn cài."),
  ...fig("f_installer.png", 11, "Cửa sổ cài đặt: tự tìm QGIS, hồ sơ và biết QGIS đang mở hay đã đóng."),
  h3("2.1.2. Khi Windows hiện cảnh báo"),
  p("Lần chạy đầu Windows có thể hiện **“Windows protected your PC”**, vì file chưa mua chữ ký số — không " +
    "phải vì có virus. Bấm dòng chữ nhỏ **More info**, rồi bấm **Run anyway**. Nếu phần mềm diệt virus chặn: " +
    "cho phép file này, hoặc dùng cách 2 ở dưới."),
  h3("2.1.3. Cập nhật bản mới và gỡ ra"),
  li("**Cập nhật:** đóng QGIS, chạy file .exe của bản mới, bấm CÀI ĐẶT VÀO QGIS. Bản cũ tự được thay."),
  li("**Gỡ:** chạy lại file .exe, bấm **Gỡ cài đặt** ở góc dưới. Dữ liệu, bản đồ và các plugin khác không bị ảnh hưởng."),
  li("Các hệ toạ độ mà plugin đã thêm vào QGIS thì gỡ riêng bằng menu ở mục 5.3."),
  h2("2.2. Cách 2 – Cài từ file ZIP trong QGIS"),
  step("Mở QGIS → menu **Plugins → Manage and Install Plugins…**", 2),
  step("Chọn thẻ **Install from ZIP**, trỏ tới file `csv2shp_vn.zip`, bấm **Install Plugin**.", 2),
  p("Muốn QGIS tự báo khi có bản mới: vào thẻ **Settings → Add…**, nhập địa chỉ file `plugins.xml` " +
    "đặt cùng thư mục với file .zip (đặt trên ổ mạng dùng chung cũng được)."),
  h2("2.3. Kiểm tra cài xong"),
  p("Mở QGIS. Trên thanh menu phải có **Vector → CSV toạ độ Việt Nam**. Nếu chưa thấy: " +
    "**Plugins → Manage and Install Plugins → thẻ Installed**, gõ `CSV` vào ô lọc rồi tích vào dòng " +
    "**CSV toạ độ Việt Nam**."),

  // ------------------------------------------------------------------ 3
  h1("3. Mở công cụ"),
  h2("3.1. Bảng điều khiển"),
  p("Vào **Vector → CSV toạ độ Việt Nam → Bảng điều khiển CSV toạ độ Việt Nam**, hoặc bấm nút biểu tượng " +
    "**VN** trên thanh công cụ Vector. Bảng gắn vào cạnh phải cửa sổ QGIS; kéo sang cạnh khác hoặc xếp " +
    "thành tab như mọi bảng khác của QGIS. Bảng có ba thẻ: **Chuyển đổi**, **Báo cáo**, **Nhật ký**."),
  ...fig("f_menu.png", 9.5, "Menu Vector → CSV toạ độ Việt Nam."),
  ...fig("f_toan_canh.png", 16, "Bảng điều khiển nằm ở cạnh phải cửa sổ QGIS, cạnh bảng Layers và bản đồ."),
  h2("3.2. Chuột phải trên lớp hoặc trên file"),
  li("Bảng **Layers**: chuột phải lên một lớp → **Chuyển sang lớp điểm (CSV toạ độ VN)…**"),
  li("Bảng **Browser**: chuột phải lên một file CSV → mở bằng plugin."),
  h2("3.3. Processing Toolbox"),
  p("Bấm `Ctrl+Alt+T` để mở Processing Toolbox, tìm nhóm **CSV toạ độ Việt Nam** với bốn thuật toán. " +
    "Dùng khi cần chạy hàng loạt, ghép vào Model hoặc gọi từ Python (mục 9)."),
  ...fig("f_toolbox.png", 13.5, "Bốn thuật toán trong Processing Toolbox."),

  // ------------------------------------------------------------------ 4
  h1("4. Bảng điều khiển: năm bước"),
  p("Làm lần lượt từ trên xuống. Bước 2 tự chạy, bước 3 và 4 đã được điền sẵn — việc của bạn là kiểm tra lại."),
  h2("4.1. Bước 1 – Nguồn dữ liệu"),
  h3("4.1.1. Chọn lớp có sẵn hoặc mở file"),
  p("Hộp chọn lớp liệt kê mọi lớp dạng bảng đang có trong dự án (CSV, Excel, DBF, GeoPackage…). Chưa có gì " +
    "thì bấm nút **Mở file toạ độ** để chọn file CSV/TXT từ đĩa. File được mở bằng trình đọc **Delimited Text** " +
    "của QGIS nên giữ đúng kiểu số."),
  note("Lớp CSV kéo–thả thẳng vào QGIS thường bị mở bằng GDAL, khi đó **mọi cột thành chuỗi**. " +
    "Gặp trường hợp này bảng điều khiển hiện nút **Mở lại đúng cách** — bấm là xong."),
  h3("4.1.2. Bảng mã và dấu phân cách"),
  p("Hai ô **Bảng mã** và **Phân cách** hiển thị thứ công cụ tự dò được (UTF-8, Windows-1258…, dấu phẩy hay " +
    "chấm phẩy, kể cả dấu phẩy thập phân kiểu Excel tiếng Việt). Chữ tiếng Việt hiện sai thì chọn lại rồi " +
    "bấm **Đọc lại**."),
  ...fig("f_buoc1.png", 15.5, "Bước 1: lớp nguồn, bảng mã và dấu phân cách do công cụ tự dò."),
  h2("4.2. Bước 2 – Phân tích"),
  h3("4.2.1. Dò cột X/Y theo miền giá trị"),
  p("Công cụ không tin vào tên cột mà xét **miền giá trị**: cột tên `lat` mà chứa 2 334 464 thì đó là " +
    "Northing tính bằng mét, không phải vĩ độ. Bảng có nhiều cặp cột toạ độ thì chọn cặp khác ở hộp " +
    "**Cặp cột toạ độ dò được**."),
  ...fig("f_buoc2.png", 15.5, "Bước 2 tự chạy: dò ra X = lon1, Y = lat1 và hệ nguồn WGS 84 TM múi 3° KTT 107°45′."),
  h3("4.2.2. Giải kinh tuyến trục, múi và datum từ dữ liệu"),
  p("Nếu bảng có **cả kinh/vĩ độ lẫn toạ độ mét** của cùng một điểm, công cụ thử toàn bộ 39 hệ và tìm hệ " +
    "khớp nhất — cho ra kinh tuyến trục, múi và datum bằng chính dữ liệu của bạn, không phải phỏng đoán. " +
    "Bảng chỉ có X/Y thì công cụ dùng cột ghi hệ của máy RTK nếu có (ví dụ `WGS84:107.75:3`)."),
  h3("4.2.3. Thẻ Báo cáo"),
  p("Bấm **Xem báo cáo** để mở thẻ Báo cáo: bảng xếp hạng các hệ ứng viên kèm sai số, và hồ sơ từng cột " +
    "(kiểu dữ liệu, miền giá trị, số dòng trống)."),
  ...fig("f_bao_cao.png", 15.5, "Thẻ Báo cáo: kết luận, sai số khớp 0,0004 m và ghi chú trùng với cột “wgs” do máy ghi."),
  h2("4.3. Bước 3 – Toạ độ"),
  h3("4.3.1. Hệ nguồn"),
  p("Cột X/Y và **Hệ NGUỒN** đã được điền sẵn theo kết quả bước 2. Hãy kiểm tra lại — đây là chỗ sai gây " +
    "hậu quả nặng nhất. Muốn tự chọn thì dùng hộp chọn hệ toạ độ hoặc nút **VN**."),
  ...fig("f_buoc3.png", 15.5, "Bước 3: cột X/Y, hệ nguồn, hệ đích và dòng kiểm tra ngược."),
  h3("4.3.2. Hệ đích và nút VN"),
  p("Chọn **Hệ ĐÍCH** bằng hộp chọn hệ toạ độ của QGIS, hoặc bấm nút **VN** để lấy nhanh theo nhóm: " +
    "VN-2000 (QĐ05/2007) múi 3°, VN-2000 (QĐ05/2007) múi 6°, WGS 84 TM (máy RTK) múi 3°, " +
    "WGS 84 / UTM (múi 6°), hoặc **chọn theo tỉnh**."),
  ...fig("f_menu_vn.png", 16, "Nút VN: chọn theo nhóm hệ (trái) hoặc theo kinh tuyến trục kèm gợi ý tỉnh (phải)."),
  h3("4.3.3. Kiểm tra ngược"),
  p("Dòng chữ bên dưới cho biết X/Y với hệ nguồn đang chọn có rơi đúng vào Việt Nam không, và cảnh báo khi " +
    "hai hệ khác datum — toạ độ đổi khoảng **190–230 m** là bình thường (xem mục 6.1)."),
  h2("4.4. Bước 4 – Trường thuộc tính"),
  h3("4.4.1. Sửa tên, kiểu, độ rộng"),
  p("Bảng này giống công cụ **Refactor fields** của QGIS: đổi tên trường, đổi kiểu, độ rộng, số chữ số thập " +
    "phân, xoá cột không cần, đổi thứ tự."),
  ...fig("f_buoc4.png", 15.5, "Bước 4: bảng sửa trường thuộc tính, thêm được trường tính toán."),
  h3("4.4.2. Thêm trường mới bằng biểu thức"),
  p("Thêm một dòng rồi viết biểu thức QGIS: hằng số như `'RTK Hải Phòng'`, hoặc trường tính toán như " +
    "`\"elev\" + 100`."),
  h3("4.4.3. Chuẩn hoá tên cho Shapefile"),
  p("Nút **Chuẩn hoá tên SHP** xem trước tên trường sau khi rút còn **≤ 10 ký tự, không dấu**. Nếu sẽ ghi " +
    "ra .shp thì bấm trước để biết tên sẽ thành gì, khỏi bị đổi ngoài ý muốn."),
  h2("4.5. Bước 5 – Đầu ra"),
  h3("4.5.1. Chọn nơi ghi và định dạng"),
  p("Ô đầu ra là ô chuẩn của Processing: lớp tạm trong bộ nhớ, GeoPackage (.gpkg), Shapefile (.shp), " +
    "PostGIS… Xem mục 7 để chọn."),
  h3("4.5.2. Tuỳ chọn trước khi chạy"),
  li("**Thêm 2 trường toạ độ theo hệ đích (x, y hoặc lon, lat)** — tiện khi cần kèm bảng toạ độ."),
  li("**Phóng tới lớp kết quả** — bản đồ tự nhảy tới khu đo khi xong."),
  li("**Dừng nếu kiểm tra hệ toạ độ báo lỗi** — nên bật với hồ sơ quan trọng (xem mục 8.3)."),
  ...fig("f_buoc5.png", 15.5, "Bước 5: ô đầu ra của Processing và ba tuỳ chọn trước khi chạy."),
  h3("4.5.3. Chạy, theo dõi và menu Thêm"),
  p("Bấm **Chạy**: thuật toán chạy trong Task Manager của QGIS (thanh tiến trình ở góc dưới, huỷ được), " +
    "xong thì lớp tự nạp vào dự án. Thẻ **Nhật ký** ghi lại từng bước. Menu **Thêm** cho: mở trong hộp thoại " +
    "Processing, **Chạy hàng loạt nhiều file…**, sao chép lệnh Python, sao chép lệnh qgis_process. " +
    "Mỗi lần chạy đều được ghi vào **Processing → History**."),
  ...fig("f_nhat_ky.png", 16, "Thẻ Nhật ký sau một lần chạy thật: 3 000 điểm, tự kiểm tra sai số giá trị 0,0000 m và hiển thị 0,0007 m."),

  // ------------------------------------------------------------------ 5
  h1("5. Hệ toạ độ Việt Nam trong QGIS"),
  h2("5.1. Plugin thêm những hệ nào"),
  p("Lần đầu nạp, plugin dựng và thêm **39 hệ** vào mục *User-defined CRS* của QGIS (khoảng 7 giây, chỉ một " +
    "lần). Trước khi thêm, mỗi hệ được chiếu thử và so với công thức trắc địa độc lập, sai lệch cho phép 1 mm:"),
  li("**VN-2000 / TM-3 ddd-mm (QĐ05/2007)** — 18 kinh tuyến trục theo Thông tư 973/2001/TT-TCĐC và lưới quốc " +
    "gia, kèm bộ 7 tham số dịch datum QĐ 05/2007."),
  li("**VN-2000 / TM-6 105-00 và 111-00 (QĐ05/2007)**, và **VN-2000 kinh/vĩ độ (QĐ05/2007)**."),
  li("**WGS 84 / TM-3 ddd-mm (máy RTK)** — cùng 18 kinh tuyến trục, không dịch datum."),
  h2("5.2. Cách tìm nhanh trong QGIS"),
  p("Từ đó **mọi hộp chọn hệ toạ độ** của QGIS (dự án, lớp, Reproject, Add Delimited Text, bản in…) đều có " +
    "sẵn các hệ này. Gõ `VN-2000`, `RTK` hoặc `107-45` vào ô lọc là thấy."),
  ...fig("f_chon_crs.png", 11.5, "Gõ “107-45” vào ô Filter của QGIS: EPSG:5899 và hai hệ do plugin thêm (USER:100015, USER:100035)."),
  h2("5.3. Đăng ký lại và gỡ"),
  p("Menu **Vector → CSV toạ độ Việt Nam** có hai lệnh: **Đăng ký lại hệ toạ độ VN-2000 / WGS 84 TM** " +
    "(dùng khi không thấy hệ trong danh sách) và **Gỡ các hệ toạ độ do plugin đã thêm…**"),
  h2("5.4. Gợi ý theo tỉnh chỉ là gợi ý"),
  note("Bảng tỉnh → kinh tuyến trục lấy từ Bảng 4 Thông tư 973/2001/TT-TCĐC (địa giới trước sắp xếp 2025), " +
    "đã đối chiếu với phạm vi sử dụng của EPSG. Với hồ sơ địa chính, hãy **xác nhận kinh tuyến trục với Sở " +
    "Tài nguyên và Môi trường** địa phương; cách chắc chắn nhất vẫn là để công cụ giải từ dữ liệu có cả " +
    "kinh/vĩ độ (mục 4.2.2)."),

  // ------------------------------------------------------------------ 6
  h1("6. Hai cái bẫy toạ độ"),
  h2("6.1. Bẫy 224 m – VN-2000 quốc gia và WGS 84 TM"),
  p("Có hai thứ cùng được gọi là “VN-2000”: **VN-2000 quốc gia** (có bộ 7 tham số dịch datum, dùng cho hồ sơ " +
    "địa chính) và **WGS 84 TM** (chiếu thẳng trên WGS84 — phần lớn máy RTK cầm tay xuất ra kiểu này). " +
    "Hai hệ lệch nhau **190–230 m**. Chọn nhầm thì bản đồ vẫn “trông có vẻ đúng” nhưng sai vị trí. " +
    "Bước 2 cho con số phân biệt rất rõ: hệ đúng lệch cỡ 0,0004 m, hệ sai lệch 224 m."),
  ...fig("f_xep_hang.png", 15.5, "Bảng xếp hạng ở thẻ Báo cáo: phương án đúng lệch 0,0004 m, phương án VN-2000 lệch 224,075 m."),
  ...fig("f_bay224.png", 15.5, "Cùng một bảng toạ độ, hai cách hiểu hệ nguồn: kết quả lệch nhau 224 m trên bản đồ."),
  h2("6.2. Chênh 0,75 m – bộ 7 tham số và mã EPSG"),
  p("Plugin dùng bộ số QĐ 05/2007 theo quy ước *position vector* (dạng `+towgs84`), giống bản 2.x và phần lớn " +
    "hướng dẫn QGIS ở Việt Nam. CSDL EPSG ghi cùng bộ số nhưng theo quy ước *coordinate frame*, nên các mã " +
    "EPSG VN-2000 (5896–5899, 9205–9218, 3405–3406) chênh khoảng **0,75 m** so với các hệ có ghi “(QĐ05/2007)”. " +
    "Chọn mã EPSG thì toạ độ tính theo EPSG — công cụ ghi rõ điều này trong nhật ký."),

  // ------------------------------------------------------------------ 7
  h1("7. Chọn định dạng đầu ra"),
  h2("7.1. GeoPackage (.gpkg) – khuyên dùng"),
  li("Giữ đủ định nghĩa hệ toạ độ, kể cả bộ 7 tham số."),
  li("Tên trường dài và có dấu tiếng Việt."),
  li("Không giới hạn 2 GB; một file chứa được nhiều lớp."),
  h2("7.2. Shapefile (.shp)"),
  p("Khi buộc phải giao .shp, công cụ tự làm giúp: rút tên trường còn ≤ 10 ký tự, đặt độ rộng đủ chứa dữ " +
    "liệu, ép bảng mã **UTF-8** (kèm file .cpg) và ghi file **.prj dạng WKT1_GDAL** để giữ bộ 7 tham số dịch " +
    "datum (dạng ESRI mặc định làm mất chúng)."),
  note("Phần mềm chỉ đọc .prj kiểu ESRI (như ArcGIS) có thể không hiểu bộ 7 tham số — **toạ độ trong file vẫn đúng**, " +
    "chỉ là phần mềm đó tự hiểu hệ quy chiếu theo cách khác."),

  // ------------------------------------------------------------------ 8
  h1("8. Tự kiểm tra sau khi ghi"),
  h2("8.1. Ba con số công cụ báo"),
  p("Sau khi ghi, công cụ mở lại chính lớp kết quả và đo trên tối đa 300 điểm:"),
  li("**Sai số giá trị** — toạ độ đã ghi so với công thức trắc địa độc lập."),
  li("**Sai số hiển thị** — QGIS chiếu lớp vừa mở lại về WGS84 rồi so với vị trí gốc; bắt lỗi hệ toạ độ ghi kèm file."),
  li("**Thuộc tính** — giá trị đọc lại có khớp giá trị đã ghi; bắt lỗi tràn độ rộng trường DBF."),
  h2("8.2. Mức nào là bình thường"),
  p("Sai số giá trị cỡ một tỉ lần mét (10⁻⁹ m) là bình thường. Sai số hiển thị khoảng **0,7 mm** với VN-2000 " +
    "là giới hạn của phép dịch datum hai chiều — PROJ cũng vậy. Vượt 1 cm thì công cụ cảnh báo."),
  h2("8.3. Dừng hẳn khi có lỗi"),
  p("Bật **Dừng nếu kiểm tra hệ toạ độ báo lỗi** (bước 5, hoặc tham số `STRICT` khi gọi bằng Python) để thuật " +
    "toán dừng lại thay vì chỉ cảnh báo. Nên dùng khi chạy hàng loạt hồ sơ giao nộp."),

  // ------------------------------------------------------------------ 9
  h1("9. Chạy hàng loạt và tự động hoá"),
  h2("9.1. Bốn thuật toán"),
  table(["Mã thuật toán", "Việc"], [
    ["csv2shp_vn:analyzecsv", "Phân tích bảng toạ độ → báo cáo, cột X/Y và hệ nguồn"],
    ["csv2shp_vn:csvtopoints", "Bảng toạ độ → lớp điểm"],
    ["csv2shp_vn:solvemeridian", "Giải kinh tuyến trục từ lớp có trường X/Y"],
    ["csv2shp_vn:registercrs", "Đăng ký hoặc gỡ các hệ toạ độ Việt Nam"],
  ], [3000, 6072], true),
  spacer(),
  h2("9.2. Chạy hàng loạt nhiều file"),
  p("Chuột phải thuật toán **Bảng toạ độ → lớp điểm** → **Execute as Batch Process**; hoặc trong bảng điều " +
    "khiển bấm menu **Thêm → Chạy hàng loạt nhiều file…**"),
  h2("9.3. Dùng trong Model"),
  p("Trong Graphical Modeler, nối đầu ra **Hệ toạ độ nguồn** của thuật toán *Phân tích* vào ô hệ nguồn của " +
    "thuật toán *Bảng toạ độ → lớp điểm*. Cả chuỗi xử lý thành một bước bấm."),
  h2("9.4. Gọi từ Python"),
  h3("9.4.1. Ví dụ"),
  ...code([
    "import processing",
    "",
    "info = processing.run(\"csv2shp_vn:analyzecsv\", {\"INPUT\": r\"D:/du_lieu/RTK_HP.csv\"})",
    "res = processing.run(\"csv2shp_vn:csvtopoints\", {",
    "    \"INPUT\": r\"D:/du_lieu/RTK_HP.csv\",",
    "    \"X_FIELD\": info[\"X_COL\"], \"Y_FIELD\": info[\"Y_COL\"],",
    "    \"SRC_CRS\": info[\"SRC_CRS\"],              # WKT2 - an toan",
    "    \"DST_CRS\": \"VN2000:107.75:3\",            # khoa he",
    "    \"OUTPUT\": r\"D:/du_lieu/RTK_HP_VN2000.gpkg\"})",
    "print(res[\"N_WRITTEN\"], res[\"VALUE_ERROR\"], res[\"DISPLAY_ERROR\"])",
  ]),
  h3("9.4.2. Cách viết hệ toạ độ trong tham số"),
  p("Ô hệ toạ độ của các thuật toán nhận ba dạng:"),
  li("Mã EPSG: `EPSG:4326`."),
  li("Chuỗi **WKT** đầy đủ (đầu ra `SRC_CRS` của thuật toán phân tích)."),
  li("**Khoá hệ** viết như máy RTK: `VN2000:107.75:3`, `WGS84:105.75:3`, `VN2000:105:6`, `VN2000:geog` " +
    "(kinh tuyến viết thập phân hoặc dạng `107-45`)."),
  note("Khoá hệ và WKT dùng được trên mọi máy. Mã `USER:xxxxx` thì **thay đổi theo từng máy** — đừng ghi vào " +
    "script hay Model. Tham số kiểu bản 2.x (`SRC_MODE`, `DST_MODE`, `DST_MERIDIAN`…) và chuỗi `PROJ4:` cũ " +
    "vẫn đọc được."),

  // ------------------------------------------------------------------ 10
  h1("10. Xử lý sự cố"),
  table(["Hiện tượng", "Cách xử lý"], [
    ["Chữ tiếng Việt hiện sai (ô vuông, dấu hỏi)", "Chọn lại Bảng mã ở bước 1 (Windows-1258 cho file cũ) rồi bấm Đọc lại."],
    ["“Không tự dò được hệ toạ độ nguồn”", "Bảng không có đồng thời kinh/vĩ độ và toạ độ mét. Chọn hệ nguồn bằng nút VN."],
    ["Kiểm tra ngược báo điểm ngoài Việt Nam", "Sai kinh tuyến trục, nhầm múi, hoặc đảo cột X và Y."],
    ["Không thấy hệ VN trong hộp chọn hệ toạ độ", "Vector → CSV toạ độ Việt Nam → Đăng ký lại hệ toạ độ."],
    ["Giá trị thuộc tính đọc lại khác giá trị gốc", "Độ rộng trường Shapefile quá nhỏ: tăng ở bước 4, hoặc ghi ra GeoPackage."],
    ["Mọi cột của lớp CSV đều là chuỗi", "Bấm nút Mở lại đúng cách ở bước 1."],
    ["Cài xong nhưng QGIS không thấy plugin", "Cài lúc QGIS đang mở. Đóng QGIS rồi chạy lại file .exe."],
  ], [3100, 5972]),
  spacer(),

  // ------------------------------------------------------------------ 11
  h1("11. Phụ lục"),
  h2("11.1. Kết quả trả về của thuật toán “Bảng toạ độ → lớp điểm”"),
  table(["Tên", "Ý nghĩa"], [
    ["N_WRITTEN", "Số điểm đã ghi"],
    ["N_SKIPPED", "Số dòng bỏ qua (chuyển hệ toạ độ thất bại)"],
    ["VALUE_ERROR", "Sai số giá trị lớn nhất, mét"],
    ["DISPLAY_ERROR", "Sai số hiển thị lớn nhất, mét"],
    ["ATTR_ERRORS", "Số trường thuộc tính đọc lại không khớp"],
    ["SRC_CRS_USED / DST_CRS_USED", "Tên hệ toạ độ nguồn và đích đã dùng"],
    ["SRC_CRS_WKT", "Hệ toạ độ nguồn dạng WKT, để nối sang bước khác"],
  ], [3100, 5972], true),
  spacer(),
  h2("11.2. Văn bản và nguồn tham chiếu"),
  li("Thông tư 973/2001/TT-TCĐC — hướng dẫn áp dụng hệ quy chiếu và hệ toạ độ quốc gia VN-2000 (Bảng 4: kinh tuyến trục theo tỉnh)."),
  li("Quyết định 05/2007/QĐ-BTNMT — bộ 7 tham số tính chuyển giữa VN-2000 và WGS 84."),
  li("CSDL EPSG: EPSG:6960, 5896–5899, 9205–9218, 3405–3406."),
  new Paragraph({
    spacing: { before: 260 },
    border: { top: { style: BorderStyle.SINGLE, size: 4, color: "C9D2DA", space: 6 } },
    children: [new TextRun({
      text: "Bản hướng dẫn này luôn có sẵn trong QGIS: Vector → CSV toạ độ Việt Nam → Hướng dẫn sử dụng.",
      size: 20, color: "5F6368", italics: true,
    })],
  }),
];

// ------------------------------------------------------------------- tai lieu
const doc = new Document({
  creator: "CSV toạ độ Việt Nam",
  title: "Hướng dẫn sử dụng CSV toạ độ Việt Nam 3.0.0",
  description: "Hướng dẫn sử dụng plugin QGIS CSV toạ độ Việt Nam bản 3.0.0",
  styles: {
    default: {
      document: {
        run: { font: FONT, size: 22, color: "1A1A1A" },
        paragraph: { spacing: { line: 276, after: 120 } },
      },
      heading1: {
        run: { font: FONT, size: 30, bold: true, color: BLUE },
        paragraph: { spacing: { before: 360, after: 140 }, keepNext: true },
      },
      heading2: {
        run: { font: FONT, size: 25, bold: true, color: DARK },
        paragraph: { spacing: { before: 240, after: 100 }, keepNext: true },
      },
      heading3: {
        run: { font: FONT, size: 22, bold: true, color: "1A1A1A" },
        paragraph: { spacing: { before: 180, after: 80 }, keepNext: true },
      },
    },
  },
  numbering: {
    config: [{
      reference: "buoc",
      levels: [{
        level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.START,
        style: { paragraph: { indent: { left: 460, hanging: 280 } } },
      }],
    }],
  },
  sections: [{
    properties: {
      page: {
        size: { width: convertMillimetersToTwip(210), height: convertMillimetersToTwip(297) },
        margin: {
          top: convertMillimetersToTwip(20), bottom: convertMillimetersToTwip(20),
          left: convertMillimetersToTwip(25), right: convertMillimetersToTwip(25),
        },
      },
    },
    footers: {
      default: new Footer({
        children: [new Paragraph({
          alignment: AlignmentType.CENTER,
          spacing: { before: 120 },
          children: [new TextRun({
            children: ["CSV toạ độ Việt Nam 3.0.0 – Hướng dẫn sử dụng · trang ", PageNumber.CURRENT],
            size: 18, color: "7A828A",
          })],
        })],
      }),
    },
    children: body,
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(OUT, buf);
  console.log("da ghi:", OUT, (buf.length / 1024).toFixed(1), "KB");
});
