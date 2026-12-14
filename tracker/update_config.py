"""Build-time configuration for the public stable update feed.

Every stable GitHub release publishes ``latest.json`` as a durable release
asset. The app uses that public HTTPS endpoint without GitHub credentials.
"""

UPDATE_MANIFEST_URL = "https://github.com/axefe/whatnot-stream-tracker/releases/latest/download/latest.json"
UPDATE_CHANNEL = "stable"
AUTO_CHECK_DELAY_MS = 2500
