#!/usr/bin/python
# -*- coding: utf-8 -*-

# by digiteng...(digiteng@gmail.com)
# https://github.com/digiteng/
# 06.2020 - 11.2020(v2.0) - 11.2021(v3.x)
from __future__ import absolute_import
from Plugins.Plugin import PluginDescriptor
from Components.config import config
from six.moves import reload_module
from . import xtra
from .scheduler import AutoDownloader
from enigma import addFont
from Tools.Directories import resolveFilename, SCOPE_FONTS

addFont(resolveFilename(SCOPE_FONTS, "DejaVuSansCondensed-Bold.ttf"), "RegularBold", 100, 1)

autoDownloader = None


def startDownload():
	from . import download
	return download.downloads(None).save()


def autostart(reason, **kwargs):
	global autoDownloader
	if reason == 0 and kwargs.get("session") is not None and autoDownloader is None:
		autoDownloader = AutoDownloader(startDownload)
		autoDownloader.refresh()
	elif reason == 1 and autoDownloader is not None:
		autoDownloader.stop()
		autoDownloader = None


def refreshAutoDownload():
	if autoDownloader is not None:
		autoDownloader.refresh()


def startAutomaticDownload():
	if autoDownloader is None:
		return False
	return autoDownloader.run()

def main(session, **kwargs):
	try:
		from . import download
		reload_module(xtra)
		reload_module(download)
		session.open(xtra.xtra)
	except:
		import traceback
		traceback.print_exc()

def Plugins(**kwargs):
	return [
		PluginDescriptor(name="xtraEvent {}".format(xtra.version), description="Poster, Baskdrop, Banner, Info...Etc, Support...", where=PluginDescriptor.WHERE_PLUGINMENU, icon="plugin.png", fnc=main),
		PluginDescriptor(where=[PluginDescriptor.WHERE_SESSIONSTART, PluginDescriptor.WHERE_AUTOSTART], fnc=autostart),
	]
