#!/usr/bin/env python3
"""Read-only local browser for saved reference papers."""
from __future__ import annotations

import argparse
import hashlib
import json
import mimetypes
import shutil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import quote, urlsplit


REPO = Path(__file__).resolve().parents[1]
PAPERS = REPO / "reference-papers"
ASSETS = Path(__file__).with_name("paper_viewer_static")
ALLOWED = {".pdf", ".doc", ".docx", ".png", ".jpg", ".jpeg", ".webp"}
IMAGES = {".png", ".jpg", ".jpeg", ".webp"}


def paper_files(local_path: str) -> list[Path]:
    candidate = Path(local_path)
    if candidate.is_absolute() or not candidate.parts or candidate.parts[0] != "reference-papers":
        return []
    root = PAPERS.resolve()
    file = (REPO / candidate).resolve()
    if not file.is_relative_to(root) or not file.is_file() or file.suffix.lower() not in ALLOWED:
        return []
    if file.suffix.lower() not in IMAGES:
        return [file]
    return sorted(p for p in file.parent.iterdir() if p.is_file() and p.suffix.lower() in IMAGES
                  and p.resolve().is_relative_to(root))


def catalog() -> tuple[list[dict], dict[str, list[Path]]]:
    path = PAPERS / "catalog.json"
    rows = json.loads(path.read_text(encoding="utf-8")).get("papers", []) if path.is_file() else []
    result, paths = [], {}
    for row in rows:
        if not isinstance(row, dict):
            continue
        local_path = row.get("local_path", "")
        if not isinstance(local_path, str):
            continue
        paper_id = hashlib.sha256(local_path.encode()).hexdigest()[:20]
        files = paper_files(local_path)
        paths[paper_id] = files
        dims = row.get("curriculum_dimensions") or {}
        result.append({
            "id": paper_id,
            "title": row.get("source_title") or "未命名试卷",
            "stage": dims.get("stage") or "待核对",
            "subject": dims.get("subject") or "待核对",
            "edition": dims.get("edition") or "待核对",
            "grade": dims.get("grade") or "待核对",
            "term": dims.get("term") or "待核对",
            "newEdition": dims.get("is_new_edition"),
            "purpose": row.get("purpose") or "待核对",
            "region": row.get("region") or "待核对",
            "year": row.get("academic_year") or "待核对",
            "publisher": row.get("publisher") or row.get("source_platform") or "来源待核对",
            "sourceUrl": row.get("source_url") or "",
            "sourceId": row.get("source_id") or "",
            "status": row.get("verification_result") or "待核对",
            "pages": row.get("page_count"),
            "materialId": row.get("material_id") or "",
            "files": [{"name": p.name, "url": f"/file/{paper_id}/{i}", "type": p.suffix.lower()}
                      for i, p in enumerate(files)],
        })
    return result, paths


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.serve(include_body=True)

    def do_HEAD(self):
        self.serve(include_body=False)

    def serve(self, *, include_body: bool):
        path = urlsplit(self.path).path
        if path in ("/", "/index.html", "/style.css", "/app.js"):
            name = "index.html" if path == "/" else path[1:]
            file = ASSETS / name
            self.send_file(file, include_body)
            return
        if path == "/api/papers":
            try:
                payload = json.dumps({"papers": catalog()[0]}, ensure_ascii=False).encode()
            except (OSError, ValueError, TypeError):
                self.send_error(500, "Unable to read paper catalog")
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if include_body:
                self.wfile.write(payload)
            return
        if path.startswith("/file/"):
            parts = path.split("/")
            if len(parts) == 4 and parts[3].isdigit():
                try:
                    files = catalog()[1].get(parts[2], [])
                except (OSError, ValueError, TypeError):
                    self.send_error(500, "Unable to read paper catalog")
                    return
                index = int(parts[3])
                if index < len(files):
                    self.send_file(files[index], include_body, attachment=files[index].suffix.lower() in {".doc", ".docx"})
                    return
        self.send_error(404, "Not found")

    def send_file(self, file: Path, include_body: bool, *, attachment: bool = False):
        try:
            with file.open("rb") as source:
                size = file.stat().st_size
                self.send_response(200)
                self.send_header("Content-Type", mimetypes.guess_type(file.name)[0] or "application/octet-stream")
                self.send_header("Content-Length", str(size))
                self.send_header("X-Content-Type-Options", "nosniff")
                if attachment:
                    self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{quote(file.name)}")
                self.end_headers()
                if include_body:
                    try:
                        shutil.copyfileobj(source, self.wfile)
                    except (BrokenPipeError, ConnectionResetError):
                        pass  # Browser cancelled the PDF request after navigation.
        except OSError:
            self.send_error(404, "File not found")


def main():
    parser = argparse.ArgumentParser(description="本地试卷资料查看器（只读）")
    parser.add_argument("--port", type=int, default=8089)
    args = parser.parse_args()
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"试卷资料查看器：http://127.0.0.1:{args.port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.server_close()


if __name__ == "__main__":
    main()
