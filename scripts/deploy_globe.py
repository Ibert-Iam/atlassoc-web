#!/usr/bin/env python3
"""Publish the AtlasSOC globe preview (web/AtlasSOC/globe/) to ibert.se over FTPS (Loopia).

    python3 -I scripts/deploy_globe.py publish --dry-run   # show what would be uploaded
    python3 -I scripts/deploy_globe.py publish             # back up an existing folder, upload, read back

Only the three files in PUBLISH are sent, only into /ibert.se/public_html/AtlasSOC/globe/. Nothing else on the
host is read, changed or deleted (a failed .uploading temporary file of ours is removed). The password is read from
macOS Keychain inside this process and never printed or stored. Each file goes up as <name>.uploading, is renamed,
then read back and compared by SHA-256. Build first: sh scripts/build-globe.sh
"""
import ftplib, hashlib, io, os, ssl, subprocess, sys, time

HOST = "ftpcluster.loopia.se"
USER = "IbertLoopiaFtp"
KEYCHAIN_SERVICE = "IbertConsulting.CL.LoopiaFTPS"
REMOTE = "/ibert.se/public_html/AtlasSOC/globe"
LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "AtlasSOC", "globe")
PUBLISH = ["atlassoc-globe.wasm", "globe.js", "index.html"]  # index.html last so its assets exist first
BACKUPS = os.path.expanduser("~/Documents/Ibert.se-live-backups")


def sha(b): return hashlib.sha256(b).hexdigest()


def connect():
    pw = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-a", USER, "-w"],
                        capture_output=True, text=True)
    if pw.returncode != 0:
        sys.exit("Could not read the password from Keychain.")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2  # TLS 1.3 leaves 0-byte files at Loopia
    ctx.load_default_certs()
    f = ftplib.FTP_TLS(context=ctx)
    f.connect(HOST, 21, timeout=30)
    f.login(USER, pw.stdout.strip())
    f.prot_p()
    f.set_pasv(True)
    return f


def fetch(f, path):
    buf = io.BytesIO()
    try:
        f.retrbinary("RETR " + path, buf.write)
    except ftplib.error_perm:
        return None
    return buf.getvalue()


def backup_existing(f):
    """Saves the files already in the globe folder (none on the first publish)."""
    try:
        names = [n for n, facts in f.mlsd(REMOTE) if facts.get("type") == "file"]
    except ftplib.error_perm:
        print("No live globe folder yet: nothing to back up.")
        return
    dest = os.path.join(BACKUPS, time.strftime("%Y%m%d-%H%M%S") + "-globe")
    os.makedirs(dest, exist_ok=True)
    for n in names:
        data = fetch(f, REMOTE + "/" + n)
        if data is None:
            sys.exit(f"Backup failed for {n}; nothing uploaded.")
        open(os.path.join(dest, n), "wb").write(data)
    print(f"Backup: {len(names)} files in {dest}")


def main():
    args = sys.argv[1:]
    if not args or args[0] != "publish":
        sys.exit(__doc__)
    jobs = [(n, open(os.path.join(LOCAL, n), "rb").read()) for n in PUBLISH]
    for n, d in jobs:
        print(f"{n} -> {REMOTE}/{n} ({len(d)} bytes, sha256 {sha(d)[:12]})")
    if "--dry-run" in args:
        return
    f = connect()
    backup_existing(f)
    try:
        f.mkd(REMOTE)
    except ftplib.error_perm:
        pass  # exists
    for n, d in jobs:
        remote = REMOTE + "/" + n
        try:
            f.storbinary("STOR " + remote + ".uploading", io.BytesIO(d))
            f.rename(remote + ".uploading", remote)
        except ftplib.all_errors:
            try:
                f.delete(remote + ".uploading")
            except ftplib.all_errors:
                pass
            sys.exit(f"Upload of {n} failed.")
        ok = sha(fetch(f, remote) or b"") == sha(d)
        print(f"  {n}: read back equal = {ok}")
        if not ok:
            sys.exit("Read-back differs.")
    f.quit()


if __name__ == "__main__":
    main()
