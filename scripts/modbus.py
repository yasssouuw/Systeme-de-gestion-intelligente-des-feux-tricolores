"""Modbus TCP minimal (fonctions 3, 6, 15) sans dépendance externe."""
import socket
import socketserver
import struct
import threading


def _recv(s, n):
    d = b''
    while len(d) < n:
        p = s.recv(n - len(d))
        if not p:
            raise ConnectionError('connexion fermée')
        d += p
    return d


class Serveur:
    def __init__(self, port):
        self.bobines = [False] * 16
        self.registres = [0] * 16
        self.verrou = threading.Lock()
        outer = self

        class H(socketserver.BaseRequestHandler):
            def handle(self):
                try:
                    while True:
                        tid, _, lg, uid = struct.unpack('>HHHB', _recv(self.request, 7))
                        r = outer._traiter(_recv(self.request, lg - 1))
                        self.request.sendall(struct.pack('>HHHB', tid, 0, len(r) + 1, uid) + r)
                except (ConnectionError, OSError, struct.error):
                    pass

        socketserver.ThreadingTCPServer.allow_reuse_address = True
        self.srv = socketserver.ThreadingTCPServer(('127.0.0.1', port), H)
        self.srv.daemon_threads = True
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def _traiter(self, pdu):
        f = pdu[0]
        with self.verrou:
            if f == 3:
                a, n = struct.unpack('>HH', pdu[1:5])
                v = self.registres[a:a + n]
                return struct.pack('>BB%dH' % len(v), 3, 2 * len(v), *v)
            if f == 6:
                a, v = struct.unpack('>HH', pdu[1:5])
                self.registres[a] = v
                return pdu
            if f == 15:
                a, n = struct.unpack('>HH', pdu[1:5])
                for i in range(n):
                    self.bobines[a + i] = bool(pdu[6 + i // 8] >> (i % 8) & 1)
                return pdu[:5]
        return bytes([f | 0x80, 1])


class Client:
    def __init__(self, port):
        self.port, self.s, self.tid = port, None, 0

    def _echange(self, pdu):
        try:
            if self.s is None:
                self.s = socket.create_connection(('127.0.0.1', self.port), timeout=0.5)
            self.tid = (self.tid + 1) & 0xFFFF
            self.s.sendall(struct.pack('>HHHB', self.tid, 0, len(pdu) + 1, 1) + pdu)
            lg = struct.unpack('>HHHB', _recv(self.s, 7))[2]
            return _recv(self.s, lg - 1)
        except OSError:
            if self.s:
                self.s.close()
            self.s = None
            return None

    def ecrire_bobines(self, adr, bits):
        oct_ = bytearray((len(bits) + 7) // 8)
        for i, b in enumerate(bits):
            oct_[i // 8] |= int(bool(b)) << (i % 8)
        return self._echange(struct.pack('>BHHB', 15, adr, len(bits), len(oct_)) + bytes(oct_))

    def ecrire_registre(self, adr, v):
        return self._echange(struct.pack('>BHH', 6, adr, v))
