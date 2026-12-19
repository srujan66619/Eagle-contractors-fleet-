"""Recover pinned offline dependencies without contacting a package index."""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, BadZipFile

root = Path(__file__).resolve().parent


def restore():
    wheels = root / "office-wheels"
    wheels.mkdir(exist_ok=True)
    archives = [root / "client-base.zip", root / "downloads" / "Eagle-Suite-v12.zip"]
    for line in (root / "requirements-office.txt").read_text().splitlines():
        package, digest = line.split(" --hash=sha256:")
        tag = "py2.py3" if package.startswith("tzdata==") else "py3"
        name = package.lower().replace("==", "-") + f"-{tag}-none-any.whl"
        target = wheels / name
        if target.exists() and sha256(target.read_bytes()).hexdigest() == digest:
            continue
        for path in archives:
            if not path.is_file():
                continue
            try:
                with ZipFile(path) as archive:
                    data = archive.read("office-wheels/" + name)
            except (BadZipFile, KeyError):
                continue
            if sha256(data).hexdigest() == digest:
                target.write_bytes(data)
                print("Restored", name)
                break
        else:
            raise SystemExit(
                f"Missing or damaged offline package: {name}\n"
                "Use Extract All on the full Windows ZIP in a new folder. "
                "If you downloaded source, look inside downloads for Eagle-Suite-v12.zip."
            )


if __name__ == "__main__":
    try:
        restore()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Cannot prepare offline packages in {root}: {error}") from None
