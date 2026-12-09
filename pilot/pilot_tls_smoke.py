import http.client, os, re, secrets, socket, ssl, subprocess, sys, tempfile, threading, time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlencode
from werkzeug.security import generate_password_hash
from pilot import connect, init_db

class Proxy(BaseHTTPRequestHandler):
    def do_GET(self):
        self.relay()
    def do_POST(self):
        self.relay()
    def relay(self):
        with closing(http.client.HTTPConnection("127.0.0.1", upstream, timeout=4)) as backend:
            headers = {"Host": self.headers["Host"], "X-Forwarded-Proto": "https", "X-Forwarded-For": self.client_address[0]}
            for key in ("Cookie", "Content-Type"):
                if key in self.headers:
                    headers[key] = self.headers[key]
            backend.request(self.command, self.path, self.rfile.read(int(self.headers.get("Content-Length", "0"))), headers)
            result = backend.getresponse()
            data = result.read()
            self.send_response(result.status)
            for key, value in result.getheaders():
                if key.lower() in ("set-cookie", "location", "strict-transport-security"):
                    self.send_header(key,value)
            self.end_headers()
            self.wfile.write(data)
    def log_message(self, *args):
        pass

with tempfile.TemporaryDirectory() as temp:
    p = Path(temp)
    key, cert, db = [p / n for n in ("test.key", "test.pem", "pilot.db")]
    subprocess.run(["openssl","req","-x509","-nodes","-newkey","rsa:2048","-days","1","-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost","-keyout",key,"-out",cert],check=True,capture_output=True)
    init_db(db)
    pwd = secrets.token_urlsafe(25)
    with closing(connect(db)) as c, c:
        c.execute("INSERT INTO users(email,role,pw_hash) VALUES (?,?,?)",("trainer@example.test", "trainer", generate_password_hash(pwd)))
    with closing(socket.socket()) as s:
        s.bind(("127.0.0.1",0))
        upstream=s.getsockname()[1]
    env=dict(os.environ, KARMOLAB_PILOT_HOST="pilot.example.test", KARMOLAB_PILOT_DB=str(db), KARMOLAB_PILOT_SECRET=secrets.token_urlsafe(48), KARMOLAB_AI_ENABLED="0")
    proc=subprocess.Popen([sys.executable,"-B","-m","gunicorn","-c","pilot_gunicorn.py","--bind",f"127.0.0.1:{upstream}","pilot_wsgi:from_env()"],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(80):
            try:
                with socket.create_connection(("127.0.0.1", upstream), timeout=.1):
                    break
            except OSError:
                if proc.poll() is not None:
                    raise RuntimeError("Gunicorn failed to start")
                time.sleep(.05)
        else:
            raise RuntimeError("Gunicorn startup timed out")
        with ThreadingHTTPServer(("127.0.0.1",0),Proxy) as proxy:
            tls=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            tls.load_cert_chain(cert,key)
            proxy.socket=tls.wrap_socket(proxy.socket,server_side=True)
            thread=threading.Thread(target=proxy.serve_forever,daemon=True)
            thread.start()
            try:
                trusted=ssl.create_default_context(cafile=str(cert))
                def call(path, form=None, cookie=None):
                    headers={"Host":"pilot.example.test"}
                    if cookie:
                        headers["Cookie"]=cookie
                    if form:
                        headers["Content-Type"]="application/x-www-form-urlencoded"
                    with closing(http.client.HTTPSConnection("localhost",proxy.server_port,context=trusted,timeout=6)) as conn:
                        conn.request("POST" if form else "GET",path,urlencode(form) if form else None,headers)
                        res=conn.getresponse()
                        return res.status, res.getheader("Set-Cookie"), res.getheader("Strict-Transport-Security"), res.read().decode()
                assert call("/healthz")[0]==200
                status, cookie, hsts, page=call("/")
                assert status==200 and hsts and "Secure" in cookie
                csrf=re.search(r'name="csrf" value="([^"]+)',page).group(1)
                status, signed, _, _=call("/login",{"csrf":csrf,"email":"trainer@example.test","password":pwd},cookie.split(";")[0])
                assert status==303 and "Secure" in signed
                assert "Trainer dashboard" in call("/",cookie=signed.split(";")[0])[3]
                print("Gunicorn + local verified TLS reverse proxy: health, secure session and trainer login PASS")
            finally:
                proxy.shutdown()
                thread.join()
    finally:
        proc.terminate()
        proc.wait(timeout=10)
