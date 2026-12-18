# Trackpad Gestures for NVDA - finds new versions on GitHub.
# Asks GitHub for the latest release once, in a background thread, and downloads the
# .nvda-addon file only when the user agrees. Nothing runs between checks.

import json
import os
import re
import ssl
import tempfile
import urllib.request
from urllib.parse import urlparse

from logHandler import log

REPO = "manish292/tech_ocean-"
LATEST_URL = "https://api.github.com/repos/%s/releases/latest" % REPO
RELEASES_PAGE = "https://github.com/%s/releases" % REPO
TIMEOUT = 15
# Downloads are only accepted from GitHub's own servers.
ALLOWED_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")


def parseVersion(text):
	"""'v0.6.0' or '0.6.0' -> (0, 6, 0); None if it is not a version."""
	m = re.match(r"^\s*v?(\d+(?:\.\d+)*)", text or "")
	if not m:
		return None
	return tuple(int(x) for x in m.group(1).split("."))


def isNewer(latest, current):
	a, b = parseVersion(latest), parseVersion(current)
	if a is None or b is None:
		return False
	n = max(len(a), len(b))
	return a + (0,) * (n - len(a)) > b + (0,) * (n - len(b))


def _open(url):
	request = urllib.request.Request(url, headers={
		"User-Agent": "TrackpadGestures-NVDA-addon",
		"Accept": "application/vnd.github+json",
	})
	try:
		return urllib.request.urlopen(request, timeout=TIMEOUT)
	except urllib.error.URLError as e:
		if not isinstance(getattr(e, "reason", None), ssl.SSLCertVerificationError):
			raise
		# Some Windows installs lack a root certificate until Windows fetches it.
		# NVDA's own update check has a helper for this; use it and try once more.
		try:
			import updateCheck as nvdaUpdateCheck
			nvdaUpdateCheck._updateWindowsRootCertificates()
		except Exception:
			raise e
		return urllib.request.urlopen(request, timeout=TIMEOUT)


def findLatest():
	"""Returns (version, downloadUrl, fileName, notes) of the latest release, or None if it has no add-on file."""
	with _open(LATEST_URL) as response:
		data = json.loads(response.read().decode("utf-8"))
	version = data.get("tag_name", "")
	for asset in data.get("assets", []):
		name = asset.get("name", "")
		url = asset.get("browser_download_url", "")
		if name.endswith(".nvda-addon") and urlparse(url).hostname in ALLOWED_HOSTS:
			return version, url, name, data.get("body", "") or ""
	return None


def download(url, fileName):
	"""Downloads to the temporary folder and returns the file's path."""
	if urlparse(url).hostname not in ALLOWED_HOSTS or not fileName.endswith(".nvda-addon"):
		raise ValueError("refusing to download %s" % url)
	path = os.path.join(tempfile.gettempdir(), os.path.basename(fileName))
	with _open(url) as response:
		if urlparse(response.geturl()).hostname not in ALLOWED_HOSTS:
			raise ValueError("download was redirected to %s" % response.geturl())
		with open(path, "wb") as f:
			while True:
				chunk = response.read(65536)
				if not chunk:
					break
				f.write(chunk)
	log.info("Trackpad Gestures: downloaded update to %s" % path)
	return path
