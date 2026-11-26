#!/usr/bin/env python3
"""Forced SSH command for the invest-project-eval release account."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

os.umask(0o022)
root = Path(__file__).resolve().parent
site = root / "site"
private = root / "private"
sha = os.environ.get("SSH_ORIGINAL_COMMAND", "")
if not re.fullmatch("[a-f0-9]{40}", sha):
    sys.exit("Expected the tested main commit")
raw = sys.stdin.buffer.read(65537)
if len(raw) > 65536:
    sys.exit("Deployment settings exceed the size limit")
settings = json.loads(raw)
server = settings["server"]
client = settings["client"]
if not isinstance(server.get("PROVIDER_KEY"), str) or not server["PROVIDER_KEY"].strip():
    sys.exit("Missing provider credential")
if set(server) - {"PROVIDER_KEY", "BASE_URL", "MODEL", "ALLOWED_ORIGINS"}:
    sys.exit("Unknown server setting")
if set(client) != {"provider", "baseUrl", "model", "apiKey", "label"}:
    sys.exit("Invalid browser settings")
if not all(isinstance(value, str) for value in client.values()) or server["PROVIDER_KEY"] in client.values():
    sys.exit("Invalid public settings")

with (site / ".publish.lock").open("a") as lock, tempfile.TemporaryDirectory(dir=site) as tmp:
    fcntl.flock(lock, fcntl.LOCK_EX)
    work = Path(tmp)

    def git(*args, **kwargs):
        return subprocess.run(["git", *args], cwd=work, check=True, **kwargs)

    git("init", "-q")
    git("fetch", "--quiet", "--depth=1", "https://github.com/mmvolkov/invest-project-eval.git", "refs/heads/main")
    if git("rev-parse", "FETCH_HEAD", capture_output=True, text=True).stdout.strip() != sha:
        sys.exit("main advanced since this run")
    release = work / "release"
    public = release / "public"
    api = release / "api"
    public.mkdir(parents=True)
    api.mkdir()
    archive = work / "site.tar"
    git("archive", f"--output={archive}", sha, "index.html", "src", "docs")
    subprocess.run(["tar", "-xf", archive, "-C", public], check=True)
    with (api / "ai.php").open("wb") as script:
        git("show", f"{sha}:api/ai.php", stdout=script)
    index = public / "index.html"
    html = index.read_text()
    marker = '<meta name="viewport"'
    if marker not in html:
        sys.exit("Viewport marker missing")
    index.write_text(html.replace(marker, '<meta name="robots" content="noindex, nofollow, noarchive" />\n' + marker, 1))
    (public / "src/ai/config.js").write_text("export const DEFAULT_AI_CONFIG = " + json.dumps(client) + ";\n")
    name = sha + "-" + work.name
    secret_file = private / (name + ".json")
    (api / "config.php").write_text("<?php\nreturn json_decode(file_get_contents('/run/ipe-private/" + secret_file.name + "'), true, 512, JSON_THROW_ON_ERROR);\n")
    # The setgid private directory gives PHP-FPM read access through its numeric group.
    with secret_file.open("x") as out:
        os.fchmod(out.fileno(), 0o640)
        json.dump(server, out)
    release.rename(site / "releases" / name)
    link = work / "next"
    link.symlink_to(Path("releases") / name)
    link.replace(site / "current")
    print("Published", sha)
