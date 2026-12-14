"""Build-time configuration for the stable update feed.

Set UPDATE_MANIFEST_URL to a permanent, publicly reachable HTTPS URL of the
published latest.json before building the updater-enabled installer. The app
has no GitHub credentials; private repository releases cannot be used as a
feed. Leave this empty until a public feed is available; then no update
network request is made.
"""

UPDATE_MANIFEST_URL = ""
UPDATE_CHANNEL = "stable"
AUTO_CHECK_DELAY_MS = 2500
