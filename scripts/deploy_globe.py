#!/usr/bin/env python3
"""Publish the AtlasSOC globe preview (web/AtlasSOC/globe/) to ibert.se over FTPS (Loopia).

    python3 -I scripts/deploy_globe.py publish --dry-run   # show what would be uploaded
    python3 -I scripts/deploy_globe.py publish             # back up an existing folder, upload, read back

Only the three files in PUBLISH and the compressed copies of the .wasm (.br, .gz) are sent, only into
/ibert.se/public_html/AtlasSOC/globe/. Copies already there are backed up and deleted before the new .wasm goes up,
because the host prefers them to the .wasm (web/wasm-compression.htaccess). New copies are sent only when they exist
here (scripts/compress-wasm.sh) and unpack to exactly this .wasm; without them, visitors get the plain file. Nothing
else on the host is changed or deleted (a failed .uploading temporary file of ours is removed). The account and password
are read from macOS Keychain inside this process and never printed or stored. Each file goes up as <name>.uploading,
is read back and compared by SHA-256, renamed, and read back again. Build first: sh scripts/build-globe.sh
"""
import ftplib, gzip, hashlib, io, os, re, ssl, subprocess, sys, time, zlib

HOST = "ftpcluster.loopia.se"
KEYCHAIN_SERVICE = "IbertConsulting.CL.LoopiaFTPS"
REMOTE = "/ibert.se/public_html/AtlasSOC/globe"
LOCAL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "web", "AtlasSOC", "globe")
PUBLISH = ["atlassoc-globe.wasm", "globe.js", "index.html"]  # index.html last so its assets exist first
WASM = PUBLISH[0]
COPIES = [WASM + ".br", WASM + ".gz"]
BACKUPS = os.path.expanduser("~/Documents/Ibert.se-live-backups")


def sha(b): return hashlib.sha256(b).hexdigest()


def keychain_account():
    """The account name of our Keychain item (attributes only; this call does not return the password)."""
    r = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE], capture_output=True, text=True)
    m = re.search(r'^\s*"acct"<blob>="([^"]+)"$', r.stdout, re.M)
    if r.returncode != 0 or not m:
        sys.exit("Could not read the account from Keychain.")
    return m.group(1)


def connect():
    user = keychain_account()
    pw = subprocess.run(["security", "find-generic-password", "-s", KEYCHAIN_SERVICE, "-w"],
                        capture_output=True, text=True)
    if pw.returncode != 0:
        sys.exit("Could not read the password from Keychain.")
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.maximum_version = ssl.TLSVersion.TLSv1_2  # TLS 1.3 leaves 0-byte files at Loopia
    ctx.load_default_certs()
    f = ftplib.FTP_TLS(context=ctx)
    f.connect(HOST, 21, timeout=30)
    f.login(user, pw.stdout.strip())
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


def unpack(name, data):
    """The bytes a browser would get from a compressed copy, or None if it is broken."""
    if name.endswith(".gz"):
        try:
            return gzip.decompress(data)
        except (OSError, EOFError, zlib.error):
            return None
    try:
        r = subprocess.run(["brotli", "-d", "-c"], input=data, capture_output=True)
    except FileNotFoundError:
        sys.exit("brotli is needed to check the .br copy.")
    return r.stdout if r.returncode == 0 else None


def local_copies(wasm):
    """The compressed copies next to the .wasm, each checked against it."""
    found = []
    for n in COPIES:
        path = os.path.join(LOCAL, n)
        if not os.path.exists(path):
            continue
        data = open(path, "rb").read()
        if unpack(n, data) != wasm:
            sys.exit(f"{n} is not a copy of this {WASM}. Run scripts/compress-wasm.sh; nothing uploaded.")
        found.append((n, data))
    return found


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
        if n in ("", ".", "..") or "/" in n or "\\" in n or "\0" in n:  # names come from the server
            sys.exit("Unexpected file name on the server; nothing uploaded.")
        data = fetch(f, REMOTE + "/" + n)
        if data is None:
            sys.exit(f"Backup failed for {n}; nothing uploaded.")
        open(os.path.join(dest, n), "wb").write(data)
    print(f"Backup: {len(names)} files in {dest}")


def remove_copy(f, remote):
    """Deletes a doubtful compressed copy, over a new connection if the old one is gone."""
    for again in (False, True):
        try:
            (connect() if again else f).delete(remote)
            print("  Copy deleted: visitors get the plain file.")
            return
        except (*ftplib.all_errors, SystemExit):  # connect() exits when the Keychain is locked
            pass
    print(f"  DELETE BY HAND NOW: {remote}. Visitors may get a broken program.")


def main():
    args = sys.argv[1:]
    if not args or args[0] != "publish":
        sys.exit(__doc__)
    jobs = [(n, open(os.path.join(LOCAL, n), "rb").read()) for n in PUBLISH]
    jobs += local_copies(jobs[0][1])  # last: the page is complete without them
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
    for n in COPIES:
        try:
            f.delete(REMOTE + "/" + n)
            print(f"  {n}: old copy deleted")
        except ftplib.error_perm:  # not there, or not allowed: reading it tells which
            if fetch(f, REMOTE + "/" + n) is not None:
                sys.exit(f"Could not delete the old {n}; nothing uploaded.")
    for n, d in jobs:
        remote = REMOTE + "/" + n
        try:
            f.storbinary("STOR " + remote + ".uploading", io.BytesIO(d))
            if sha(fetch(f, remote + ".uploading") or b"") != sha(d):  # never give a damaged file its real name
                raise ftplib.Error("damaged")
            f.rename(remote + ".uploading", remote)
        except ftplib.all_errors:
            try:
                f.delete(remote + ".uploading")
            except ftplib.all_errors:
                pass
            sys.exit(f"Upload of {n} failed.")
        try:
            ok = sha(fetch(f, remote) or b"") == sha(d)
        except ftplib.all_errors:
            ok = False
        print(f"  {n}: read back equal = {ok}")
        if not ok:
            if n in COPIES:  # the host would send it instead of the good .wasm
                remove_copy(f, remote)
            sys.exit("Read-back differs or failed.")
    f.quit()


if __name__ == "__main__":
    main()
