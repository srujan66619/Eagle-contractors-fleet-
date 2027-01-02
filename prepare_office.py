"""Recover pinned offline dependencies without contacting a package index."""
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, BadZipFile

root = Path(__file__).resolve().parent


def restore():
    wheels = root / "office-wheels"
    wheels.mkdir(exist_ok=True)
    archives = [root / "client-base.zip", root / "downloads" / "Eagle-Suite-v25.1.zip"]
    for line in (root / "requirements-office.txt").read_text().splitlines():
        package, *digests = line.split(" --hash=sha256:")
        if package.startswith("pillow=="):
            if sys.version_info[:2] != (3, 12) or sys.maxsize <= 2**32:
                raise SystemExit("Use the 64-bit Python 3.12 installer and extract the ZIP to a new folder.")
            tag = ("win_amd64" if sys.platform=="win32" else "manylinux_2_27_x86_64.manylinux_2_28_x86_64")
            suffix = "cp312-cp312-" + tag
        else:
            suffix = "py2.py3-none-any" if package.startswith("tzdata==") else "py3-none-any"
        name = package.lower().replace("==", "-") + f"-{suffix}.whl"
        target = wheels / name
        if target.exists() and sha256(target.read_bytes()).hexdigest() in digests:
            continue
        for path in archives:
            if not path.is_file():
                continue
            try:
                with ZipFile(path) as archive:
                    data = archive.read("office-wheels/" + name)
            except (BadZipFile, KeyError):
                continue
            if sha256(data).hexdigest() in digests:
                target.write_bytes(data)
                print("Restored", name)
                break
        else:
            raise SystemExit(
                f"Missing or damaged offline package: {name}\n"
                "Use Extract All on the full Windows ZIP in a new folder. "
                "If you downloaded source, look inside downloads for Eagle-Suite-v25.1.zip."
            )


if __name__ == "__main__":
    try:
        restore()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Cannot prepare offline packages in {root}: {error}") from None
