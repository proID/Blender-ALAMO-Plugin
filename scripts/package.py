"""Build the installable ZIP from the add-on source and license only."""
import ast
import hashlib
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "io_alamo_tools"


def main():
    source = ast.parse((PACKAGE / "__init__.py").read_text(encoding="utf-8"))
    metadata = next(node for node in source.body if isinstance(node, ast.Assign)
                    and getattr(node.targets[0], "id", None) == "bl_info")
    version = ".".join(map(str, ast.literal_eval(metadata.value)["version"]))
    archive = ROOT / "dist" / f"Blender-ALAMO-Plugin-{version}.zip"
    archive.parent.mkdir(exist_ok=True)
    with ZipFile(archive, "w") as package:
        for path in [*sorted(PACKAGE.glob("*.py")), ROOT / "LICENSE"]:
            data = path.read_text(encoding="utf-8").encode("utf-8")
            if path.suffix == ".py":
                compile(data, path.name, "exec")
            # Normalize line endings, timestamps and permissions for reproducible builds.
            info = ZipInfo(f"{PACKAGE.name}/{path.name}")
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    print(archive)
    print("SHA256", hashlib.sha256(archive.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
