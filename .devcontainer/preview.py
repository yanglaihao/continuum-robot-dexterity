"""Serve the lecture and support byte-range requests for the media players."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import os
import re
import sys

SITE = Path(__file__).resolve().parents[1] / "continuum-robot-dexterity"


class LectureHandler(SimpleHTTPRequestHandler):
    remaining = None

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def send_head(self):
        self.remaining = None
        path = Path(self.translate_path(self.path))
        interval = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range", ""))
        if not interval or self.headers.get("If-Range") or not path.is_file():
            return super().send_head()
        first, last = interval.groups()
        if not first and not last:
            return super().send_head()

        f = path.open("rb")
        try:
            stat = os.fstat(f.fileno())
            size = stat.st_size
            start = int(first) if first else max(0, size - int(last))
            end = min(int(last), size - 1) if first and last else size - 1
            if start > end:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.send_header("Content-Length", "0")
                self.end_headers()
                f.close()
                return None
            self.remaining = end - start + 1
            f.seek(start)
            self.send_response(206)
            self.send_header("Content-Type", self.guess_type(str(path)))
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.send_header("Content-Length", str(self.remaining))
            self.send_header("Last-Modified", self.date_time_string(stat.st_mtime))
            self.end_headers()
            return f
        except BaseException:
            f.close()
            raise

    def copyfile(self, source, outputfile):
        if self.remaining is None:
            return super().copyfile(source, outputfile)
        left = self.remaining
        while left:
            chunk = source.read(min(65536, left))
            if not chunk:
                break
            outputfile.write(chunk)
            left -= len(chunk)


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    ThreadingHTTPServer(("127.0.0.1", port), partial(LectureHandler, directory=str(SITE))).serve_forever()
