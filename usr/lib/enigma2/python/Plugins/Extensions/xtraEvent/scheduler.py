import math
import time
from datetime import datetime, timedelta

from Components.config import config, configfile
from enigma import eTimer


STARTUP_GRACE = 300


class AutoDownloader:
	def __init__(self, start_download):
		self.start_download = start_download
		self.period_anchor = None
		self.overdue_deadline = None
		self.timer = eTimer()
		self.timer.callback.append(self.run)

	def stop(self):
		self.timer.stop()

	def refresh(self):
		self.timer.stop()
		settings = config.plugins.xtraEvent
		if not settings.onoff.value:
			self.period_anchor = None
			self.overdue_deadline = None
			return
		now = time.time()
		if settings.timerMod.value == "Period":
			interval = int(settings.timerHour.value) * 3600
			last = settings.lastAutoUpdate.value
			if last <= 0 or last > now:
				if self.period_anchor is None or self.period_anchor > now:
					self.period_anchor = now
				delay = self.period_anchor + interval - now
			else:
				self.period_anchor = None
				delay = last + interval - now
			if delay <= 0:
				if self.overdue_deadline is None:
					self.overdue_deadline = now + STARTUP_GRACE
				delay = self.overdue_deadline - now
			else:
				self.overdue_deadline = None
		elif settings.timerMod.value == "Clock":
			self.period_anchor = None
			self.overdue_deadline = None
			current = datetime.fromtimestamp(now)
			hour, minute = settings.timerClock.value
			target = current.replace(hour=hour, minute=minute, second=0, microsecond=0)
			if target <= current:
				target += timedelta(days=1)
			delay = target.timestamp() - now
		else:
			self.period_anchor = None
			self.overdue_deadline = None
			return
		self.timer.startLongTimer(max(1, math.ceil(delay)))

	def run(self):
		settings = config.plugins.xtraEvent
		if not settings.onoff.value or settings.timerMod.value not in ("Period", "Clock"):
			return False
		self.overdue_deadline = None
		try:
			started = self.start_download()
			if started and settings.timerMod.value == "Period":
				settings.lastAutoUpdate.value = int(time.time())
				settings.lastAutoUpdate.save()
				try:
					configfile.save()
				except OSError as error:
					print("[xtraEvent] Cannot save automatic download time:", error)
			return started
		finally:
			self.refresh()
