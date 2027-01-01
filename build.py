"""Build a local Blender add-on using two user-supplied archives."""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

SOURCE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blender", required=True, type=Path)
    parser.add_argument("--tacz", required=True, type=Path)
    parser.add_argument("--mcs2", required=True, type=Path)
    parser.add_argument("--test", action="store_true")
    args = parser.parse_args()
    blender = args.blender.resolve(strict=True)
    inputs = json.loads((SOURCE / "inputs.json").read_text(encoding="utf-8"))
    output = SOURCE / "dist"
    output.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="workshop-", dir=output) as tmp:
        work = Path(tmp)
        for name in ("bake.py", "localize.py", "pack.py", "test.py"):
            shutil.copyfile(SOURCE / name, work / name)
        for name in ("rigs", "tacz_workshop"):
            shutil.copytree(SOURCE / name, work / name,
                            ignore=shutil.ignore_patterns("assets", "__pycache__", "*.blend*"))
        (work / "tacz_workshop" / "assets").mkdir()
        with ZipFile(args.tacz) as tacz, ZipFile(args.mcs2) as mcs2:
            for rel, (archive, member) in inputs.items():
                file = (work / "rigs" / rel).resolve()
                if not file.is_relative_to(work / "rigs") or file.suffix not in {".png", ".json"}:
                    raise ValueError(rel)
                file.write_bytes((tacz, mcs2)[archive].read(member))

        def run(script):
            subprocess.run([str(blender), "-b", "--factory-startup", "--disable-autoexec",
                            "--python-exit-code", "1", "--python", str(script)], cwd=work, check=True)

        for script in sorted((work / "rigs").glob("*/source/build.py")):
            run(script)
        run(work / "bake.py")
        run(work / "localize.py")
        if args.test:
            run(work / "test.py")
        subprocess.run([sys.executable, "pack.py"], cwd=work, check=True)
        package, = work.glob("*.zip")
        package.replace(output / package.name)
        print(output / package.name)


if __name__ == "__main__":
    main()
