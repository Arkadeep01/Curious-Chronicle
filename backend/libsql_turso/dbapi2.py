"""
Minimal DBAPI2 shim for libsql (native) package so django-libsql sqlite3 backend can use it.
libsql (pypi) exposes connect() but not full dbapi2 constants/exceptions; we borrow them from sqlite3.
"""
import sqlite3.dbapi2 as _sqlite
from libsql import connect as _connect, LEGACY_TRANSACTION_CONTROL, sqlite_version_info  # type: ignore
sqlite_version = getattr(_sqlite, 'sqlite_version', '3.0.0')

paramstyle = "qmark"
threadsafety = 1
apilevel = "2.0"

# constants
PARSE_DECLTYPES = _sqlite.PARSE_DECLTYPES
PARSE_COLNAMES = _sqlite.PARSE_COLNAMES

# exceptions / types
Warning = _sqlite.Warning
Error = _sqlite.Error
InterfaceError = _sqlite.InterfaceError
DatabaseError = _sqlite.DatabaseError
DataError = _sqlite.DataError
OperationalError = _sqlite.OperationalError
IntegrityError = _sqlite.IntegrityError
InternalError = _sqlite.InternalError
ProgrammingError = _sqlite.ProgrammingError
NotSupportedError = _sqlite.NotSupportedError

Binary = _sqlite.Binary
Date = _sqlite.Date
Time = _sqlite.Time
Timestamp = _sqlite.Timestamp
DateFromTicks = _sqlite.DateFromTicks
TimeFromTicks = _sqlite.TimeFromTicks
TimestampFromTicks = _sqlite.TimestampFromTicks

# converter/adapter registration - delegate to sqlite3 for compatibility
def register_converter(*args, **kwargs):
    return _sqlite.register_converter(*args, **kwargs)

def register_adapter(*args, **kwargs):
    return _sqlite.register_adapter(*args, **kwargs)

def connect(*args, **kwargs):
    return _connect(*args, **kwargs)
