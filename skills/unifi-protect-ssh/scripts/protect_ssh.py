#!/usr/bin/env python3
"""Turn SSH on and off for UniFi Protect devices through the console's Protect API.

  protect_ssh.py list                 every Protect device with its isSshEnabled flag, plus the NVR flag
  protect_ssh.py enable  TARGET       record the prior flags, then turn SSH on (NVR flag first if needed)
  protect_ssh.py restore TARGET|all   put back the flags recorded by `enable`, read back, forget them

TARGET matches a device id, MAC (any separators, any case), IP, or name (case-insensitive, exact
then substring; ambiguous matches are refused).

Connection: UNIFI_HOST, UNIFI_USER, UNIFI_PASS from the environment or ~/.config/secrets.env.
UNIFI_USER must be a LOCAL console admin (SSO accounts with 2FA cannot log in here).
The session is cached in ~/.cache/unifi-protect-ssh/session.json because UniFi OS rate-limits
logins hard (HTTP 429, and the lockout grows if you keep retrying). --session-file PATH reuses an
existing {"csrf": ..., "cookies": {...}} cache from other tooling instead.

Stdlib only: `uv run --no-project python protect_ssh.py ...` works with no install.
"""
import argparse
import http.cookiejar
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.request
from pathlib import Path

CACHE_DIR = Path.home() / ".cache" / "unifi-protect-ssh"
STATE = CACHE_DIR / "state.json"
NVR_KEY = "__nvr__"


def load_env():
    env = {}
    secrets = Path.home() / ".config" / "secrets.env"
    if secrets.exists():
        for line in secrets.read_text().splitlines():
            m = re.match(r"\s*(?:export\s+)?([A-Z0-9_]+)\s*=\s*(.*)\s*$", line)
            if m:
                env[m.group(1)] = m.group(2).strip().strip("'\"")
    for k in ("UNIFI_HOST", "UNIFI_USER", "UNIFI_PASS"):
        if os.environ.get(k):
            env[k] = os.environ[k]
    return env


class Console:
    def __init__(self, host, user, password, session_file):
        self.base = "https://" + host
        self.session_file = Path(session_file)
        self.jar = http.cookiejar.CookieJar()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # consoles ship a self-signed cert
        self.op = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(self.jar), urllib.request.HTTPSHandler(context=ctx))
        self.csrf = None
        if not self._load_session():
            if not (user and password):
                sys.exit("no cached session and UNIFI_USER/UNIFI_PASS not set")
            self._login(user, password)

    def _req(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if self.csrf:
            req.add_header("x-csrf-token", self.csrf)
        try:
            with self.op.open(req, timeout=30) as r:
                self._take_csrf(r.headers)
                raw = r.read()
                return r.status, (json.loads(raw) if raw else None)
        except urllib.error.HTTPError as e:
            self._take_csrf(e.headers)
            return e.code, e.read()[:300].decode(errors="replace")

    def _take_csrf(self, headers):
        tok = headers.get("x-updated-csrf-token") or headers.get("x-csrf-token")
        if tok:
            self.csrf = tok

    def _cookie(self, name, value):
        host = self.base.split("://", 1)[1]
        self.jar.set_cookie(http.cookiejar.Cookie(
            0, name, value, None, False, host, False, False, "/", True,
            True, None, False, None, None, {}))

    def _load_session(self):
        if not self.session_file.exists():
            return False
        try:
            c = json.loads(self.session_file.read_text())
        except ValueError:
            return False
        self.csrf = c.get("csrf")
        for k, v in (c.get("cookies") or {}).items():
            self._cookie(k, v)
        status, _ = self._req("GET", "/proxy/protect/api/nvr")
        return status == 200

    def _login(self, user, password):
        status, body = self._req("POST", "/api/auth/login",
                                 {"username": user, "password": password, "rememberMe": True})
        if status == 429:
            sys.exit("login rate-limited (429). Wait it out; do NOT retry in a loop, the lockout grows.")
        if status != 200:
            sys.exit("login failed: HTTP %s %s" % (status, body))
        self.session_file.parent.mkdir(parents=True, exist_ok=True)
        self.session_file.write_text(json.dumps(
            {"csrf": self.csrf, "cookies": {c.name: c.value for c in self.jar}}))
        self.session_file.chmod(0o600)

    def get(self, path):
        status, body = self._req("GET", path)
        if status != 200:
            sys.exit("GET %s -> HTTP %s %s" % (path, status, body))
        return body

    def patch(self, path, body):
        status, out = self._req("PATCH", path, body)
        if status != 200:
            sys.exit("PATCH %s -> HTTP %s %s" % (path, status, out))
        return out


def devices(bootstrap):
    """Every adoptable device in the bootstrap that carries an isSshEnabled flag."""
    out = []
    for coll, items in bootstrap.items():
        if not isinstance(items, list):
            continue
        for d in items:
            if isinstance(d, dict) and "isSshEnabled" in d and "id" in d:
                out.append({"coll": coll, "id": d["id"], "name": d.get("name") or "",
                            "type": d.get("type") or d.get("modelKey") or "", "host": d.get("host") or "",
                            "mac": d.get("mac") or "", "state": d.get("state") or "",
                            "ssh": d["isSshEnabled"]})
    return out


def find(devs, target):
    t = target.strip().lower()
    tmac = re.sub(r"[^0-9a-f]", "", t)
    exact = [d for d in devs if t in (d["id"].lower(), d["host"].lower(), d["name"].lower())
             or (len(tmac) == 12 and tmac == d["mac"].lower().replace(":", ""))]
    hits = exact or [d for d in devs if t in d["name"].lower()]
    if not hits:
        sys.exit("no Protect device matches %r (run `list`)" % target)
    if len(hits) > 1:
        sys.exit("%r is ambiguous: %s" % (target, ", ".join("%s (%s)" % (d["name"], d["id"]) for d in hits)))
    return hits[0]


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(st):
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    if st:
        STATE.write_text(json.dumps(st, indent=1))
    elif STATE.exists():
        STATE.unlink()


def cmd_list(c, _args):
    nvr = c.get("/proxy/protect/api/nvr")
    print("NVR %-24s isSshEnabled=%s" % (nvr.get("name") or "", nvr.get("isSshEnabled")))
    for d in sorted(devices(c.get("/proxy/protect/api/bootstrap")), key=lambda d: (d["coll"], d["name"])):
        print("%-9s %-24s %-20s %-15s %-12s %-12s ssh=%s  id=%s" % (
            d["coll"], d["name"], d["type"], d["host"], d["mac"], d["state"], d["ssh"], d["id"]))
    st = load_state()
    if st:
        print("\nrecorded by enable, awaiting restore: %s" % ", ".join(v["label"] for v in st.values()))


def cmd_enable(c, args):
    d = find(devices(c.get("/proxy/protect/api/bootstrap")), args.target)
    nvr = c.get("/proxy/protect/api/nvr")
    st = load_state()
    # Record only the FIRST prior value, so enabling twice cannot overwrite the real original.
    st.setdefault(NVR_KEY, {"path": "/proxy/protect/api/nvr", "prior": nvr.get("isSshEnabled"), "label": "NVR"})
    st.setdefault(d["id"], {"path": "/proxy/protect/api/%s/%s" % (d["coll"], d["id"]),
                            "prior": d["ssh"], "label": d["name"] or d["id"]})
    save_state(st)
    if not nvr.get("isSshEnabled"):
        print("NVR:", c.patch("/proxy/protect/api/nvr", {"isSshEnabled": True}).get("isSshEnabled"))
    out = c.patch(st[d["id"]]["path"], {"isSshEnabled": True})
    print("%s (%s, %s): isSshEnabled=%s" % (d["name"], d["type"], d["host"], out.get("isSshEnabled")))
    print("ssh ubnt@%s   password: the Protect Recovery Code (Protect > Settings > Other Configurations)"
          % (d["host"] or "<device-ip>"))


def cmd_restore(c, args):
    st = load_state()
    if not st:
        sys.exit("nothing recorded; enable was not run through this script (or was already restored)")
    if args.target == "all":
        keys = list(st)
    else:
        d = find(devices(c.get("/proxy/protect/api/bootstrap")), args.target)
        if d["id"] not in st:
            sys.exit("%s was not recorded by enable" % d["name"])
        keys = [d["id"]]
        # Restore the NVR flag only once no device recorded with it remains.
        if NVR_KEY in st and not [k for k in st if k not in (NVR_KEY, d["id"])]:
            keys.append(NVR_KEY)
    for k in [k for k in keys if k != NVR_KEY] + [k for k in keys if k == NVR_KEY]:
        rec = st[k]
        c.patch(rec["path"], {"isSshEnabled": rec["prior"]})
        now = c.get(rec["path"]).get("isSshEnabled")
        print("%s: isSshEnabled=%s (prior %s) %s" % (rec["label"], now, rec["prior"],
                                                      "ok" if now == rec["prior"] else "MISMATCH"))
        if now == rec["prior"]:
            del st[k]
    save_state(st)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--session-file", default=str(CACHE_DIR / "session.json"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    for name in ("enable", "restore"):
        sub.add_parser(name).add_argument("target")
    args = ap.parse_args()
    env = load_env()
    if not env.get("UNIFI_HOST"):
        sys.exit("UNIFI_HOST not set (console IP, e.g. the gateway)")
    c = Console(env["UNIFI_HOST"], env.get("UNIFI_USER"), env.get("UNIFI_PASS"), args.session_file)
    {"list": cmd_list, "enable": cmd_enable, "restore": cmd_restore}[args.cmd](c, args)


if __name__ == "__main__":
    main()
