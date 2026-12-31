"""Prepare the scene from SOG and serve the local viewer."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import threading
import webbrowser

from prepare import ROOT, prepare


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--no-browser', action='store_true')
    args = parser.parse_args()
    prepare()
    handler = partial(SimpleHTTPRequestHandler, directory=str(ROOT / 'web'))
    with ThreadingHTTPServer(('127.0.0.1', args.port), handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/'
        print('体育馆查看器 ' + url + '\n按 Ctrl+C 退出', flush=True)
        if not args.no_browser:
            threading.Timer(0.5, webbrowser.open, args=[url]).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
