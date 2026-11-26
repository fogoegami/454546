import hashlib
import io
import json
import os
import tempfile
from urllib.parse import urlsplit

import requests
from PIL import Image


INDEX = "/etc/enigma2/iptosat_vod_posters.json"
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 4000000
_index_signature = None
_index_posters = {}


def service_key(path):
	return hashlib.sha256(path.encode("utf-8")).hexdigest()


def poster_for_service(path):
	global _index_signature, _index_posters
	try:
		info = os.stat(INDEX)
	except FileNotFoundError:
		_index_signature = None
		_index_posters = {}
		return None
	signature = (INDEX, info.st_ino, info.st_size, info.st_mtime_ns)
	if signature != _index_signature:
		with open(INDEX, encoding="utf-8") as file:
			posters = json.load(file)
		if not isinstance(posters, dict):
			raise ValueError("Invalid VOD poster index")
		_index_posters = posters
		_index_signature = signature
	logo = _index_posters.get(service_key(path))
	if logo is not None:
		if not isinstance(logo, str):
			raise ValueError("Invalid VOD poster URL")
		if logo:
			parsed = urlsplit(logo)
			if parsed.scheme not in ("http", "https") or not parsed.hostname:
				raise ValueError("Invalid VOD poster URL")
	return logo


def cache_path(directory, logo):
	name = hashlib.sha256(logo.encode("utf-8")).hexdigest() + ".jpg"
	return os.path.join(directory, "xtraEvent", "vodposter", name)


def download_poster(logo, filename):
	with requests.get(logo, headers={"User-Agent": "Mozilla/5.0"}, stream=True, timeout=(5, 10), allow_redirects=False) as response:
		response.raise_for_status()
		if not 200 <= response.status_code < 300:
			raise ValueError("Unexpected image response")
		data = bytearray()
		for chunk in response.iter_content(65536):
			data.extend(chunk)
			if len(data) > MAX_BYTES:
				raise ValueError("Poster exceeds size limit")
	with Image.open(io.BytesIO(data)) as image:
		if image.width * image.height > MAX_PIXELS:
			raise ValueError("Poster exceeds pixel limit")
		image.load()
		image = image.convert("RGB")
		directory = os.path.dirname(filename)
		os.makedirs(directory, exist_ok=True)
		tempname = None
		try:
			with tempfile.NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False) as file:
				tempname = file.name
				image.save(file, format="JPEG")
			os.replace(tempname, filename)
		finally:
			if tempname and os.path.exists(tempname):
				os.unlink(tempname)
	return filename
