"""Defensive signer-state reference adapter, Linux/POSIX only.

No real signatures, key material, network, or XRPL transaction processing.
SQLite durability is not rollback resistance. A trusted deployment must
provide a canonical, protected, non-restorable authority and truthful
continuity/health attestations; see DURABLE-SIGNER-STATE.md.
"""
import fcntl
import os
import sqlite3
from contextlib import contextmanager
from enum import Enum
from pathlib import Path


class Refused(RuntimeError):
    """No signature callback was invoked."""


class Health(Enum):
    HEALTHY = 'healthy'
    UNKNOWN = 'unknown'
    COMPROMISED = 'compromised'
    RETIRED = 'retired'


def _check_key(public_key, budget):
    if not isinstance(public_key, bytes) or len(public_key) != 48:
        raise ValueError('expected canonical 48-byte public key')
    if type(budget) is not int or not 0 <= budget <= 256:
        raise ValueError('unsupported prototype budget')


def _connect(path):
    conn = sqlite3.connect(Path(path).absolute().as_uri() + '?mode=rw',
                           uri=True, timeout=0, isolation_level=None)
    try:
        conn.execute('PRAGMA synchronous=FULL')
        return conn
    except BaseException:
        conn.close()
        raise


class CounterAuthority:
    """Single protected authority directory per signer deployment.

    Never automatically provisions missing state. All stateful operations
    use the same stable lock inode. Do not unlink, rename, clone or restore
    the directory while any signer can use it.
    """
    def __init__(self, directory):
        self.directory = Path(directory)
        self.db = self.directory / 'counter.sqlite'
        self.lock = self.directory / 'signer.lock'

    @classmethod
    def provision_fresh(cls, directory, public_key, budget, *, fresh_key_attested=False):
        """Explicit new-key ceremony only; never a seed recovery operation."""
        _check_key(public_key, budget)
        if fresh_key_attested is not True:
            raise Refused('fresh key ceremony required')
        obj = cls(directory)
        obj.directory.mkdir(mode=0o700, parents=False, exist_ok=False)
        for path in (obj.lock, obj.db):
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
        conn = _connect(obj.db)
        try:
            conn.execute('PRAGMA journal_mode=DELETE')
            conn.execute('BEGIN IMMEDIATE')
            conn.execute('CREATE TABLE counter (id INTEGER PRIMARY KEY CHECK(id=1), '
                         'pub BLOB NOT NULL, budget INTEGER NOT NULL, next INTEGER NOT NULL)')
            conn.execute('INSERT INTO counter VALUES (1, ?, ?, 0)', (public_key, budget))
            conn.commit()
        finally:
            conn.close()
        # Persist directory entries before the new authority is used.
        for path in (obj.directory, obj.directory.parent):
            fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        return obj

    @contextmanager
    def _exclusive(self):
        # No O_CREAT: loss of the lock file is an operational error.
        try:
            fd = os.open(self.lock, os.O_RDWR | os.O_NOFOLLOW)
        except OSError as exc:
            raise Refused('canonical lock unavailable') from exc
        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError as exc:
                raise Refused('signer busy or lock unavailable') from exc
            yield
        finally:
            os.close(fd)

    def _reserve(self, public_key, budget):
        """Called under the lock; returns a committed slot or None."""
        conn = None
        try:
            conn = _connect(self.db)
            conn.execute('BEGIN IMMEDIATE')
            rows = conn.execute('SELECT pub, budget, next FROM counter').fetchall()
            if len(rows) != 1:
                return None
            pub, stored_budget, counter = rows[0]
            if (pub != public_key or stored_budget != budget
                    or type(counter) is not int or not 0 <= counter < budget):
                return None
            cur = conn.execute('UPDATE counter SET next=? WHERE id=1 AND next=?',
                               (counter + 1, counter))
            if cur.rowcount != 1:
                return None
            # Includes exhaustion marker next==budget before last signature.
            conn.commit()
            return counter
        except (sqlite3.Error, OSError):
            # Ambiguous commit is never used as permission to sign statefully.
            return None
        finally:
            if conn is not None:
                conn.close()

    def sign(self, public_key, budget, callback, *, health=Health.UNKNOWN,
             allow_stateful=False, continuity_attested=False):
        """Dispatch exactly one callback under a cross-process lock.

        callback(None) means stateless, callback(int) means a committed
        reservation. Never retry a callback after it raises. The callback
        must be trusted, synchronous and not reuse or export the slot.
        """
        _check_key(public_key, budget)
        if health is not Health.HEALTHY:
            raise Refused('key health is not established')
        with self._exclusive():
            counter = None
            if allow_stateful is True and continuity_attested is True and budget:
                counter = self._reserve(public_key, budget)
            return callback(counter)


def stateless_only(callback, *, health=Health.UNKNOWN, exclusive_policy=False):
    """For a deployment explicitly restricted to stateless signing.

    Caller must enforce the policy across all copies of the key. No counter
    recovery or stateful enrollment is implied by restoring a seed.
    """
    if health is not Health.HEALTHY or exclusive_policy is not True:
        raise Refused('healthy key and stateless-only policy required')
    return callback(None)
