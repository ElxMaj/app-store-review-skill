import gzip
import json
import re
import struct
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import parse_qs, urlparse


ROOT = Path(__file__).resolve().parents[2]
SITE = ROOT / "site"
SITE_URL = "https://elxmaj.github.io/app-store-review-skill/"
GUIDE_PATH = "guides/will-apple-reject-ai-built-apps/"
X_CAMPAIGN = ROOT / "docs" / "launch" / "2026-09-03-x-app-review-campaign.json"
X_CAMPAIGN_DOC = ROOT / "docs" / "launch" / "2026-09-03-x-app-review-campaign.md"
X_CREATIVE_FILENAME = "x-app-review-preflight-v3.png"
X_CREATIVE_WEB_PATH = f"/app-store-review-skill/assets/{X_CREATIVE_FILENAME}"
X_CREATIVE_ALT = (
    "3D App Store Review graphic reading ‘REJECTED? Find risks first,’ with a "
    "blue checklist tile colliding with a red warning symbol among privacy and "
    "purchase icons, leading toward a green check"
)
X_CREATIVE = SITE / "assets" / X_CREATIVE_FILENAME
SOCIAL_CARD_FILENAME = "review-gate-social.png"
SOCIAL_CARD_WEB_PATH = f"/app-store-review-skill/assets/{SOCIAL_CARD_FILENAME}"
SOCIAL_CARD_ALT = "App Store Review Skill for Codex and Claude Code with an exploded drawing of an app icon"
SOCIAL_CARD = SITE / "assets" / SOCIAL_CARD_FILENAME
SOCIAL_CARD_SOURCE = ROOT / "scripts" / "assets" / "review-gate-social.html"
ILLUSTRATION = SITE / "assets" / "layers.svg"
SITE_MARK = SITE / "assets" / "review-gate-mark.svg"
HOME_CSS = SITE / "home.css"
BODY_FONT = SITE / "assets" / "fonts" / "Geist-Variable.woff2"
GEIST_LICENSE = SITE / "assets" / "fonts" / "Geist-OFL.txt"
FONT_PROVENANCE = SITE / "assets" / "fonts" / "README.md"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def json_ld_documents(html: str) -> list[dict]:
    blocks = re.findall(
        r'<script\s+type="application/ld\+json">(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    return [json.loads(block) for block in blocks]


def graph_nodes(documents: list[dict]) -> list[dict]:
    nodes: list[dict] = []
    for document in documents:
        if "@graph" in document:
            nodes.extend(document["@graph"])
        else:
            nodes.append(document)
    return nodes


def png_dimensions(path: Path) -> tuple[int, int]:
    data = path.read_bytes()[:24]
    if len(data) != 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        raise ValueError(f"{path} is not a valid PNG")
    return struct.unpack(">II", data[16:24])


def gzip_size(path: Path) -> int:
    return len(gzip.compress(path.read_bytes(), compresslevel=9, mtime=0))


class PagesSiteTests(unittest.TestCase):
    def test_landing_page_has_indexable_product_contract(self):
        landing_path = SITE / "index.html"
        self.assertTrue(landing_path.is_file(), "site/index.html is missing")
        landing = read(landing_path)

        self.assertEqual(1, len(re.findall(r"<h1(?:\s|>)", landing)))
        self.assertIn(
            "<title>App Store Review Skill for Codex and Claude Code</title>", landing,
        )
        self.assertIn(f'<link rel="canonical" href="{SITE_URL}">', landing)
        self.assertRegex(landing, r'<meta name="description" content="[^\"]{140,180}">')
        for property_name in ("og:title", "og:description", "og:url", "og:image"):
            with self.subTest(property_name=property_name):
                self.assertIn(f'<meta property="{property_name}"', landing)
        self.assertIn('<meta name="twitter:card" content="summary_large_image">', landing)
        social_image = f"{SITE_URL}assets/{SOCIAL_CARD_FILENAME}"
        self.assertIn(f'<meta property="og:image" content="{social_image}">', landing)
        self.assertIn(f'<meta name="twitter:image" content="{social_image}">', landing)
        self.assertIn(
            f'<meta name="twitter:image:alt" content="{SOCIAL_CARD_ALT}">',
            landing,
        )

        self.assertNotIn("aggregateRating", landing)
        self.assertNotIn("approval rate", landing)
        for link in ("https://github.com/ElxMaj/app-store-review-skill",
                     f"/app-store-review-skill/{GUIDE_PATH}", "/app-store-review-skill/report/",
                     "/app-store-review-skill/report/parceltrack-report.json", "#report", "#method"):
            self.assertIn(f'href="{link}"', landing)

    def test_report_excerpt_tracks_the_canonical_sample(self):
        landing = read(SITE / "index.html")
        sample = json.loads(read(ROOT / "examples/parceltrack-report.json"))
        self.assertTrue(sample["sample"])
        self.assertIn(sample["app_name"], landing)
        self.assertIn("fictional", landing)
        camera = next(item for item in sample["findings"] if item["id"] == "ASR-PERM-CAMERA")
        self.assertIn(camera["severity"].title(), landing)
        self.assertIn(camera["guideline"], landing)
        source = camera["evidence"][0]
        self.assertIn(f"{Path(source['path']).name}:{source['line']}", landing)
        self.assertIn("NSCameraUsageDescription", landing)
        for file in ("index.html", "home.css"):
            self.assertNotIn("review-gate-cinematic", read(SITE / file))
        self.assertLess(landing.index('id="install-command"'), landing.index('id="report"'))

    def test_cross_page_landing_fragments_resolve(self):
        landing = read(SITE / "index.html")
        landing_ids = set(re.findall(r'\bid="([^"]+)"', landing))
        links: list[tuple[Path, str]] = []

        for page in SITE.rglob("*.html"):
            for fragment in re.findall(
                r'href="/app-store-review-skill/#([^"]+)"', read(page)
            ):
                links.append((page, fragment))

        self.assertTrue(links, "No cross-page landing fragments were found")
        for page, fragment in links:
            with self.subTest(page=page.relative_to(SITE), fragment=fragment):
                self.assertIn(fragment, landing_ids)

    def test_validate_workflow_runs_real_landing_geometry_checks(self):
        workflow = read(ROOT / ".github" / "workflows" / "validate.yml")
        browser_test = read(ROOT / "scripts" / "tests" / "landing-layout.spec.cjs")

        package = json.loads(read(ROOT / "package.json"))

        self.assertEqual("1.55.1", package["devDependencies"]["@playwright/test"])
        self.assertIn("npm ci", workflow)
        self.assertIn("npx playwright install --with-deps chromium", workflow)
        self.assertIn("npm run test:landing-layout", workflow)
        self.assertIn(
            "landing-layout.spec.cjs",
            package["scripts"]["test:landing-layout"],
        )
        for width in (320, 390, 768, 901, 1024, 1280, 1440):
            with self.subTest(width=width):
                self.assertIn(f"width: {width}", browser_test)
        self.assertIn("document.documentElement.scrollWidth", browser_test)
        self.assertIn("callToActionInsideHero", browser_test)
        self.assertIn("callToActionOverlapsTitle", browser_test)
        self.assertIn('"Geist Sans"', browser_test)

    def test_landing_json_ld_uses_supported_source_truth(self):
        landing = read(SITE / "index.html")
        nodes = graph_nodes(json_ld_documents(landing))
        by_type = {node["@type"]: node for node in nodes}

        self.assertEqual({"WebSite", "SoftwareSourceCode"}, set(by_type))
        software = by_type["SoftwareSourceCode"]
        self.assertEqual("App Store Review Skill", software["name"])
        self.assertEqual(json.loads(read(ROOT / ".codex-plugin/plugin.json"))["version"], software["version"])
        self.assertEqual(
            "https://github.com/ElxMaj/app-store-review-skill",
            software["codeRepository"],
        )
        self.assertEqual(
            "https://github.com/ElxMaj/app-store-review-skill/blob/main/LICENSE",
            software["license"],
        )
        serialized = json.dumps(nodes)
        self.assertNotIn("aggregateRating", serialized)
        self.assertNotIn('"review"', serialized)

    def test_ai_built_app_guide_states_apple_policy_without_inventing_a_ban(self):
        guide_path = SITE / GUIDE_PATH / "index.html"
        self.assertTrue(guide_path.is_file(), f"{guide_path.relative_to(ROOT)} is missing")
        guide = read(guide_path)

        expected_url = f"{SITE_URL}{GUIDE_PATH}"
        self.assertEqual(1, len(re.findall(r"<h1(?:\s|>)", guide)))
        self.assertIn("<h1>Will Apple reject an AI-built app?</h1>", guide)
        self.assertIn(f'<link rel="canonical" href="{expected_url}">', guide)
        social_image = f"{SITE_URL}assets/{SOCIAL_CARD_FILENAME}"
        self.assertIn(f'<meta property="og:image" content="{social_image}">', guide)
        self.assertIn(f'<meta name="twitter:image" content="{social_image}">', guide)
        self.assertIn(
            f'<meta name="twitter:image:alt" content="{SOCIAL_CARD_ALT}">',
            guide,
        )
        self.assertIn("AI-generated code is not a named rejection category", guide)
        for topic in ("Guideline 4.2.6", "Guideline 4.3(a)", "Guideline 4.3(b)"):
            with self.subTest(topic=topic):
                self.assertIn(topic, guide)
        self.assertIn(
            'href="https://developer.apple.com/app-store/review/guidelines/#minimum-functionality"',
            guide,
        )
        self.assertIn(
            'href="https://developer.apple.com/app-store/review/guidelines/#spam"',
            guide,
        )
        self.assertIn("Last checked against Apple’s guidelines: September 2, 2026", guide)
        self.assertIn("does not guarantee approval", guide)
        self.assertNotIn("Not because a coding assistant wrote the source", guide)
        self.assertIn(
            '<meta property="article:modified_time" content="2026-09-04">',
            guide,
        )

        nodes = graph_nodes(json_ld_documents(guide))
        article = next(node for node in nodes if node["@type"] == "Article")
        self.assertEqual("2026-09-02", article["datePublished"])
        self.assertEqual("2026-09-04", article["dateModified"])
        self.assertEqual(expected_url, article["mainEntityOfPage"])

    def test_local_illustration_typography_and_previews(self):
        landing = read(SITE / "index.html")
        readme = read(ROOT / "README.md")
        self.assertIn('src="assets/review-banner.png"', readme)
        self.assertEqual((1200, 400), png_dimensions(ROOT / "assets/review-banner.png"))
        self.assertEqual((1200, 630), png_dimensions(SOCIAL_CARD))
        self.assertIn(SOCIAL_CARD_WEB_PATH, landing)
        self.assertLessEqual(SOCIAL_CARD.stat().st_size, 650_000)
        for asset, viewbox in [(ILLUSTRATION, "0 0 540 500"), (SITE_MARK, "0 0 64 64")]:
            self.assertEqual(viewbox, ET.parse(asset).getroot().attrib["viewBox"])
            self.assertIn("/app-store-review-skill/assets/" + asset.name, landing)
            self.assertNotRegex(read(asset), r'(?:href="https?:|<script)')
        self.assertIn("layers.svg", read(SOCIAL_CARD_SOURCE))
        self.assertIn("Geist-Variable.woff2", read(SOCIAL_CARD_SOURCE))
        self.assertIn(BODY_FONT.name, read(HOME_CSS))
        self.assertIn(BODY_FONT.name, landing)
        self.assertEqual(b"wOF2", BODY_FONT.read_bytes()[:4])
        self.assertIn("SIL OPEN FONT LICENSE Version 1.1", read(GEIST_LICENSE))
        self.assertIn("vercel/geist-font", read(FONT_PROVENANCE))

    def test_install_command_matches_readme_and_guide(self):
        command = "npx skills add ElxMaj/app-store-review-skill"
        for path in (SITE / "index.html", ROOT / "README.md", ROOT / "INSTALL.md"):
            self.assertIn(command, read(path))
        self.assertIn('href="#main"', read(SITE / "index.html"))
        self.assertIn("prefers-reduced-motion: reduce", read(SITE / "styles.css"))
        self.assertIn("forced-colors: active", read(SITE / "styles.css"))

    def test_landing_critical_resources_stay_within_budget(self):
        critical = (
            SITE / "index.html",
            SITE / "styles.css",
            SITE / "home.css",
            SITE / "site.js",
        )
        self.assertLessEqual(sum(gzip_size(path) for path in critical), 120_000)
        self.assertLessEqual((SITE / "site.js").stat().st_size, 12_000)
        self.assertLessEqual(BODY_FONT.stat().st_size + ILLUSTRATION.stat().st_size, 100_000)

    def test_crawl_and_llm_discovery_files_use_canonical_urls(self):
        robots = read(SITE / "robots.txt")
        self.assertIn("User-agent: *", robots)
        self.assertIn(f"Sitemap: {SITE_URL}sitemap.xml", robots)
        self.assertNotIn("Disallow: /", robots)

        sitemap_root = ET.fromstring(read(SITE / "sitemap.xml"))
        namespace = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
        urls = {node.text for node in sitemap_root.findall("sm:url/sm:loc", namespace)}
        self.assertEqual(
            {
                SITE_URL,
                f"{SITE_URL}{GUIDE_PATH}",
                f"{SITE_URL}report/",
            },
            urls,
        )

        llms = read(SITE / "llms.txt")
        self.assertIn("# App Store Review Skill", llms)
        self.assertIn("Pre-submission audit", llms)
        self.assertIn("Rejection recovery", llms)
        self.assertIn("Human-craft audit", llms)
        self.assertIn("https://github.com/ElxMaj/app-store-review-skill/blob/main/SKILL.md", llms)
        self.assertIn(f"{SITE_URL}{GUIDE_PATH}", llms)

    def test_pages_workflow_publishes_site_and_moves_report_below_root(self):
        workflow = read(ROOT / ".github" / "workflows" / "pages.yml")

        self.assertIn('- "site/**"', workflow)
        self.assertIn("cp -R site/. _site/", workflow)
        self.assertIn("mkdir -p _site/report", workflow)
        self.assertIn("cp examples/parceltrack-report.html _site/report/index.html", workflow)
        self.assertIn(
            "cp examples/parceltrack-report.json _site/report/parceltrack-report.json",
            workflow,
        )
        self.assertIn(
            "cp examples/parceltrack-report.json _site/parceltrack-report.json",
            workflow,
        )
        self.assertIn(
            "cp assets/visual-report-example.png _site/assets/visual-report-example.png",
            workflow,
        )
        self.assertNotIn("cp examples/parceltrack-report.html _site/index.html", workflow)
        focused_test = "python3 -m unittest discover -s scripts/tests -p 'test_pages_site.py' -v"
        self.assertIn(focused_test, workflow)
        self.assertLess(workflow.index(focused_test), workflow.index("actions/upload-pages-artifact"))

    def test_readme_routes_people_to_product_page_and_report(self):
        readme = read(ROOT / "README.md")

        self.assertLessEqual(len(readme.splitlines()), 130)
        for url in (SITE_URL, SITE_URL + "report/", SITE_URL + "report/parceltrack-report.json"):
            self.assertIn(f"]({url})", readme)
        self.assertNotIn("img.shields.io", readme)
        self.assertLess(readme.index("npx skills add"), readme.index("## What a finding"))

    def test_growth_launch_package_is_draft_only_and_measurable(self):
        launch_path = ROOT / "docs" / "launch" / "2026-09-02-growth-launch.md"
        self.assertTrue(launch_path.is_file(), f"{launch_path.relative_to(ROOT)} is missing")
        launch = read(launch_path)

        for required in (
            "Draft only. Do not publish without action-time approval.",
            "10 genuine GitHub stars",
            "GitHub unique visitors",
            "Skills.sh installs",
            "ClaudePluginHub copy clicks",
            "W011",
            "r/ClaudeCode weekly showcase",
            "Product Hunt",
            "LinkedIn",
            "X",
            "Show HN",
        ):
            with self.subTest(required=required):
                self.assertIn(required, launch)
        self.assertNotRegex(launch.lower(), r"ask for (an |your )?(upvote|vote)s?")

        channel_sections = {
            heading: re.split(r"\n#{2,3} ", launch.split(heading, 1)[1], maxsplit=1)[0]
            for heading in (
                "### r/ClaudeCode weekly showcase comment",
                "### Product Hunt package",
                "### LinkedIn post",
                "### X post",
            )
        }
        for heading, section in channel_sections.items():
            with self.subTest(heading=heading):
                self.assertIn("not affiliated with Apple", section)

        x_post = channel_sections["### X post"].strip()
        self.assertLessEqual(len(x_post), 280)

    def test_x_campaign_payload_is_publishable_and_fail_closed(self):
        self.assertTrue(X_CAMPAIGN.is_file(), f"{X_CAMPAIGN.relative_to(ROOT)} is missing")
        payload = json.loads(read(X_CAMPAIGN))

        self.assertEqual("draft_only", payload["state"])
        self.assertFalse(payload["activation"]["authorized"])
        self.assertEqual(0, payload["activation"]["authorized_spend_eur"])
        self.assertTrue(payload["activation"]["requires_final_preview"])
        self.assertTrue(
            {
                "account_eligibility",
                "advertiser_handle",
                "funding_source",
                "start_at",
                "final_payload_confirmation",
            }.issubset(payload["activation"]["required_before_activation"])
        )

        campaign = payload["campaign"]
        self.assertEqual("website_traffic", campaign["objective"])
        self.assertEqual("link_clicks", campaign["optimization_goal"])
        self.assertEqual("link_clicks", campaign["pay_by"])
        self.assertEqual("autobid", campaign["bid_strategy"])
        self.assertEqual(15, campaign["daily_budget_eur"])
        self.assertEqual(7, campaign["duration_days"])
        self.assertEqual(105, campaign["planned_cap_eur"])

        audience = payload["audience"]
        keywords = audience["include_keywords"]
        self.assertGreaterEqual(len(keywords), 25)
        self.assertLessEqual(len(keywords), 50)
        self.assertEqual(len(keywords), len({keyword.casefold() for keyword in keywords}))
        self.assertFalse(audience["optimized_targeting"])
        self.assertFalse(
            {"ai", "codex", "claude code"}
            & {keyword.casefold() for keyword in keywords},
            "paid targeting must stay focused on App Store Review intent",
        )

        creatives = payload["creatives"]
        self.assertEqual(
            {"preflight", "rejection_recovery", "product_depth"},
            {creative["id"] for creative in creatives},
        )
        self.assertEqual(3, len(creatives))
        for creative in creatives:
            with self.subTest(creative=creative["id"]):
                copy = creative["post_copy"]
                self.assertLessEqual(len(copy), 257)
                self.assertIn("not affiliated with Apple", copy)
                self.assertNotRegex(
                    copy.casefold(),
                    r"guarantee(?:d)? approval|approval rate|detect(?:s|ion)? ai-written code",
                )
                self.assertLessEqual(len(creative["card_headline"]), 50)
                self.assertEqual(X_CREATIVE_WEB_PATH, creative["image_path"])
                self.assertEqual(X_CREATIVE_ALT, creative["alt_text"])

                destination = urlparse(creative["destination_url"])
                self.assertEqual("https", destination.scheme)
                self.assertEqual("elxmaj.github.io", destination.netloc)
                self.assertEqual("/app-store-review-skill/", destination.path)
                query = parse_qs(destination.query)
                self.assertEqual(["x"], query.get("utm_source"))
                self.assertEqual(["paid_social"], query.get("utm_medium"))
                self.assertEqual(["app_store_review_preflight"], query.get("utm_campaign"))
                self.assertEqual([creative["id"]], query.get("utm_content"))

        measurement = payload["measurement"]
        self.assertFalse(measurement["x_pixel_enabled"])
        self.assertEqual(50, measurement["review_after_spend_eur"])
        self.assertEqual(25, measurement["minimum_clicks_at_review"])
        self.assertEqual(3, measurement["minimum_adoption_signals_at_completion"])

    def test_x_campaign_creative_matches_declared_png_contract(self):
        self.assertTrue(X_CREATIVE.is_file(), f"{X_CREATIVE.relative_to(ROOT)} is missing")
        dimensions = png_dimensions(X_CREATIVE)
        self.assertEqual((1200, 628), dimensions)
        self.assertLessEqual(X_CREATIVE.stat().st_size, 5_000_000)
        xmp_height = re.search(
            rb"<exif:PixelYDimension>(\d+)</exif:PixelYDimension>",
            X_CREATIVE.read_bytes(),
        )
        if xmp_height:
            self.assertEqual(str(dimensions[1]).encode(), xmp_height.group(1))

    def test_x_campaign_markdown_matches_json_source_of_truth(self):
        payload = json.loads(read(X_CAMPAIGN))
        campaign_doc = read(X_CAMPAIGN_DOC)

        self.assertIn(
            "The JSON campaign file is the source of truth for every exact payload value.",
            campaign_doc,
        )
        self.assertNotIn("Rotate all three creatives evenly", campaign_doc)
        self.assertIn("Launch all three creatives together", campaign_doc)
        self.assertIn("delivery is algorithmic", campaign_doc)

        campaign = payload["campaign"]
        for expected_setting in (
            f"| Daily budget | EUR {campaign['daily_budget_eur']} |",
            f"| Duration | {campaign['duration_days']} days |",
            f"| Planned maximum | EUR {campaign['planned_cap_eur']} |",
        ):
            with self.subTest(expected_setting=expected_setting):
                self.assertIn(expected_setting, campaign_doc)

        for creative in payload["creatives"]:
            with self.subTest(creative=creative["id"]):
                self.assertIn(f"> {creative['post_copy']}", campaign_doc)
                self.assertIn(
                    f"**Card headline:** {creative['card_headline']}",
                    campaign_doc,
                )
                self.assertIn(
                    f"**Destination:** `{creative['destination_url']}`",
                    campaign_doc,
                )
                self.assertIn(creative["alt_text"], campaign_doc)

        for keyword in (
            payload["audience"]["include_keywords"]
            + payload["audience"]["exclude_keywords"]
        ):
            with self.subTest(keyword=keyword):
                self.assertIn(keyword, campaign_doc)


if __name__ == "__main__":
    unittest.main()
