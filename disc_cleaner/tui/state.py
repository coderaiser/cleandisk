"""The session: what the user did and what the tool found. No UI toolkit, no text layout.

A view reads the session. The session never knows how it is shown.
"""

import time

from disc_cleaner.core.clean import remove_entry
from disc_cleaner.core.scan import BLOCKED, scan_target

START = 'start'
SCANNING = 'scanning'
RESULT = 'result'
CLEANING = 'cleaning'
DONE = 'done'
STOPPED = 'stopped'

CHECKED = 'checked'
CHECKING = 'checking'
PENDING = 'pending'
QUEUED = 'queued'
ACTIVE = 'active'
FAILED = 'failed'

SPINNER = '|/-\\'
SPINS = 8


class Live:
    """What a running probe has seen so far. The probe's thread writes, the screen reads.

    The three values are replaced together, so the screen never reads half an update.
    """

    def __init__(self):
        self.seen = (0.0, 0, 0)

    def __call__(self, share, size, count):
        self.seen = (share, size, count)


class Session:
    version = ''

    def __init__(self, config, source, system, *, dry=False, clock=time.monotonic):
        self.config = config
        self.source = source
        self.system = system
        self.dry = dry
        self.clock = clock
        self.phase = START
        self.stopped_from = None
        self._reset()

    def _reset(self):
        self.scans = []
        self.live = Live()
        self.selected = set()
        self.queue = []
        self.ranges = []
        self.position = 0
        self.freed = 0
        self.done_bytes = 0
        self.failed = set()
        self.free_before = None
        self.free_after = None
        self._started = 0.0
        self._ended = None

    @property
    def paths(self):
        return len(self.config.targets)

    @property
    def scan_rows(self):
        """One (title, state, scan) per config path, in config order."""
        rows = []

        for index, target in enumerate(self.config.targets):
            if index < len(self.scans):
                rows.append((target.title, CHECKED, self.scans[index]))
            elif index == len(self.scans) and self.phase == SCANNING:
                rows.append((target.title, CHECKING, None))
            else:
                rows.append((target.title, PENDING, None))

        return rows

    @property
    def found(self):
        return [item for item in self.scans if item.ok and item.entries]

    @property
    def blocked(self):
        return [(item.target.title, item.reason) for item in self.scans if item.status == BLOCKED]

    @property
    def selected_found(self):
        return [item for item in self.found if item.target.id in self.selected]

    @property
    def selected_count(self):
        return len(self.selected_found)

    @property
    def selected_size(self):
        return sum(item.size for item in self.selected_found)

    @property
    def can_clean(self):
        return self.selected_count > 0

    def toggle(self, index):
        found = self.found

        if not 0 <= index < len(found):
            return

        self.selected ^= {found[index].target.id}

    @property
    def clean_rows(self):
        """One (title, state, scan) per selected item."""
        rows = []

        for item, start, end in self.ranges:
            if self.position >= end:
                failed = any(entry.path in self.failed for entry in self.queue[start:end])
                state = FAILED if failed else DONE
            elif self.position >= start:
                state = ACTIVE
            else:
                state = QUEUED

            rows.append((item.target.title, state, item))

        return rows

    @property
    def failed_count(self):
        return len(self.failed)

    @property
    def total_size(self):
        return sum(item.size for item, _start, _end in self.ranges)

    @property
    def kind(self):
        """What the progress is about: a scan, or a clean."""
        phase = self.stopped_from if self.phase == STOPPED else self.phase

        return CLEANING if phase == DONE else phase

    @property
    def progress(self):
        if self.kind == SCANNING:
            share, _size, _count = self.live.seen

            return (len(self.scans) + share) / self.paths

        if self.kind != CLEANING:
            return 0.0

        if self.total_size:
            return self.done_bytes / self.total_size

        return self.position / len(self.queue)

    @property
    def seen_size(self):
        """Bytes found so far, the path that is being checked included."""
        return sum(item.size for item in self.scans) + self.live.seen[1]

    @property
    def seen_count(self):
        """Files found so far, the path that is being checked included."""
        return sum(item.count for item in self.scans) + self.live.seen[2]

    @property
    def spinner(self):
        """One frame of the spinner. It follows the clock, so it turns on a slow path too."""
        return SPINNER[int(self.clock() * SPINS) % len(SPINNER)]

    @property
    def completed(self):
        if self.kind == SCANNING:
            return len(self.scans)

        return sum(1 for _title, state, _item in self.clean_rows if state in (DONE, FAILED))

    @property
    def total(self):
        return self.paths if self.kind == SCANNING else len(self.ranges)

    @property
    def elapsed(self):
        if self.phase == START:
            return 0

        return (self.clock() if self._ended is None else self._ended) - self._started

    def start_scan(self):
        self._reset()
        self.phase = SCANNING
        self.stopped_from = None
        self._started = self.clock()

    def begin_clean(self):
        if not self.can_clean:
            return

        self.queue = []
        self.ranges = []

        for item in self.selected_found:
            start = len(self.queue)
            self.queue += item.entries
            self.ranges.append((item, start, len(self.queue)))

        self.phase = CLEANING
        self.position = 0
        self.freed = 0
        self.done_bytes = 0
        self.failed = set()
        self.free_before = self.system.free(self.system.home)
        self._started = self.clock()
        self._ended = None

    def step(self):
        """Do one small piece of work. Return True while there is more to do."""
        if self.phase == SCANNING:
            self._scan_one()
        elif self.phase == CLEANING:
            self._clean_one()

        return self.phase in (SCANNING, CLEANING)

    def probe(self):
        """Scan the next path. Slow, so a thread may run it. It only reports to `live`.

        Each probe has its own `Live`: a late probe cannot report to a newer scan.
        """
        system = self.system
        target = self.config.targets[len(self.scans)]
        live = Live()
        self.live = live

        return target, scan_target(target, system.env, system.home, system.variables, live)

    def accept(self, target, result):
        """Take the result of `probe`, unless the scan stopped or started over meanwhile."""
        if self.phase != SCANNING or self.config.targets[len(self.scans)] is not target:
            return

        self.scans.append(result)
        self.live = Live()

        if len(self.scans) == self.paths:
            self.selected = {item.target.id for item in self.found}
            self.phase = RESULT

    def _scan_one(self):
        self.accept(*self.probe())

    def clean_probe(self):
        """Remove the entry the position points to. Slow, so a thread may run it.

        Changes a file on disk, but no session state, so a late result can
        still be checked against the session before it is accepted.
        """
        entry = self.queue[self.position]

        return entry, remove_entry(entry, dry=self.dry, remove=self.system.remove)

    def clean_accept(self, entry, gone):
        """Take the result of `clean_probe`, unless cleaning stopped or moved meanwhile."""
        if self.phase != CLEANING or self.queue[self.position] is not entry:
            return

        if gone:
            self.freed += entry.size
        else:
            self.failed.add(entry.path)

        self.done_bytes += entry.size
        self.position += 1

        if self.position == len(self.queue):
            self.free_after = self.system.free(self.system.home)
            self._ended = self.clock()
            self.phase = DONE

    def _clean_one(self):
        self.clean_accept(*self.clean_probe())

    def stop(self):
        if self.phase not in (SCANNING, CLEANING):
            return

        self.stopped_from = self.phase
        self.phase = STOPPED
        self._paused_at = self.clock()
        self._ended = self._paused_at

    def resume(self):
        if self.phase != STOPPED:
            return

        self._started += self.clock() - self._paused_at
        self._ended = None
        self.phase = self.stopped_from
        self.stopped_from = None
