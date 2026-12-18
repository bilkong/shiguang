import type { PDFDocumentProxy } from "pdfjs-dist";

/** Print the same pages used by the preview, including their physical size. */
export async function printDocument(
  pdf: PDFDocumentProxy,
  title: string,
  frame: HTMLIFrameElement,
) {
  const target = frame.contentDocument;
  const printWindow = frame.contentWindow;
  if (!target || !printWindow) throw Error("无法打开打印页面，请下载 PDF 后打印。");
  const first = await pdf.getPage(1);
  const size = first.getViewport({ scale: 1 });
  target.open();
  target.write(`<!doctype html><html><head><style>
    @page { size: ${size.width}pt ${size.height}pt; margin: 0; }
    html, body { margin: 0; padding: 0; }
    .sheet { break-after: page; page-break-after: always; overflow: hidden; }
    .sheet:last-child { break-after: auto; page-break-after: auto; }
    canvas { display: block; width: 100%; height: 100%; }
  </style></head><body></body></html>`);
  target.close();
  target.title = title;
  for (let number = 1; number <= pdf.numPages; number++) {
    if (!frame.isConnected) return;
    const page = await pdf.getPage(number);
    const viewport = page.getViewport({ scale: 150 / 72 });
    const sheet = target.createElement("div");
    sheet.className = "sheet";
    sheet.style.width = `${size.width}pt`;
    sheet.style.height = `${size.height}pt`;
    const canvas = target.createElement("canvas");
    canvas.width = Math.ceil(viewport.width);
    canvas.height = Math.ceil(viewport.height);
    sheet.append(canvas);
    target.body.append(sheet);
    await page.render({ canvas, viewport, intent: "print" }).promise;
  }
  if (!frame.isConnected) return;
  printWindow.focus();
  printWindow.print();
}
