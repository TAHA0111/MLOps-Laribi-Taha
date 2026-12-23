"""Cree la cle locale et le certificat de laboratoire au premier lancement."""

import secrets
from pathlib import Path

import trustme
from dotenv import dotenv_values

RACINE = Path(__file__).resolve().parent


def preparer():
    env = RACINE / ".env"
    if not env.exists():
        with env.open("x", encoding="ascii") as fichier:
            fichier.write("API_KEY=" + secrets.token_urlsafe(32) + "\n")
    certs = RACINE / "certs"
    certs.mkdir(exist_ok=True)
    client, serveur, privee = (certs / nom for nom in ("client.pem", "server.pem", "server.key"))
    if not all(p.is_file() for p in (client, serveur, privee)):
        autorite = trustme.CA()
        certificat = autorite.issue_cert("localhost", "127.0.0.1", "::1")
        autorite.cert_pem.write_to_path(client)
        certificat.cert_chain_pems[0].write_to_path(serveur)
        certificat.private_key_pem.write_to_path(privee)
    return dotenv_values(env)["API_KEY"]


if __name__ == "__main__":
    preparer()
    print(".env et certs sont prets.")
