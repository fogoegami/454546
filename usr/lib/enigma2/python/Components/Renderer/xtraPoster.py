# -*- coding: utf-8 -*-
# by digiteng...08.2020 - 11.2021
# <widget source="session.Event_Now" render="xtraPoster" position="0,0" size="185,278" zPosition="1" />
from __future__ import absolute_import
from Components.Renderer.Renderer import Renderer
from enigma import ePixmap, eEPGCache, loadJPG
from Components.config import config
from Components.Sources.EventInfo import EventInfo
from Plugins.Extensions.xtraEvent.vodposter import cache_path, download_poster, poster_for_service
from twisted.internet.defer import CancelledError, Deferred
from twisted.internet.threads import deferToThread
import NavigationInstance
import re
import os

try:
	pathLoc = config.plugins.xtraEvent.loc.value
except:
	pathLoc = ""

def checkPosterFolder(posterpath, maximumfoldersize):
	folder_size = sum(os.path.getsize(os.path.join(root, name)) for root, folders, files in os.walk(posterpath) for name in files)
	posters_size = "%.2f GB" % (folder_size / (1024 ** 3))
	limit = int(maximumfoldersize.split()[0]) * (1024 ** 3)
	if folder_size >= limit:
		with os.scandir(posterpath) as entries:
			for entry in entries:
				if not entry.name.startswith(".") and not entry.is_dir(follow_symlinks=False):
					try:
						os.unlink(entry.path)
					except OSError as error:
						print("[xtraEvent] Cannot remove poster:", type(error).__name__)
	return posters_size


def posterSizeChecked(posters_size):
	print("[xtraEvent] posters_size = %s" % posters_size)


def posterSizeFailed(failure):
	print("[xtraEvent] Cannot check poster folder size:", type(failure.value).__name__)


settings = getattr(config.plugins, "xtraEvent", None)
size_setting = getattr(settings, "rmposter", None)
if size_setting is not None:
	maximumfoldersize = size_setting.value
	if maximumfoldersize != "No":
		posterpath = "{}xtraEvent/poster".format(pathLoc)
		deferred = deferToThread(checkPosterFolder, posterpath, maximumfoldersize)
		deferred.addCallbacks(posterSizeChecked, posterSizeFailed)

REGEX = re.compile(
		r'([\(\[]).*?([\)\]])|'
		r'(: odc.\d+)|'
		r'(\d+: odc.\d+)|'
		r'(\d+ odc.\d+)|(:)|'

		r'!|'
		r'/.*|'
		r'\|\s[0-9]+\+|'
		r'[0-9]+\+|'
		r'\s\d{4}\Z|'
		r'([\(\[\|].*?[\)\]\|])|'
		r'(\"|\"\.|\"\,|\.)\s.+|'
		r'\"|:|'
		r'\*|'
		r'Премьера\.\s|'
		r'(х|Х|м|М|т|Т|д|Д)/ф\s|'
		r'(х|Х|м|М|т|Т|д|Д)/с\s|'
		r'\s(с|С)(езон|ерия|-н|-я)\s.+|'
		r'\s\d{1,3}\s(ч|ч\.|с\.|с)\s.+|'
		r'\.\s\d{1,3}\s(ч|ч\.|с\.|с)\s.+|'
		r'\s(ч|ч\.|с\.|с)\s\d{1,3}.+|'
		r'\d{1,3}(-я|-й|\sс-н).+|', re.DOTALL)


class VodPosterDownloads:
	def __init__(self):
		self.active = None
		self.pending = None

	def request(self, logo, filename, valid):
		waiter = Deferred()
		key = (logo, filename)
		if self.active and self.active[0] == key:
			self.active[1].append((waiter, valid))
		elif self.pending and self.pending[0] == key:
			self.pending[1].append((waiter, valid))
		else:
			old = self.pending
			self.pending = (key, [(waiter, valid)])
			if old:
				for previous, _ in old[1]:
					previous.cancel()
		self.start()
		return waiter

	def start(self):
		if self.active or not self.pending:
			return
		key, waiters = self.pending
		self.pending = None
		ready = []
		for waiter, valid in waiters:
			if valid():
				ready.append((waiter, valid))
			else:
				waiter.cancel()
		if not ready:
			return
		self.active = (key, ready)
		deferred = deferToThread(download_poster, *key)
		deferred.addCallbacks(self.completed, self.failed)

	def completed(self, filename):
		self.finish(filename, False)

	def failed(self, failure):
		print("[xtraPoster] VOD poster download failed:", type(failure.value).__name__)
		self.finish(failure, True)

	def finish(self, result, failed):
		_, waiters = self.active
		self.active = None
		for waiter, _ in waiters:
			if not waiter.called:
				if failed:
					waiter.errback(result)
				else:
					waiter.callback(result)
		self.start()


vodDownloads = VodPosterDownloads()


class xtraPoster(Renderer):

	def __init__(self):
		Renderer.__init__(self)
		self.vodRequest = None
		self.vodFailed = None
		self.vodActive = None

	def currentVod(self):
		if not isinstance(self.source, EventInfo) or self.source.nowOrNext != EventInfo.NOW:
			return None
		if not getattr(config.plugins.xtraEvent, "vodPosters", None) or not config.plugins.xtraEvent.vodPosters.value:
			return None
		nav = NavigationInstance.instance
		ref = nav and nav.getCurrentServiceReferenceOriginal()
		if not ref:
			return None
		path = ref.getPath()
		try:
			logo = poster_for_service(path)
		except (OSError, ValueError) as error:
			print("[xtraPoster] Cannot read VOD poster index:", type(error).__name__)
			return None
		return (path, logo) if logo is not None else None

	def showVodPoster(self, filename):
		pixmap = loadJPG(filename)
		if pixmap:
			self.instance.setPixmap(pixmap)
			self.instance.setScale(1)
			self.instance.show()
		else:
			print("[xtraPoster] Cannot decode VOD poster")
			self.instance.hide()

	def vodComplete(self, filename, request):
		if getattr(self, "vodRequest", None) == request:
			self.vodRequest = None
		if getattr(self, "instance", None) and getattr(self, "vodActive", None) == request and self.currentVod() == request:
			self.showVodPoster(filename)

	def vodError(self, failure, request):
		if getattr(self, "vodRequest", None) == request:
			self.vodRequest = None
			if not failure.check(CancelledError):
				self.vodFailed = request

	def vodStillActive(self, request):
		return bool(getattr(self, "instance", None)) and self.vodActive == request and self.currentVod() == request

	def showVod(self, request):
		_, logo = request
		if not logo or not config.plugins.xtraEvent.loc.value:
			self.instance.hide()
			return
		filename = cache_path(config.plugins.xtraEvent.loc.value, logo)
		if os.path.isfile(filename):
			self.showVodPoster(filename)
		else:
			self.instance.hide()
			if self.vodRequest != request and self.vodFailed != request:
				self.vodRequest = request
				deferred = vodDownloads.request(logo, filename, lambda: self.vodStillActive(request))
				deferred.addCallbacks(self.vodComplete, self.vodError, callbackArgs=(request,), errbackArgs=(request,))

	GUI_WIDGET = ePixmap
	def changed(self, what):
		if not self.instance:
			return
		else:
			if what[0] != self.CHANGED_CLEAR:
				vod = self.currentVod()
				if vod != self.vodActive:
					self.vodActive = vod
					self.vodFailed = None
				if vod is not None:
					self.showVod(vod)
					return
				self.vodFailed = None
				evnt = ''
				pstrNm = ''
				evntNm = ''
				try:
					event = self.source.event
					if event:
						evnt = event.getEventName()
						evntNm = REGEX.sub('', evnt).strip()
						pstrNm = "{}xtraEvent/poster/{}.jpg".format(pathLoc, evntNm)
						if os.path.exists(pstrNm):
							self.instance.setPixmap(loadJPG(pstrNm))
							self.instance.setScale(1)
							self.instance.show()
						else:
							self.instance.hide()
					else:
						self.instance.hide()
					return
				except:
					self.instance.hide()
					return
			else:
				self.vodActive = None
				self.vodFailed = None
				self.instance.hide()
				return
