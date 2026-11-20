"""
Generate self-signed SSL/TLS certificates for localhost development.
Creates cert.pem and key.pem with localhost, 127.0.0.1, and ::1 SANs.
"""

import os
import datetime
import ipaddress
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives import serialization

def generate_certificates(output_dirs=None):
    if output_dirs is None:
        base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
        output_dirs = [
            os.path.join(base_dir, "certs"),
            os.path.join(base_dir, "frontend", "certs"),
            os.path.join(base_dir, "backend", "certs"),
        ]

    # Generate RSA private key
    private_key = rsa.generate_private_key(
        public_exponent=65537,
        key_size=2048,
    )

    subject = issuer = x509.Name([
        x509.NameAttribute(NameOID.COUNTRY_NAME, "US"),
        x509.NameAttribute(NameOID.STATE_OR_PROVINCE_NAME, "Development"),
        x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Math Web Axiom"),
        x509.NameAttribute(NameOID.COMMON_NAME, "localhost"),
    ])

    san = x509.SubjectAlternativeName([
        x509.DNSName("localhost"),
        x509.DNSName("*.localhost"),
        x509.IPAddress(ipaddress.IPv4Address("127.0.0.1")),
        x509.IPAddress(ipaddress.IPv4Address("0.0.0.0")),
        x509.IPAddress(ipaddress.IPv6Address("::1")),
    ])

    basic_constraints = x509.BasicConstraints(ca=False, path_length=None)
    key_usage = x509.KeyUsage(
        digital_signature=True,
        content_commitment=False,
        key_encipherment=True,
        data_encipherment=False,
        key_agreement=False,
        key_cert_sign=False,
        crl_sign=False,
        encipher_only=False,
        decipher_only=False,
    )
    extended_key_usage = x509.ExtendedKeyUsage([
        ExtendedKeyUsageOID.SERVER_AUTH,
        ExtendedKeyUsageOID.CLIENT_AUTH,
    ])

    now = datetime.datetime.now(datetime.timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(private_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650)) # 10 years validity
        .add_extension(san, critical=False)
        .add_extension(basic_constraints, critical=True)
        .add_extension(key_usage, critical=True)
        .add_extension(extended_key_usage, critical=False)
        .sign(private_key, hashes.SHA256())
    )

    key_bytes = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.TraditionalOpenSSL,
        encryption_algorithm=serialization.NoEncryption(),
    )

    cert_bytes = cert.public_bytes(serialization.Encoding.PEM)

    for directory in output_dirs:
        os.makedirs(directory, exist_ok=True)
        cert_file = os.path.join(directory, "cert.pem")
        key_file = os.path.join(directory, "key.pem")
        
        with open(cert_file, "wb") as f:
            f.write(cert_bytes)
        with open(key_file, "wb") as f:
            f.write(key_bytes)
        print(f"Generated SSL certificates in: {directory}")

    return cert_bytes, key_bytes

if __name__ == "__main__":
    generate_certificates()

