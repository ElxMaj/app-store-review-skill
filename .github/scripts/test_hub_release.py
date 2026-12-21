import json
import unittest
from datetime import datetime, timezone, timedelta
from unittest.mock import patch

import hub_release as hub


class HubReleaseTest(unittest.TestCase):
    def setUp(self):
        self.plugin = {"name": hub.NAME, "version": "2.1.21"}
        self.release = {"id": 123, "published_at": datetime.now(timezone.utc).isoformat()}

    def decide(self, catalog, public):
        return hub.decide("v2.1.21", self.plugin, self.plugin, catalog, public)

    def test_only_two_older_versions_allow_a_sync(self):
        self.assertEqual(self.decide("2.1.7", "2.1.20"), "stale")
        self.assertEqual(self.decide("2.1.21", "2.1.21"), "verified")
        self.assertEqual(self.decide("2.1.21", "2.1.7"), "propagating")
        self.assertEqual(self.decide("2.1.7", "2.1.21"), "propagating")
        with self.assertRaises(ValueError):
            self.decide("2.2.0", "2.1.7")

    def test_release_and_both_manifests_must_agree(self):
        for other in ({"version": "2.1.22"}, {"name": "other"}):
            with self.assertRaises(ValueError):
                hub.decide("v2.1.21", self.plugin, self.plugin | other, "2.1.7", "2.1.7")
        with self.assertRaises(ValueError):
            hub.version("2.1.22-beta")

    def test_public_sources_must_identify_the_right_plugin(self):
        plugin = {"name": hub.SLUG, "source": {"source": "github", "repo": hub.REPO.lower()},
                  "version": "2.1.21"}
        self.assertEqual(hub.catalog_version({"plugins": [plugin]}), "2.1.21")
        plugin["source"]["repo"] = "other/project"
        with self.assertRaises(ValueError):
            hub.catalog_version({"plugins": [plugin]})
        data = {"url": hub.PAGE, "softwareVersion": "2.1.21"}
        block = '<script type="application/ld+json">{}</script>'
        html = block.format(json.dumps({"@graph": [data]}))
        self.assertEqual(hub.public_version(html), "2.1.21")
        with self.assertRaises(ValueError):
            hub.public_version(html + html.replace("2.1.21", "2.1.20"))

    @patch.object(hub, "github")
    def test_reservation_prevents_repeated_attempts(self, api):
        api.return_value = {"total_count": 0}
        hub.guard(self.release, "stale", False)
        api.assert_called_once_with("actions/artifacts?name=claudepluginhub-123")
        api.return_value = {"total_count": 1}
        with self.assertRaises(ValueError):
            hub.guard(self.release, "stale", False)
        hub.guard(self.release, "verified", False)
        hub.guard(self.release, "stale", True)
        api.return_value = {"total_count": 0}
        old = datetime.now(timezone.utc) - timedelta(days=8)
        with self.assertRaises(ValueError):
            hub.guard({"id": 123, "published_at": old.isoformat()}, "stale", False)

    @patch.object(hub, "github")
    def test_manual_refresh_still_requires_an_unused_attempt(self, api):
        self.assertEqual(hub.import_action("verified", False), "verified")
        self.assertEqual(hub.import_action("verified", True), "refresh")
        self.assertEqual(hub.import_action("propagating", True), "propagating")
        api.return_value = {"total_count": 1}
        with self.assertRaises(ValueError):
            hub.guard(self.release, "refresh", False)
