"""Local confirmation, active-turn waiting, and handoff to a ready review page."""
import argparse
import hashlib
import json
import os
import re
import threading
import time
from functools import partial
from html.parser import HTMLParser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
OPTIONS = {'record': ('done',), 'audition': (), 'sample': ('ok', 'revise'), 'compare': ('A', 'B'), 'final': ('done', 'revise')}
PAGES = {'sample': '', 'compare': 'compare', 'final': 'final'}


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:24]


def local_url(value):
    u = urlsplit(value)
    if u.scheme != 'http' or u.hostname not in ('localhost', '127.0.0.1') or u.username or u.password or not u.port:
        raise ValueError('需要本机网页地址')
    return value


class Gate:
    def __init__(self, folder, stage, source):
        self.file = Path(folder) / ('.kaikou-' + stage + '.json')
        self.stage = stage
        self.source = source  # revision, can confirm, existing decision (blind audition)
        self.lock = threading.Lock()
        self.listener = None
        thread = os.environ.get('CODEX_THREAD_ID', '')
        self.chat = 'codex://threads/' + thread if re.fullmatch(r'[0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12}', thread) else ''

    def update(self, action, body):
        with self.lock:
            version, ready, saved = self.source()
            record = {}
            if self.file.exists():
                record = json.loads(self.file.read_text())
            if record.get('version') != version or (saved and saved != record.get('choice')):
                record = {'version': version}
            if saved:
                record['choice'] = saved
            if action != 'state' and body.get('version') != version:
                raise ValueError('内容已更新，请刷新页面')
            choice = record.get('choice')
            if action == 'confirm':
                incoming = body.get('choice')
                if not ready or incoming not in OPTIONS[self.stage]:
                    raise ValueError('当前还不能确认这一步')
                if choice and incoming != choice:
                    raise ValueError('本轮已有选择，请刷新查看')
                record['choice'] = incoming
            elif action == 'listen':
                self.listener = (version, time.monotonic())
                if choice:
                    record['received'] = True
            elif action == 'next':
                if not choice or body.get('choice') != choice:
                    raise ValueError('选择已有变化，请重新读取')
                record['next'] = local_url(body['url'])
            if action in ('confirm', 'next') or (action == 'listen' and choice):
                self.file.parent.mkdir(parents=True, exist_ok=True)
                temp = self.file.with_suffix('.tmp')
                temp.write_text(json.dumps(record, ensure_ascii=False))
                os.replace(temp, self.file)
            waiting = bool(self.listener and self.listener[0] == version and time.monotonic() - self.listener[1] < 12)
            return {**record, 'ready': ready, 'waiting': waiting, 'chat': self.chat, 'stage': self.stage}


def handle(handler, gates):
    path = urlsplit(handler.path).path
    if not path.startswith('/_kaikou/'):
        return False
    host = handler.headers.get('Host', '')
    port = handler.server.server_port
    if host not in (f'localhost:{port}', f'127.0.0.1:{port}'):
        handler.send_error(403)
        return True
    def send(code, data, kind='application/json; charset=utf-8'):
        content = data if isinstance(data, bytes) else json.dumps(data, ensure_ascii=False).encode()
        handler.send_response(code)
        handler.send_header('Content-Type', kind)
        handler.send_header('Cache-Control', 'no-store')
        handler.send_header('Content-Length', str(len(content)))
        handler.end_headers()
        handler.wfile.write(content)
    if path == '/_kaikou/ui.js' and handler.command == 'GET':
        send(200, (HERE / 'ui.js').read_bytes(), 'application/javascript; charset=utf-8')
        return True
    parts = path.strip('/').split('/')
    if len(parts) != 3 or parts[1] not in gates:
        send(404, {'error':'未知步骤'})
        return True
    stage, action = parts[1:]
    body = {}
    try:
        if not (action == 'state' and handler.command == 'GET'):
            if (handler.command != 'PUT' or action not in ('confirm','listen','next')
                or handler.headers.get('X-Kaikou') != '1' or handler.headers.get('Origin', 'http://'+host) != 'http://'+host):
                send(403, {'error':'无效的确认请求'})
                return True
            size = int(handler.headers.get('Content-Length', '0'))
            if not 0 < size <= 4096:
                raise ValueError('请求长度错误')
            body = json.loads(handler.rfile.read(size))
            if not isinstance(body, dict):
                raise ValueError('无效请求')
        send(200, gates[stage].update(action, body))
    except (ValueError, OSError, KeyError) as e:
        send(409, {'error':str(e)})
    return True


class AudioSources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.files = []
    def handle_starttag(self, tag, attrs):
        src = dict(attrs).get('src')
        if tag in ('audio','source') and src:
            self.files.append(src)


def media_state(root, stage):
    page = root / PAGES[stage] / 'index.html'
    audio = AudioSources()
    if not page.is_file():
        return '', False, None
    audio.feed(page.read_text())
    # Hash media identity so refreshing the same round retains the choice, replacing media starts a new round.
    stamps = []
    for src in dict.fromkeys(audio.files):
        p = page.parent / src
        if not p.is_file():
            return '', False, None
        s = p.stat()
        stamps.append((src, str(p.resolve()), s.st_size, s.st_mtime_ns))
    return fingerprint([stage, stamps]), bool(stamps), None


def rpc(address, stage, action, data=None):
    url = local_url(address).rstrip('/') + '/_kaikou/' + stage + '/' + action
    req = Request(url, data=json.dumps(data).encode() if data is not None else None,
                  method='PUT' if data is not None else 'GET', headers={'X-Kaikou':'1','Content-Type':'application/json'})
    with urlopen(req, timeout=5) as r:
        return json.load(r)


class ReviewHandler(SimpleHTTPRequestHandler):
    def do_GET(self):
        if not handle(self, self.server.gates):
            super().do_GET()
    def do_PUT(self):
        if not handle(self, self.server.gates):
            self.send_error(404)
    def list_directory(self, path):
        self.send_error(404)
    def log_message(self, *args):
        pass


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='cmd',required=True)
    serve = sub.add_parser('serve')
    serve.add_argument('--directory',type=Path,required=True)
    serve.add_argument('--state',type=Path,required=True)
    serve.add_argument('--port',type=int,default=8767)
    for name in ('wait','next'):
        p = sub.add_parser(name)
        p.add_argument('server',help='服务根地址，例如 http://127.0.0.1:8767')
        p.add_argument('stage',choices=OPTIONS)
        if name == 'next':
            p.add_argument('version')
            p.add_argument('choice')
            p.add_argument('url')
    a = parser.parse_args()
    if a.cmd == 'serve':
        root = a.directory.resolve(strict=True)
        srv = ThreadingHTTPServer(('127.0.0.1',a.port),partial(ReviewHandler,directory=str(root)))
        srv.gates = {s:Gate(a.state,s,partial(media_state,root,s)) for s in PAGES}
        srv.serve_forever()
        return
    if a.cmd == 'next':
        result = rpc(a.server,a.stage,'next',{'version':a.version,'choice':a.choice,'url':local_url(a.url)})
    else:
        state = rpc(a.server,a.stage,'state')
        while True:
            try:
                result = rpc(a.server,a.stage,'listen',{'version':state['version']})
            except HTTPError as err:
                if err.code != 409:
                    raise
                state = rpc(a.server,a.stage,'state')
                continue
            if result.get('choice'):
                break
            time.sleep(1)
    print(json.dumps(result,ensure_ascii=False),flush=True)

if __name__ == '__main__':
    main()
