"""Acesso somente do contêiner do portal ao túnel em loopback."""
import select
import socket
import socketserver
import subprocess


class Relay(socketserver.BaseRequestHandler):
    def handle(self):
        try:
            ip = subprocess.check_output(
                ["/usr/bin/docker", "inspect", "-f",
                 '{{(index .NetworkSettings.Networks "bridge").IPAddress}}', "lsd-site"],
                text=True, stderr=subprocess.DEVNULL, timeout=3,
            ).strip()
            if not ip or self.client_address[0] != ip:
                return
            self.request.settimeout(8)
            with socket.create_connection(("127.0.0.1", 18088), timeout=5) as destino:
                destino.settimeout(8)
                while True:
                    prontos, _, _ = select.select([self.request, destino], [], [], 75)
                    if not prontos:
                        return
                    for origem in prontos:
                        dados = origem.recv(65536)
                        if not dados:
                            return
                        (destino if origem is self.request else self.request).sendall(dados)
        except (OSError, subprocess.SubprocessError):
            return


class Servidor(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


if __name__ == "__main__":
    with Servidor(("172.17.0.1", 18089), Relay) as servidor:
        servidor.serve_forever()
