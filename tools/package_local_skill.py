"""Build the portable GrowX skill ZIP from the same runtime used by the local demo."""
import argparse
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / "examples/localhost"
RUNTIME_FILES = (
    "social.py", "workspace.py", "site/studio.css", "site/studio.js", "start.py", "app.py", "blueprint.py", "build_site.py", "storefront.py", "rc_server.py",
    "requirements.txt", "fixture.json", "inquiry-form.html", "site/styles.css",
    "site/inquiry.js", "site/admin.js", "site/admin/index.html", "site/robots.txt",
)
SCHEMA = "shared/contracts/v0.1.schema.json"


def build_package(output):
    files = {
        "SKILL.md": ROOT / "skill/SKILL.md",
        "references/storefront.md": ROOT / "skill/references/storefront.md",
        "references/intake.md": ROOT / "skill/references/intake.md",
        SCHEMA: ROOT / SCHEMA,
    }
    for name in RUNTIME_FILES:
        files["scripts/localhost/" + name] = RUNTIME / name
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w") as archive:
        for name, source in sorted(files.items()):
            member = ZipInfo("growx-local-site/" + name)
            member.external_attr = 0o100644 << 16
            archive.writestr(member, source.read_bytes(), compress_type=ZIP_DEFLATED)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(build_package(parser.parse_args().output))
