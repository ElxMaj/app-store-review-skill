"""Release gate for ClaudePluginHub. Read only, including during post-sync polling."""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from html.parser import HTMLParser

REPO = "ElxMaj/app-store-review-skill"
NAME = "app-store-review"
SLUG = "elxmaj-app-store-review"
HUB = "https://www.claudepluginhub.com"
PAGE = f"{HUB}/plugins/{SLUG}"
CATALOG = f"{HUB}/marketplaces/themed/{SLUG}-skill/marketplace.json"


def get(url):
    return subprocess.check_output(
        ["curl", "--fail", "--silent", "--show-error", "--retry", "2",
         "--max-time", "25", "--proto", "=https", url], timeout=85, text=True
    )


def github(path):
    return json.loads(subprocess.check_output(
        ["gh", "api", f"repos/{REPO}/{path}",
         "-H", "Accept: application/vnd.github.raw+json"],
        text=True, timeout=30
    ))


def version(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", value):
        raise ValueError("Expected a stable three-part version")
    return tuple(map(int, value.split(".")))


def catalog_version(catalog):
    matches = [p for p in catalog["plugins"] if p["name"] == SLUG]
    if len(matches) != 1:
        raise ValueError("Missing or ambiguous ClaudePluginHub entry")
    plugin = matches[0]
    source = plugin["source"]
    if source["source"] != "github" or source["repo"].lower() != REPO.lower():
        raise ValueError("Unexpected marketplace repository")
    version(plugin["version"])
    return plugin["version"]


class SoftwareVersion(HTMLParser):
    def __init__(self):
        super().__init__()
        self.in_json = False
        self.found = set()

    def handle_starttag(self, tag, attrs):
        self.in_json = tag == "script" and dict(attrs).get("type") == "application/ld+json"

    def handle_endtag(self, tag):
        if tag == "script":
            self.in_json = False

    def handle_data(self, data):
        if not self.in_json:
            return
        try:
            self.walk(json.loads(data))
        except json.JSONDecodeError:
            pass

    def walk(self, obj):
        if isinstance(obj, dict):
            if str(obj.get("url", "")).rstrip("/") == PAGE and obj.get("softwareVersion"):
                self.found.add(obj["softwareVersion"])
            for item in obj.values():
                self.walk(item)
        elif isinstance(obj, list):
            for item in obj:
                self.walk(item)


def public_version(html):
    parser = SoftwareVersion()
    parser.feed(html)
    if len(parser.found) != 1:
        raise ValueError("Missing or ambiguous public listing metadata")
    result = parser.found.pop()
    version(result)
    return result


def decide(tag, tagged, main, catalog, public):
    target = tag.removeprefix("v")
    wanted = version(target)
    if any(p["name"] != NAME or p["version"] != target for p in (tagged, main)):
        raise ValueError("Release tag, tagged plugin and main must agree")
    if max(version(catalog), version(public)) > wanted:
        raise ValueError("ClaudePluginHub is ahead of the release")
    if catalog == public == target:
        return "verified"
    if target in (catalog, public):
        return "propagating"
    return "stale"


def check():
    release = github("releases/latest")
    if release["draft"] or release["prerelease"] or type(release["id"]) is not int:
        raise ValueError("Expected a published stable release")
    tag = release["tag_name"]
    version(tag.removeprefix("v"))
    path = "contents/.claude-plugin/plugin.json?ref="
    tagged = github(path + tag)
    main = github(path + "main")
    catalog = catalog_version(json.loads(get(CATALOG)))
    public = public_version(get(PAGE))
    if public != catalog or public != main["version"]:
        # A CDN edge can predate the latest import.
        public = public_version(get(f"{PAGE}?release={release['id']}"))
    action = decide(tag, tagged, main, catalog, public)
    print(f"Release {tag}, marketplace {catalog}, listing {public}: {action}", flush=True)
    return release, action


def import_action(action, resync_current):
    if action == "verified" and resync_current:
        return "refresh"
    return action


def guard(release, action, probe):
    if probe or action == "verified":
        return
    age = datetime.now(timezone.utc) - datetime.fromisoformat(release["published_at"].replace("Z", "+00:00"))
    if action == "propagating":
        raise ValueError("One public version is pending. No duplicate request.")
    if age.days >= 7:
        raise ValueError("Release over a week old. Inspect the owner page before a manual re-sync.")
    marker = f"claudepluginhub-{release['id']}"
    if github(f"actions/artifacts?name={marker}")["total_count"]:
        raise ValueError("An owner run was already attempted. Check the original run and listing.")


def run(args):
    release, action = check()
    if args.wait:
        for _ in range(8):
            if action == "verified":
                return
            time.sleep(20)
            current, action = check()
            if current["id"] != release["id"]:
                raise ValueError("Latest release changed during verification")
        if action != "verified":
            raise ValueError("Public verification pending. Scheduled checks will continue.")
        return
    action = import_action(action, os.getenv("RESYNC_CURRENT") == "true" and not args.probe)
    guard(release, action, args.probe)
    if os.getenv("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            print(f"release_id={release['id']}", file=out)
            print(f"action={action}", file=out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--probe", action="store_true")
    parser.add_argument("--wait", action="store_true")
    try:
        run(parser.parse_args())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
        sys.exit(f"Could not verify release state. {err}")
