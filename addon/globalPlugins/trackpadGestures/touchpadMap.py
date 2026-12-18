# Touchpad map, shared by Trackpad Gestures for NVDA and Setu Trackpad Gestures (Orca).
# Pure Python: no NVDA, Orca, Windows or Linux imports.
#
# The user drags one finger around the borders of the part of the touchpad they want to use.
# MapRecorder notes the furthest point reached in each direction. The result is a TouchpadMap:
# from then on, finger positions are measured inside that area (its left border is 0, its right
# border is 1), so gesture sizes, edges and zones fit the area the user actually touches.
# Touches that start outside the area (a palm resting on a big touchpad) can be ignored.
#
# MappedInput sits in front of the edge detector and offers the same feed, tick and touching:
#   recognizer = Recognizer(...)
#   detector = EdgeDetector(recognizer, onEdge)
#   mapped = MappedInput(detector, TouchpadMap.fromString(saved))
#   listener = TouchpadListener(mapped)
#
# Cost: a few multiplications per finger per report, and nothing at all while not mapping.

MIN_SIZE = 0.30          # a map must cover at least 30% of the touchpad each way
MIN_MAP_TIME = 1.5       # seconds of dragging before a lift ends the mapping
OUTSIDE_MARGIN = 0.03    # how far outside the map a touch may start and still count
GROW_STEP = 0.01         # report a border as noted when it grows by this much
NOTE_INTERVAL = 0.12     # seconds between "noted" reports, so feedback stays light
MAP_TIMEOUT = 60.0       # mapping gives up after this many seconds


def _clamp(x):
	return 0.0 if x < 0.0 else 1.0 if x > 1.0 else x


class TouchpadMap(object):
	"""The usable area of the touchpad, in the touchpad's own 0 to 1 positions."""

	def __init__(self, left=0.0, right=1.0, top=0.0, bottom=1.0):
		self.left, self.right, self.top, self.bottom = left, right, top, bottom

	@property
	def width(self):
		return self.right - self.left

	@property
	def height(self):
		return self.bottom - self.top

	@property
	def isFull(self):
		return self.left <= 0.0 and self.top <= 0.0 and self.right >= 1.0 and self.bottom >= 1.0

	def toString(self):
		return "%.4f,%.4f,%.4f,%.4f" % (self.left, self.right, self.top, self.bottom)

	@classmethod
	def fromString(cls, text):
		try:
			left, right, top, bottom = (float(x) for x in text.split(","))
		except (ValueError, AttributeError):
			return None
		if right - left < MIN_SIZE or bottom - top < MIN_SIZE:
			return None
		return cls(left, right, top, bottom)

	def inside(self, u, v, margin=OUTSIDE_MARGIN):
		return (
			self.left - margin <= u <= self.right + margin
			and self.top - margin <= v <= self.bottom + margin
		)

	def convert(self, u, v):
		return _clamp((u - self.left) / self.width), _clamp((v - self.top) / self.height)

	def aspect(self, rawAspect):
		"""Height divided by width of the mapped area, from the whole touchpad's."""
		return rawAspect * self.height / self.width


class MappedInput(object):
	"""Converts finger positions to the mapped area, or sends them to a MapRecorder while mapping."""

	def __init__(self, target, touchpadMap=None, ignoreOutside=True):
		self.target = target
		self.map = touchpadMap
		self.ignoreOutside = ignoreOutside
		self.recorder = None
		self._ignored = set()
		self._known = set()

	@property
	def touching(self):
		if self.recorder is not None:
			return self.recorder.touching
		return self.target.touching

	def feed(self, contacts, aspect=0.6, now=None):
		recorder = self.recorder
		if recorder is not None:
			recorder.feed(contacts, now)
			return
		m = self.map
		if m is None:
			self.target.feed(contacts, aspect, now)
			return
		if not contacts:
			self._ignored.clear()
			self._known.clear()
			self.target.feed(contacts, m.aspect(aspect), now)
			return
		out = {}
		for cid, (u, v) in contacts.items():
			if cid not in self._known:
				self._known.add(cid)
				if self.ignoreOutside and not m.inside(u, v):
					self._ignored.add(cid)
			if cid in self._ignored:
				continue
			out[cid] = m.convert(u, v)
		# A frame with only ignored fingers is passed on as "no fingers", so the gesture ends.
		self.target.feed(out, m.aspect(aspect), now)

	def tick(self, now=None):
		recorder = self.recorder
		if recorder is not None:
			recorder.tick(now)
			return
		self.target.tick(now)


class MapRecorder(object):
	"""Records the borders a finger reaches.

	onNoted(side) is called when a border moves outward: side is 'left', 'right', 'top' or 'bottom'.
	onDone(touchpadMap) is called when a long enough drag covering enough of the touchpad ends.
	onTooSmall(width, height) is called when a drag ends but covers too little; mapping continues.
	onTimeout() is called when nothing usable was mapped within MAP_TIMEOUT seconds.
	Callbacks run on the caller's thread (the touchpad listener's).
	"""

	def __init__(self, onNoted, onDone, onTooSmall, onTimeout, clock):
		self.onNoted = onNoted
		self.onDone = onDone
		self.onTooSmall = onTooSmall
		self.onTimeout = onTimeout
		self.clock = clock
		self.started = clock()
		self.finished = False
		self.touching = False
		self._box = None
		self._dragStart = None
		self._lastNote = 0.0

	def feed(self, contacts, now=None):
		if self.finished:
			return
		if now is None:
			now = self.clock()
		if not contacts:
			if self.touching:
				self.touching = False
				self._lifted(now)
			return
		if len(contacts) != 1:
			return  # one finger only; extra fingers are ignored
		u, v = next(iter(contacts.values()))
		if not self.touching:
			self.touching = True
			if self._box is None:
				self._box = [u, u, v, v]
				self._dragStart = now
		box = self._box
		grew = None
		if u < box[0] - GROW_STEP:
			box[0], grew = u, "left"
		elif u < box[0]:
			box[0] = u
		if u > box[1] + GROW_STEP:
			box[1], grew = u, "right"
		elif u > box[1]:
			box[1] = u
		if v < box[2] - GROW_STEP:
			box[2], grew = v, "top"
		elif v < box[2]:
			box[2] = v
		if v > box[3] + GROW_STEP:
			box[3], grew = v, "bottom"
		elif v > box[3]:
			box[3] = v
		if grew and now - self._lastNote >= NOTE_INTERVAL:
			self._lastNote = now
			self.onNoted(grew)

	def _lifted(self, now):
		box = self._box
		width, height = box[1] - box[0], box[3] - box[2]
		if now - self._dragStart < MIN_MAP_TIME or width < MIN_SIZE or height < MIN_SIZE:
			self.onTooSmall(width, height)
			self._box = None  # start again with the next touch
			return
		self.finished = True
		self.onDone(TouchpadMap(*box))

	def tick(self, now=None):
		if self.finished:
			return
		if now is None:
			now = self.clock()
		if not self.touching and now - self.started > MAP_TIMEOUT:
			self.finished = True
			self.onTimeout()
