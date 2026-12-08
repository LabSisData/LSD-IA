"""Acesso somente do contêiner do portal ao túnel em loopback."""
import select
import socket
import socketserver
import subprocess
import threading
import time


IDLE_TIMEOUT = 180
TOTAL_TIMEOUT = 600
CONNECTIONS = threading.BoundedSemaphore(8)


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        if not CONNECTIONS.acquire(blocking=False):
            return
        try:
            ip = subprocess.check_output(
                ["/usr/bin/docker", "inspect", "-f",
                 '{{(index .NetworkSettings.Networks "bridge").IPAddress}}', "lsd-site"],
                text=True, stderr=subprocess.DEVNULL, timeout=3,
            ).strip()
            if not ip or self.client_address[0] != ip:
                return
            self.request.settimeout(15)
            self.request.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with socket.create_connection(("127.0.0.1", 18088), timeout=5) as destino:
                destino.settimeout(15)
                destino.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                inicio = ultimo_dado = time.monotonic()
                while True:
                    agora = time.monotonic()
                    restante = min(IDLE_TIMEOUT - (agora - ultimo_dado),
                                   TOTAL_TIMEOUT - (agora - inicio))
                    if restante <= 0:
                        return
                    prontos, _, _ = select.select([self.request, destino], [], [], restante)
                    if not prontos:
                        return
                    for origem in prontos:
                        dados = origem.recv(65536)
                        if not dados:
                            return
                        (destino if origem is self.request else self.request).sendall(dados)
                        ultimo_dado = time.monotonic()
        except (OSError, subprocess.SubprocessError):
            return
        finally:
            CONNECTIONS.release()


class Servidor(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Servidor(("172.17.0.1", 18089), Relay) as servidor:
        servidor.serve_forever()
