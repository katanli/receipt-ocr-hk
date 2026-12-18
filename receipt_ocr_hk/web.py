"""Local web UI — single page, Python standard library only.

Run:  python -m receipt_ocr_hk.cli serve [--port 8765]
Then open http://127.0.0.1:8765 in a browser.

Privacy by design: the server binds to localhost only, images are OCR'd
in memory and never written to disk or sent anywhere.
"""

from __future__ import annotations

import cgi
import io
import json
import os
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .cli import row_of
from .engines import OCREngine, get_engine, pick_language
from .extract import extract_fields

PAGE = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<title>receipt-ocr-hk — 繁體中文單據 OCR</title>
<style>
  body { font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 960px; padding: 0 1rem; }
  #drop { border: 2px dashed #888; border-radius: 12px; padding: 2.5rem; text-align: center; color: #555; }
  #drop.over { border-color: #0a7; color: #0a7; }
  table { border-collapse: collapse; width: 100%; margin-top: 1rem; }
  th, td { border: 1px solid #ccc; padding: .4rem .5rem; }
  td[contenteditable] { background: #fffbe6; }
  button { padding: .55rem 1.1rem; border-radius: 8px; border: 0; background: #0a7; color: #fff; cursor: pointer; }
  .privacy { background: #eef7f0; border: 1px solid #bcd8c2; border-radius: 8px; padding: .6rem 1rem; }
</style>
</head>
<body>
<h1>🧾 receipt-ocr-hk</h1>
<p>繁體中文單據 OCR 掃描 — 拖入單據相片，自動抽出日期、商戶、總金額，可即場修改再下載 CSV。</p>
<p class="privacy">🔒 <strong>全程離線、私隱安全：</strong>本頁面只在本機（localhost）運行，
圖片只會在你部電腦做 OCR，唔會上傳去任何伺服器。</p>
<div id="drop">將單據圖片拖嚟呢度，或者 <label style="text-decoration:underline;cursor:pointer">
揀檔案<input id="file" type="file" accept="image/*" multiple hidden></label>（可多選）</div>
<p id="status"></p>
<table id="tbl" hidden>
  <thead><tr><th>檔案</th><th>日期</th><th>商戶</th><th>總額</th><th>貨幣</th></tr></thead>
  <tbody></tbody>
</table>
<p><button id="csv" hidden>⬇ 下載 CSV</button></p>
<script>
const rows = [];
const drop = document.getElementById('drop'), fileIn = document.getElementById('file');
const status = document.getElementById('status'), tbl = document.getElementById('tbl');
const tbody = tbl.querySelector('tbody'), csvBtn = document.getElementById('csv');
async function handle(files) {
  for (const f of files) {
    status.textContent = 'OCR 處理中：' + f.name + ' …';
    const fd = new FormData(); fd.append('image', f);
    const res = await fetch('/api/ocr', { method: 'POST', body: fd });
    const data = await res.json();
    if (!res.ok) { status.textContent = '出錯：' + (data.error || res.status); continue; }
    rows.push(data);
    const tr = document.createElement('tr');
    [data.file, data.date, data.merchant, data.total, data.currency].forEach((v, i) => {
      const td = document.createElement('td'); td.textContent = v;
      if (i > 0) { td.contentEditable = 'true'; td.addEventListener('input', () => {
        rows[rows.length - 1][['file','date','merchant','total','currency'][i]] = td.textContent.trim(); }); }
      tr.appendChild(td);
    });
    tbody.appendChild(tr);
    tbl.hidden = false; csvBtn.hidden = false;
    status.textContent = '完成：' + f.name + '（表格入面嘅格可以直接改）';
  }
}
drop.addEventListener('dragover', e => { e.preventDefault(); drop.classList.add('over'); });
drop.addEventListener('dragleave', () => drop.classList.remove('over'));
drop.addEventListener('drop', e => { e.preventDefault(); drop.classList.remove('over'); handle(e.dataTransfer.files); });
fileIn.addEventListener('change', () => handle(fileIn.files));
csvBtn.addEventListener('click', async () => {
  const res = await fetch('/api/csv', { method: 'POST', headers: {'Content-Type': 'application/json'},
                                         body: JSON.stringify({ rows }) });
  const blob = await res.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = 'receipts.csv'; a.click();
});
</script>
</body>
</html>
"""


def make_handler(engine: OCREngine, lang: str):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):  # keep the console quiet
            pass

        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            if isinstance(body, str):
                body = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, PAGE, "text/html; charset=utf-8")
            else:
                self._send(404, json.dumps({"error": "not found"}))

        def do_POST(self):
            if self.path == "/api/ocr":
                form = cgi.FieldStorage(
                    fp=self.rfile, headers=self.headers,
                    environ={"REQUEST_METHOD": "POST",
                             "CONTENT_TYPE": self.headers.get("Content-Type", "")},
                )
                item = form["image"] if "image" in form else None
                if item is None or not getattr(item, "filename", ""):
                    return self._send(400, json.dumps({"error": "no image uploaded"}))
                suffix = os.path.splitext(item.filename)[1] or ".png"
                with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                    tmp.write(item.file.read())
                    tmp_path = tmp.name
                try:
                    text = engine.image_to_text(tmp_path, lang)
                finally:
                    os.unlink(tmp_path)
                row = row_of(item.filename, extract_fields(text))
                return self._send(200, json.dumps(row, ensure_ascii=False))
            if self.path == "/api/csv":
                length = int(self.headers.get("Content-Length", 0))
                payload = json.loads(self.rfile.read(length) or b"{}")
                from .cli import write_csv

                buf = io.StringIO()
                write_csv(payload.get("rows", []), buf)
                return self._send(200, "\ufeff" + buf.getvalue(),
                                  "text/csv; charset=utf-8")
            return self._send(404, json.dumps({"error": "not found"}))

    return Handler


def serve(port: int = 8765, engine_name: str = "tesseract",
          lang: str = "chi_tra") -> int:
    engine = get_engine(engine_name)
    chosen = pick_language(engine, lang)
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(engine, chosen))
    print(f"receipt-ocr-hk 網頁介面：http://127.0.0.1:{port} "
          f"(引擎 {engine.name}，語言 {chosen}；Ctrl+C 停止)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止。")
    return 0
