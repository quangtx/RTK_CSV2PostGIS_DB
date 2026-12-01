/*
 * Dung file ../CAP_NHAT_CSDL_TU_RTK_GNSS.docx - ghi chu ky thuat, giong nghien cuu,
 * so sanh cac phuong an dua so lieu do RTK-GNSS vao PostGIS va dong bo len WebGIS.
 *
 *   npm install docx        (chi lan dau, can Node.js)
 *   node make_ghi_chu_csdl.js
 *
 * Moi con so trong bai lay tu lan chay that tren tep mau RTK_HP_demo3000.csv (3000 diem)
 * va tu bang do trong HUONG_DAN_SU_DUNG.md / README.md. Sua noi dung trong bien `body`.
 */
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, BorderStyle,
  Table, TableRow, TableCell, WidthType, ShadingType, PageNumber,
  Footer, convertMillimetersToTwip,
} = require("docx");

const OUT = "D:\\9 claude\\rtk-gnss\\csv2shp_vn\\CAP_NHAT_CSDL_TU_RTK_GNSS.docx";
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
    else out.push(new TextRun({ text: t.slice(1, -1), font: MONO, size: 19, ...base }));
    last = m.index + t.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), ...base }));
  return out;
}

const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const p = (t) => new Paragraph({ children: rt(t), alignment: AlignmentType.BOTH });
const li = (t) => new Paragraph({
  children: rt(t), bullet: { level: 0 }, spacing: { after: 60 }, alignment: AlignmentType.BOTH,
});
const spacer = () => new Paragraph({ spacing: { after: 120 }, children: [] });

// khung nho mau nhat cho luu y
function note(t) {
  return new Paragraph({
    children: rt(t),
    alignment: AlignmentType.BOTH,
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

function cell(text, { w, head = false } = {}) {
  return new TableCell({
    width: { size: w, type: WidthType.DXA },
    shading: head ? { type: ShadingType.CLEAR, fill: "EEF3F8" } : undefined,
    margins: { top: 50, bottom: 50, left: 100, right: 100 },
    children: [new Paragraph({
      spacing: { after: 0, line: 252 },
      children: rt(text, head ? { bold: true, size: 19 } : { size: 19 }),
    })],
  });
}

function table(headers, rows, widths) {
  return new Table({
    columnWidths: widths,
    width: { size: W, type: WidthType.DXA },
    rows: [
      new TableRow({
        tableHeader: true,
        children: headers.map((t, i) => cell(t, { w: widths[i], head: true })),
      }),
      ...rows.map((r) => new TableRow({
        children: r.map((t, i) => cell(t, { w: widths[i] })),
      })),
    ],
  });
}

function caption(t) {
  return new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { before: 80, after: 200 },
    children: [new TextRun({ text: t, size: 18, italics: true, color: "5F6368" })],
  });
}

// ===================================================================== noi dung
const body = [
  // ------------------------------------------------------------------ bia
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 60 },
    children: [new TextRun({
      text: "CẬP NHẬT CƠ SỞ DỮ LIỆU KHÔNG GIAN TỪ KẾT QUẢ ĐO RTK-GNSS",
      bold: true, size: 30, color: DARK,
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 60 },
    children: [new TextRun({
      text: "So sánh các phương án đưa số liệu đo vào PostGIS và đồng bộ lên WebGIS",
      size: 23, color: "444444",
    })],
  }),
  new Paragraph({
    alignment: AlignmentType.CENTER,
    spacing: { after: 280 },
    border: { bottom: { style: BorderStyle.SINGLE, size: 6, color: BLUE, space: 8 } },
    children: [new TextRun({
      text: "Ghi chú kỹ thuật · Bộ công cụ “CSV toạ độ Việt Nam” 3.0.0 · Cập nhật 18/09/2026",
      size: 19, color: "5F6368",
    })],
  }),

  // ------------------------------------------------------------------ tom tat
  new Paragraph({
    alignment: AlignmentType.BOTH,
    shading: { type: ShadingType.CLEAR, fill: "F4F6F8" },
    spacing: { before: 60, after: 200 },
    indent: { left: 120, right: 120 },
    border: {
      top: { style: BorderStyle.SINGLE, size: 2, color: "C9D2DA" },
      bottom: { style: BorderStyle.SINGLE, size: 2, color: "C9D2DA" },
      left: { style: BorderStyle.SINGLE, size: 2, color: "C9D2DA" },
      right: { style: BorderStyle.SINGLE, size: 2, color: "C9D2DA" },
    },
    children: rt("**Tóm tắt.** Ghi chú này xem xét khâu cuối của dây chuyền dữ liệu đo đạc: từ bảng " +
      "toạ độ mà tổ đo bàn giao sau khi kết thúc ngoại nghiệp, đến bản ghi trong cơ sở dữ liệu PostGIS " +
      "và lớp hiển thị trên WebGIS. Ba phương án cập nhật đang được dùng phổ biến — nhập thủ công bằng " +
      "QGIS, kịch bản dòng lệnh, và bộ công cụ chuyên biệt — được đặt cạnh nhau theo cùng một bộ tiêu " +
      "chí. Mọi con số dẫn trong bài là kết quả đo trên tệp mẫu 3 000 điểm RTK, không phải số minh hoạ."),
  }),

  // ------------------------------------------------------------------ 1
  h1("1. Phạm vi: nơi công tác đo kết thúc và công tác dữ liệu bắt đầu"),
  p("Công tác ngoại nghiệp bằng công nghệ RTK-GNSS là phần việc của các chuyên gia trắc địa. Chất lượng " +
    "kết quả ở đó được quyết định bởi những yếu tố thuần tuý chuyên môn: cơ sở khống chế và cách đặt trạm " +
    "base, hoặc việc lựa chọn dịch vụ trạm tham chiếu thường trực (CORS); kênh truyền số cải chính và độ " +
    "ổn định của nó trong suốt ca đo; chiều dài cạnh từ trạm tham chiếu tới điểm đo; số vệ tinh quan trắc " +
    "được và chỉ số phân bố hình học (PDOP/HDOP); trạng thái lời giải tại thời điểm ghi điểm — chỉ nhận " +
    "lời giải cố định (Fixed); thời gian quan trắc và số lần đo lặp trên mỗi điểm; chiều cao ăng-ten cùng " +
    "cách đo và ghi nó; phép đo kiểm tra trên các điểm khống chế đã biết toạ độ; và hạn sai quy định cho " +
    "từng loại công trình. Những lựa chọn ấy, cùng trách nhiệm chuyên môn đi kèm, thuộc về người đo; " +
    "không phần mềm nào thay thế được, và ghi chú này cũng không bàn tới."),
  p("Thứ rời khỏi thực địa là một bảng toạ độ — thường là tệp CSV do máy thu xuất ra — kèm theo, hoặc " +
    "đáng tiếc là không kèm theo, thông tin về hệ quy chiếu đã dùng. Từ mốc đó trở đi bài toán đổi bản " +
    "chất: không còn là kỹ thuật đo mà là kỹ thuật dữ liệu. Câu hỏi cần trả lời là làm sao đưa lô số " +
    "liệu ấy vào cơ sở dữ liệu PostGIS đang vận hành mà **không làm suy giảm độ chính xác đã đạt được " +
    "ngoài thực địa**, giữ nguyên thuộc tính tiếng Việt, ghi đúng hệ quy chiếu, và để WebGIS đọc ra đúng " +
    "vị trí. Đó là phần việc của hệ thống, và là phạm vi của ghi chú này."),

  // ------------------------------------------------------------------ 2
  h1("2. Bốn rủi ro của khâu cập nhật"),
  p("Khảo sát các lô dữ liệu RTK thực tế cho thấy sai sót ở khâu này hiếm khi đến từ phép tính, mà đến " +
    "từ bốn chỗ có thể liệt kê được:"),
  li("**Hệ quy chiếu nguồn không được ghi rõ.** Tên cột trong tệp máy đo thường không đáng tin: cột đặt " +
    "tên `lat` chứa giá trị 2 334 464 thực chất là toạ độ Northing tính bằng mét, không phải vĩ độ."),
  li("**Hai hệ cùng mang tên “VN-2000”.** Hệ VN-2000 quốc gia có bộ bảy tham số dịch datum, dùng cho hồ " +
    "sơ địa chính; còn phần lớn máy RTK cầm tay lại xuất ra toạ độ chiếu thẳng trên ellipsoid WGS 84 " +
    "(WGS 84 TM). Hai hệ lệch nhau **190–230 m** — đủ xa để sai hẳn thửa đất, nhưng vẫn đủ gần để bản " +
    "đồ “trông có vẻ đúng”."),
  li("**Định dạng trung gian làm mất thông tin.** Shapefile giới hạn tên trường 10 ký tự, mặc định ghi " +
    "theo bảng mã hệ thống (CP1252 trên Windows tiếng Việt, biến “Hải Phòng” thành ký tự hỏng), và tệp " +
    "`.prj` dạng WKT1_ESRI **không diễn tả được** bộ bảy tham số dịch datum."),
  li("**Không có bước kiểm chứng sau khi ghi.** Không đo lại chính lớp vừa ghi thì một lô lệch 224 m chỉ " +
    "lộ ra khi đã nằm trong cơ sở dữ liệu và đã hiển thị trên WebGIS."),

  // ------------------------------------------------------------------ 3
  h1("3. Ba phương án cập nhật, so sánh theo cùng một bộ tiêu chí"),
  p("Ba cách làm dưới đây đều đang được dùng trong thực tế và đều cho ra bản ghi trong PostGIS. Khác " +
    "biệt nằm ở chỗ mỗi cách xử lý bốn rủi ro trên bằng cái gì: bằng trí nhớ của người thao tác, bằng " +
    "quy ước đặt sẵn trong kịch bản, hay bằng số đo lấy từ chính dữ liệu."),
  spacer(),
  table(
    ["Tiêu chí", "A. Thủ công trong QGIS", "B. Kịch bản dòng lệnh", "C. Bộ công cụ chuyên biệt"],
    [
      ["Cách làm",
        "Add Delimited Text Layer, chọn hệ toạ độ trong hộp thoại, xuất sang PostGIS bằng DB Manager",
        "`ogr2ogr` hoặc `psql COPY`, hệ toạ độ khai báo bằng `-s_srs` / `-t_srs`",
        "Bảng điều khiển hoặc thuật toán Processing, ghi thẳng vào PostGIS"],
      ["Xác định hệ nguồn",
        "Người thao tác tự nhớ và tự chọn",
        "Do người viết kịch bản đặt trước, dùng lại cho mọi lô",
        "Giải từ chính dữ liệu khi tệp có cả kinh/vĩ độ lẫn toạ độ mét: thử 39 hệ, xếp hạng theo sai số"],
      ["Nhận diện cột X/Y",
        "Theo tên cột",
        "Theo tên cột chỉ định trong lệnh",
        "Theo miền giá trị, không tin tên cột"],
      ["Nguy cơ lệch 190–230 m",
        "Cao — không có tín hiệu cảnh báo nào",
        "Trung bình — đúng nếu lô mới cùng hệ với lô cũ, sai âm thầm khi đổi máy hoặc đổi kiểu xuất",
        "Thấp — chênh lệch được báo bằng số trước khi ghi"],
      ["Tiếng Việt và tên trường",
        "Theo mặc định của định dạng đầu ra",
        "Phải tự đặt `-lco ENCODING`",
        "Ép UTF-8, tự rút tên trường cho Shapefile, giữ nguyên tên có dấu khi đích là PostGIS/GeoPackage"],
      ["Kiểm chứng sau khi ghi",
        "Không có; phải tự so bằng mắt",
        "Không có",
        "Đọc lại lớp vừa ghi, đo sai số giá trị, sai số hiển thị và thuộc tính trên tối đa 300 điểm"],
      ["Khả năng lặp lại",
        "Thấp — thao tác tay, khó truy lại đã chọn gì",
        "Cao — kịch bản chạy lại được",
        "Cao — chạy hàng loạt, ghép vào Model, gọi từ Python và `qgis_process`"],
      ["Dấu vết kiểm toán",
        "Không",
        "Nhật ký hệ điều hành, nếu có ghi",
        "Nhật ký từng bước; mỗi lần chạy lưu trong Processing History"],
      ["Tốc độ nạp lô lớn",
        "Chậm — mỗi điểm một câu INSERT",
        "Nhanh nhất khi gom giao dịch (`-gt 65536`)",
        "Nhanh; vẫn dùng được cách B cho lô rất lớn"],
    ],
    [1710, 2454, 2454, 2454]),
  caption("Bảng 1. Ba phương án cập nhật cơ sở dữ liệu từ cùng một lô số liệu RTK."),
  p("Phương án A linh hoạt và không đòi hỏi chuẩn bị, nhưng đặt toàn bộ phần khó — quyết định hệ quy " +
    "chiếu — lên trí nhớ của người thao tác, và không để lại dấu vết cho lần sau. Phương án B nhanh và " +
    "lặp lại được, song nó chỉ *chuyển byte*: kịch bản giả định hệ quy chiếu đã biết và đã đúng, nên khi " +
    "tổ đo đổi máy hoặc đổi kiểu xuất toạ độ, lô mới vẫn được nạp trót lọt vào cơ sở dữ liệu ở sai vị " +
    "trí. Phương án C khác ở chỗ nó không hỏi người dùng hệ quy chiếu là gì mà **đo để trả lời câu hỏi " +
    "đó**, rồi tự kiểm tra lại kết quả của chính mình sau khi ghi."),

  // ------------------------------------------------------------------ 4
  h1("4. Bằng chứng đo được trên tệp mẫu 3 000 điểm"),
  p("Các con số dưới đây lấy từ lần chạy thật trên tệp `RTK_HP_demo3000.csv` — 3 000 điểm đo RTK khu vực " +
    "Hải Phòng, có đồng thời kinh/vĩ độ và toạ độ mét cho từng điểm."),
  spacer(),
  table(
    ["Phép đo", "Kết quả", "Ý nghĩa"],
    [
      ["Sai số khớp của hệ được chọn", "0,0004 m",
        "Tổ hợp kinh tuyến trục 107°45′ / múi 3° / WGS 84 TM tái lập đúng X, Y có sẵn trong tệp"],
      ["Sai số khớp của phương án VN-2000 quốc gia", "224,075 m",
        "Chênh lệch giữa hai cách hiểu “VN-2000” hiện ra thành con số, không còn là phỏng đoán"],
      ["Sai số giá trị sau khi ghi", "cỡ 10⁻⁹ m",
        "Toạ độ trong tệp kết quả so với công thức trắc địa độc lập"],
      ["Sai số hiển thị sau khi ghi", "khoảng 0,0007 m",
        "Chiếu ngược lớp đã ghi về WGS 84 rồi so với vị trí gốc; bắt lỗi hệ quy chiếu ghi kèm tệp"],
      ["Chênh giữa bộ 7 tham số và mã EPSG", "0,75 m",
        "QĐ 05/2007 dùng quy ước *position vector*, cơ sở dữ liệu EPSG dùng *coordinate frame*"],
    ],
    [2600, 1500, 4972]),
  caption("Bảng 2. Số liệu đo trên tệp mẫu 3 000 điểm."),
  p("Đối chiếu 0,0004 m với 224,075 m là toàn bộ lập luận của phương án C: hai giả thiết về hệ quy chiếu " +
    "không được cân nhắc bằng kinh nghiệm mà bằng sai số tái lập, và khoảng cách giữa chúng lớn tới mức " +
    "không còn chỗ cho tranh luận. Con số 0,0007 m còn lại sau khi ghi chính là giới hạn hai chiều của " +
    "phép dịch datum — thư viện PROJ cũng cho kết quả tương đương — chứ không phải sai sót của công cụ."),

  // ------------------------------------------------------------------ 5
  h1("5. Từ PostGIS lên WebGIS"),
  p("Lớp điểm được ghi thẳng vào PostGIS qua ô đầu ra chuẩn của Processing (*Save to Database Table*), " +
    "nên không phát sinh tệp trung gian và không mất thuộc tính tiếng Việt: trong PostGIS, " +
    "`Ghi chú chi tiết công trình` là tên trường hợp lệ. Với lô rất lớn, cách nhanh hơn vẫn là xuất ra " +
    "tệp rồi nạp bằng `ogr2ogr` với tham số gom giao dịch `-gt 65536` — phương án B giữ nguyên giá trị " +
    "của nó ở đây, như một cách bổ sung chứ không phải thay thế."),
  p("Về phía WebGIS, điểm cần thống nhất là SRID. Hồ sơ giao nộp cần toạ độ VN-2000 quốc gia, còn nền " +
    "bản đồ web hiển thị theo EPSG:4326 hoặc EPSG:3857. Cách bền vững là lưu **một** hệ chuẩn trong cơ " +
    "sở dữ liệu và để PostGIS chiếu về hệ hiển thị khi phục vụ (`ST_Transform`), thay vì giữ nhiều bản " +
    "sao của cùng một lô ở các hệ khác nhau — chính các bản sao ấy sinh ra tình trạng mỗi lớp lệch nhau " +
    "vài trăm mét mà không ai truy được lỗi từ đâu."),
  note("Vì mỗi lần chạy đều được ghi vào Processing History cùng nhật ký từng bước, một lô đã đồng bộ " +
    "lên WebGIS luôn truy ngược được: tệp nguồn nào, hệ quy chiếu nào, sai số bao nhiêu, ghi vào bảng " +
    "nào và lúc nào. Đây là thứ mà thao tác tay ở phương án A không để lại."),

  // ------------------------------------------------------------------ 6
  h1("6. Nhận định và giới hạn"),
  p("Sự phân công là rõ ràng và nên giữ cho rõ ràng: chuyên gia trắc địa chịu trách nhiệm về chất lượng " +
    "số đo; hệ thống chịu trách nhiệm không làm suy giảm chất lượng ấy trên quãng đường từ tệp máy đo " +
    "vào cơ sở dữ liệu và lên WebGIS. Không công cụ nào cứu được một điểm đo ở trạng thái lời giải " +
    "Float; ngược lại, một lô đo đạt hạn sai centimet vẫn có thể hỏng hoàn toàn vì một ô hệ quy chiếu " +
    "chọn nhầm ở bước nhập liệu. Giá trị của bộ công cụ nằm đúng ở khoảng giữa đó, và được đo bằng cùng " +
    "thứ ngôn ngữ mà người đo vẫn dùng: sai số tính bằng mét."),
  p("Ba giới hạn cần nêu để dùng cho đúng:"),
  li("Công cụ hiện chỉ xuất **lớp điểm**; dữ liệu đường và vùng dạng WKT chưa được xử lý."),
  li("Bảng gợi ý kinh tuyến trục theo tỉnh lấy từ Bảng 4 Thông tư 973/2001/TT-TCĐC và **chỉ là gợi ý " +
    "hiển thị**. Với hồ sơ địa chính, kinh tuyến trục phải được xác nhận với Sở Tài nguyên và Môi " +
    "trường địa phương; cách chắc chắn nhất vẫn là để công cụ giải từ dữ liệu có sẵn cả kinh/vĩ độ và " +
    "toạ độ mét."),
  li("Phần mềm chỉ đọc `.prj` kiểu ESRI có thể không hiểu bộ bảy tham số dịch datum. Toạ độ trong tệp " +
    "vẫn đúng; chỉ là phần mềm đó tự diễn giải hệ quy chiếu theo cách khác."),

  // ------------------------------------------------------------------ tham chieu
  h1("Tài liệu tham chiếu"),
  li("Thông tư 973/2001/TT-TCĐC — hướng dẫn áp dụng hệ quy chiếu và hệ toạ độ quốc gia VN-2000 (Bảng 4: " +
    "kinh tuyến trục theo tỉnh)."),
  li("Quyết định 05/2007/QĐ-BTNMT — bộ bảy tham số tính chuyển giữa VN-2000 và WGS 84."),
  li("Cơ sở dữ liệu EPSG: EPSG:6960, 5896–5899, 9205–9218, 3405–3406."),
  li("Hướng dẫn sử dụng bộ công cụ “CSV toạ độ Việt Nam” 3.0.0 — mục 6 (hai cái bẫy toạ độ), mục 7 " +
    "(chọn định dạng đầu ra) và mục 8 (tự kiểm tra sau khi ghi)."),
];

// ------------------------------------------------------------------- tai lieu
const doc = new Document({
  creator: "CSV toạ độ Việt Nam",
  title: "Cập nhật cơ sở dữ liệu không gian từ kết quả đo RTK-GNSS",
  description: "Ghi chú kỹ thuật: so sánh các phương án đưa số liệu đo RTK-GNSS vào PostGIS và đồng bộ lên WebGIS",
  styles: {
    default: {
      document: {
        run: { font: FONT, size: 22, color: "1A1A1A" },
        paragraph: { spacing: { line: 264, after: 130 } },
      },
      heading1: {
        run: { font: FONT, size: 26, bold: true, color: BLUE },
        paragraph: { spacing: { before: 260, after: 120 }, keepNext: true },
      },
    },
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
            children: ["Cập nhật CSDL không gian từ kết quả đo RTK-GNSS · trang ", PageNumber.CURRENT],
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
