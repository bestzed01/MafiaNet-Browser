import unittest
from server import make_frame, read_frame, MafiaHTTPServer

class FakeSocket:
    def __init__(self, data): self.data=bytearray(data)
    def recv(self,n):
        if not self.data: return b''
        out=self.data[:n]; del self.data[:n]; return bytes(out)

def masked_frame(payload, opcode=1):
    if isinstance(payload,str): payload=payload.encode()
    mask=b'ABCD'; n=len(payload); h=bytearray([0x80|opcode])
    if n<126: h.append(0x80|n)
    elif n<65536: h.append(0x80|126); h.extend(n.to_bytes(2,'big'))
    else: h.append(0x80|127); h.extend(n.to_bytes(8,'big'))
    h.extend(mask); h.extend(bytes(b^mask[i%4] for i,b in enumerate(payload)))
    return bytes(h)

class WebSocketTests(unittest.TestCase):
    def test_server_text_frame(self):
        frame=make_frame('hello')
        self.assertEqual(frame,b'\x81\x05hello')
    def test_client_masked_frame(self):
        opcode,payload=read_frame(FakeSocket(masked_frame('hello')))
        self.assertEqual(opcode,1); self.assertEqual(payload,b'hello')
    def test_extended_length(self):
        payload='x'*300
        opcode,decoded=read_frame(FakeSocket(masked_frame(payload)))
        self.assertEqual(opcode,1); self.assertEqual(len(decoded),300)
    def test_http_static_index(self):
        import socket, threading
        server=MafiaHTTPServer('127.0.0.1',0)
        # Test static path resolution and HTTP response without starting accept loop.
        a,b=socket.socketpair()
        t=threading.Thread(target=server.serve_static,args=(a,'GET','/')); t.start()
        b.sendall(b'')
        response=b.recv(4096); t.join(2)
        self.assertIn(b'200 OK',response); self.assertIn(b'MAFIANET',response)
        a.close(); b.close()

if __name__=='__main__': unittest.main()
