"""Guard the release wheel URLs used by the README install commands."""

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_readme_install_wheels_match_the_package_version():
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version = metadata["project"]["version"]
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    wheels = re.findall(
        r"https://github\.com/NJ-Burrito/Profile-Wrap/releases/download/v([^/\s]+)/"
        r"profile_wrap-([^-\s]+)-py3-none-any\.whl",
        readme,
    )

    assert wheels, "README is missing its Profile-Wrap release wheel URL"
    assert all(tag == version and wheel == version for tag, wheel in wheels), (
        f"Update the README install URL tags and wheel filenames to {version}: {wheels}"
    )
