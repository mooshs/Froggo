"""First-run installer for the bundled Windows runtime. No system pip or Python."""
import hashlib
import importlib
import json
from pathlib import Path
import tempfile
from urllib.request import HTTPSHandler, HTTPRedirectHandler, build_opener
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise OSError("Unexpected package redirect")


def install_wheel(package, destination, opener):
    url = urlsplit(package["url"])
    if (url.scheme != "https" or url.netloc != "files.pythonhosted.org"
            or url.path.split("/")[-1] != package["name"]
            or not package["name"].endswith("-win_amd64.whl")):
        raise ValueError("Unexpected wheel URL")
    digest = hashlib.sha256()
    count = 0
    with tempfile.TemporaryFile(dir=destination.parent) as data:
        with opener.open(package["url"], timeout=90) as response:
            while block := response.read(1024 * 1024):
                count += len(block)
                if count > package["size"]:
                    raise ValueError("Download larger than expected")
                data.write(block)
                digest.update(block)
        if count != package["size"] or digest.hexdigest() != package["sha256"]:
            raise ValueError("Download verification failed")
        with ZipFile(data) as archive:
            archive.extractall(destination)


def setup(root=ROOT):
    runtime = root / "runtime"
    packages = runtime / "packages"
    if packages.is_dir():
        return
    manifest = json.loads((root / "wheels.json").read_text(encoding="ascii"))
    opener = build_opener(HTTPSHandler(), NoRedirect())
    print("First launch: downloading about 259 MB of Qt components from PyPI.", flush=True)
    with tempfile.TemporaryDirectory(dir=runtime) as tmp:
        stage = Path(tmp) / "packages"
        stage.mkdir()
        for i, package in enumerate(manifest, 1):
            print(f"[{i}/{len(manifest)}] {package['name']}", flush=True)
            install_wheel(package, stage, opener)
        stage.rename(packages)
        importlib.invalidate_caches()


if __name__ == "__main__":
    try:
        setup()
        import froggo
    except Exception as error:
        print(f"Froggo setup failed: {error}")
        raise SystemExit(1)
