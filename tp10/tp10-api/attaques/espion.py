"""Relais TCP local qui affiche uniquement les octets du client."""

import argparse
import socket
from socketserver import BaseRequestHandler, ThreadingTCPServer
from threading import Thread


class Relais(ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, ecoute, cible):
        self.cible = cible
        super().__init__(("127.0.0.1", ecoute), Espion)


def transmettre(source, destination, afficher=False):
    try:
        while data := source.recv(65536):
            if afficher:
                print(f"--- client -> serveur : {len(data)} octets ---", flush=True)
                if all(32 <= b < 127 or b in (9, 10, 13) for b in data):
                    print(data[:800].decode("ascii").replace("\r", ""), flush=True)
                else:
                    print(data[:24].hex(" ") + " ...", flush=True)
            destination.sendall(data)
    except OSError:
        pass
    finally:
        try:
            destination.shutdown(socket.SHUT_WR)
        except OSError:
            pass


class Espion(BaseRequestHandler):
    def handle(self):
        with socket.create_connection(("127.0.0.1", self.server.cible), timeout=30) as cible:
            retour = Thread(target=transmettre, args=(cible, self.request), daemon=True)
            retour.start()
            transmettre(self.request, cible, afficher=True)
            retour.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("ecoute", type=int)
    parser.add_argument("cible", type=int)
    args = parser.parse_args()
    with Relais(args.ecoute, args.cible) as relais:
        print(f"Espion en ecoute sur {args.ecoute}, relais vers {args.cible}", flush=True)
        relais.serve_forever()
