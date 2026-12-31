"""Serve a frozen ODBC sample on loopback. Native Windows and macOS verification pending."""
import argparse
import asyncio
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sys

import pyodbc

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import meter


def serve_http(rows):
    body = json.dumps([dict(zip(meter.COLUMNS, row)) for row in rows]).encode("ascii")

    class History(BaseHTTPRequestHandler):
        timeout = 3

        def do_GET(self):
            if self.path != "/meter/history":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    with HTTPServer(("127.0.0.1", 18881), History) as server:
        print("Ready http://127.0.0.1:18881/meter/history", flush=True)
        server.serve_forever()


async def serve_registers(rows):
    from modbus.loopback import HOST, PORT, register_server

    latest = {row[2]: row for row in rows}
    if set(latest) != {"CH1", "CH2"}:
        raise ValueError("The two-slot register map requires both channels")
    server = register_server([latest["CH1"], latest["CH2"]])
    try:
        await server.serve_forever(background=True)
        print(f"Ready Modbus TCP {HOST}:{PORT}, unit 1, FC04, offset 0, count 20", flush=True)
        await asyncio.Event().wait()
    finally:
        await server.shutdown()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--driver", default=meter.DRIVER)
    parser.add_argument("mode", choices=("http", "modbus"))
    parser.add_argument("database", type=Path)
    args = parser.parse_args()
    try:
        rows = meter.read_batch(args.driver, args.database)
        if args.mode == "http":
            serve_http(rows)
        else:
            asyncio.run(serve_registers(rows))
    except KeyboardInterrupt:
        return
    except (OSError, ValueError, TypeError, RuntimeError, ImportError, pyodbc.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
