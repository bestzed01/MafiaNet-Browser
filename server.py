"""Minimal HTTP + RFC 6455 WebSocket server using only Python's standard library."""
import base64, hashlib, json, mimetypes, os, socket, threading, signal, sys
from pathlib import Path
from game import MafiaGame

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
MAX_FRAME = 65536

class WebSocketError(Exception): pass

def recv_exact(sock, n):
    data = bytearray()
    while len(data) < n:
        chunk = sock.recv(n-len(data))
        if not chunk: raise ConnectionError("peer disconnected")
        data.extend(chunk)
    return bytes(data)

def read_frame(sock):
    h = recv_exact(sock,2); b1,b2 = h
    fin, opcode = bool(b1 & 0x80), b1 & 0x0F
    masked = bool(b2 & 0x80); length = b2 & 0x7F
    if b1 & 0x70: raise WebSocketError("Reserved frame bits must be zero")
    if not fin: raise WebSocketError("Fragmented frames are not supported")
    if opcode in (0x8, 0x9, 0xA) and length > 125: raise WebSocketError("Control frames cannot exceed 125 bytes")
    if opcode not in (0x1,0x8,0x9,0xA): raise WebSocketError("Unsupported WebSocket opcode")
    if length == 126: length = int.from_bytes(recv_exact(sock,2),"big")
    elif length == 127: length = int.from_bytes(recv_exact(sock,8),"big")
    if length > MAX_FRAME: raise WebSocketError("Frame exceeds 64 KiB limit")
    if not masked: raise WebSocketError("Client frames must be masked")
    mask = recv_exact(sock,4); payload = bytearray(recv_exact(sock,length))
    for i in range(length): payload[i] ^= mask[i%4]
    return opcode, bytes(payload)

def make_frame(payload, opcode=1):
    if isinstance(payload,str): payload=payload.encode("utf-8")
    n=len(payload); head=bytearray([0x80 | opcode])
    if n < 126: head.append(n)
    elif n <= 65535: head.append(126); head.extend(n.to_bytes(2,"big"))
    else: head.append(127); head.extend(n.to_bytes(8,"big"))
    return bytes(head)+payload

class MafiaHTTPServer:
    def __init__(self, host="0.0.0.0", port=8080):
        self.host,self.port=host,port; self.listener=None; self.clients={}; self.clients_lock=threading.RLock(); self.running=False
        self.game=MafiaGame(self.send_json,self.broadcast)

    def send_json(self,pid,obj):
        with self.clients_lock: conn=self.clients.get(pid)
        if conn:
            try: conn.sendall(make_frame(json.dumps(obj,ensure_ascii=False)))
            except OSError: self.drop(pid)

    def broadcast(self,room_code,obj):
        room=self.game.rooms.get(room_code)
        if room:
            for pid in list(room.players): self.send_json(pid,obj)

    def drop(self,pid):
        with self.clients_lock: conn=self.clients.pop(pid,None)
        if conn:
            try: conn.close()
            except OSError: pass
            self.game.on_disconnect(pid)

    def serve(self):
        self.listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM); self.listener.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
        self.listener.bind((self.host,self.port)); self.listener.listen(100); self.running=True
        print(f"MafiaNet Browser listening at http://{self.host}:{self.port}")
        try:
            while self.running:
                conn,addr=self.listener.accept(); threading.Thread(target=self.handle,args=(conn,addr),daemon=True).start()
        except OSError:
            if self.running: raise
        finally: self.close()

    def close(self):
        self.running=False
        if self.listener:
            try: self.listener.close()
            except OSError: pass
        with self.clients_lock: pairs=list(self.clients.items()); self.clients.clear()
        for _,c in pairs:
            try: c.close()
            except OSError: pass

    def handle(self,conn,addr):
        pid=None
        try:
            conn.settimeout(20); request=bytearray()
            while b"\r\n\r\n" not in request:
                part=conn.recv(4096)
                if not part: return
                request.extend(part)
                if len(request)>16384: raise ValueError("HTTP headers too large")
            header,extra=bytes(request).split(b"\r\n\r\n",1)
            lines=header.decode("iso-8859-1").split("\r\n"); method,path,_=lines[0].split(" ",2)
            headers={}
            for line in lines[1:]:
                if ":" in line:
                    k,v=line.split(":",1); headers[k.strip().lower()]=v.strip()
            if path.split("?",1)[0]=="/ws" and headers.get("upgrade","").lower()=="websocket":
                key=headers.get("sec-websocket-key")
                try: valid_key = len(base64.b64decode(key or "", validate=True)) == 16
                except Exception: valid_key = False
                if headers.get("sec-websocket-version") != "13" or not valid_key:
                    self.http(conn,"400 Bad Request",b"Invalid WebSocket handshake"); return
                accept=base64.b64encode(hashlib.sha1((key+GUID).encode()).digest()).decode()
                conn.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Accept: "+accept+"\r\n\r\n").encode())
                conn.settimeout(None); pid=os.urandom(12).hex()
                with self.clients_lock: self.clients[pid]=conn
                while True:
                    opcode,payload=read_frame(conn)
                    if opcode==0x8:
                        try: conn.sendall(make_frame(payload,0x8))
                        except OSError: pass
                        break
                    if opcode==0x9: conn.sendall(make_frame(payload,0xA)); continue
                    if opcode==0xA: continue
                    if opcode!=0x1: raise WebSocketError("Only text frames are supported")
                    try: msg=json.loads(payload.decode("utf-8")); self.game.on_message(pid,msg)
                    except (UnicodeDecodeError,json.JSONDecodeError): self.send_json(pid,{"type":"error","message":"Invalid JSON message"})
            else:
                self.serve_static(conn,method,path)
        except (ConnectionError, OSError, ValueError, WebSocketError) as e:
            if isinstance(e,(ValueError,WebSocketError)): print(f"Client {addr}: {e}")
        finally:
            if pid: self.drop(pid)
            else:
                try: conn.close()
                except OSError: pass

    def http(self,conn,status,body):
        conn.sendall(f"HTTP/1.1 {status}\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n".encode()+body)

    def serve_static(self,conn,method,path):
        if method not in ("GET","HEAD"): self.http(conn,"405 Method Not Allowed",b"Method not allowed"); return
        path=path.split("?",1)[0]
        if path=="/": path="/index.html"
        candidate=(STATIC/path.lstrip("/")).resolve()
        if STATIC.resolve() not in candidate.parents or not candidate.is_file(): self.http(conn,"404 Not Found",b"Not found"); return
        body=candidate.read_bytes(); mime=mimetypes.guess_type(str(candidate))[0] or "application/octet-stream"
        head=f"HTTP/1.1 200 OK\r\nContent-Type: {mime}; charset=utf-8\r\nContent-Length: {len(body)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n".encode()
        conn.sendall(head+(b"" if method=="HEAD" else body))

def main():
    port=int(os.environ.get("PORT","8080")); server=MafiaHTTPServer(os.environ.get("HOST","0.0.0.0"),port)
    try: server.serve()
    except KeyboardInterrupt: print("\nShutting down..."); server.close()
if __name__=="__main__": main()
