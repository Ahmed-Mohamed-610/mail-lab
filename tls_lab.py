"""Generate ephemeral localhost certificates. No keys or CA leaves this process."""
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from pathlib import Path
from tempfile import TemporaryDirectory
import ssl

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


def localhost_context(hosts, client_context):
    now = datetime.now(timezone.utc)
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    ca = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "MailLab ephemeral CA")])
    ca_cert = (x509.CertificateBuilder().subject_name(ca).issuer_name(ca)
               .public_key(key.public_key()).serial_number(x509.random_serial_number())
               .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=1))
               .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
               .sign(key, hashes.SHA256()))
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "Mail Lab local server")])
    server_cert = (x509.CertificateBuilder().subject_name(server).issuer_name(ca)
                   .public_key(server_key.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(now-timedelta(minutes=1)).not_valid_after(now+timedelta(days=1))
                   .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                   .add_extension(x509.SubjectAlternativeName([x509.IPAddress(ip_address(h)) for h in hosts]), critical=False)
                   .sign(key, hashes.SHA256()))
    client_context.load_verify_locations(cadata=ca_cert.public_bytes(serialization.Encoding.PEM).decode())
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    with TemporaryDirectory(prefix="mail-lab-") as d:
        cert = Path(d, "cert.pem")
        private = Path(d, "key.pem")
        cert.write_bytes(server_cert.public_bytes(serialization.Encoding.PEM))
        private.write_bytes(server_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
        private.chmod(0o600)
        tls.load_cert_chain(cert, private)
    return tls
