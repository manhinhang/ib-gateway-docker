"""Fetch the latest IBC release info from GitHub and write IBC_VER /
IBC_ASSET_URL to .env.

This script is meant to be invoked once per detection run. The .env file is
consumed by .github/workflows/detect-new-ver.yml.
"""
import os
import sys

import requests

GITHUB_RELEASES_URL = "https://api.github.com/repos/IbcAlpha/IBC/releases"
HTTP_TIMEOUT_SECONDS = 10


def main() -> int:
    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    response = requests.get(
        GITHUB_RELEASES_URL, headers=headers, timeout=HTTP_TIMEOUT_SECONDS
    )
    response.raise_for_status()
    releases = response.json()
    if not releases:
        print("No releases returned from GitHub", file=sys.stderr)
        return 1

    latest = None
    asset_url = None
    for release in releases:
        if release.get("draft") or release.get("prerelease"):
            continue
        candidate_url = next(
            (
                asset["browser_download_url"]
                for asset in release.get("assets", [])
                if asset["name"].startswith("IBCLinux")
            ),
            None,
        )
        if candidate_url is not None:
            latest = release
            asset_url = candidate_url
            break

    if latest is None or asset_url is None:
        print("No release with IBCLinux asset found on GitHub", file=sys.stderr)
        return 1

    ver = latest["name"]

    # Truncate so re-runs don't accumulate duplicate entries.
    with open(".env", "w") as fp:
        fp.write(f"IBC_VER={ver}\n")
        fp.write(f"IBC_ASSET_URL={asset_url}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
