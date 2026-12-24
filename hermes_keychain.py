"""macOS login keychain for the loopback Hermes gateway, one account per port."""

import ctypes as c
import sys

from storage_upgrade import OLD_SERVICE

SERVICE = b"ch.kambium.import.hermes"


class MissingKey(ValueError):
    pass


MISSING = -25300
DUPLICATE = -25299


def available():
    return sys.platform == "darwin"


def _access(port, operation, secret=None, service=SERVICE):
    if not available() or not 1 <= port <= 65535:
        raise ValueError("macOS-Schlüsselbund nicht verfügbar.")
    account = f"127.0.0.1:{port}".encode()
    identity = (None, len(service), service, len(account), account)
    try:
        security = c.CDLL("/System/Library/Frameworks/Security.framework/Security")
        core = c.CDLL(
            "/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation"
        )
    except OSError:
        raise ValueError("macOS-Schlüsselbund nicht verfügbar.") from None

    pointer = c.c_void_p
    size = c.c_uint32
    lookup = [pointer, size, c.c_char_p, size, c.c_char_p]
    security.SecKeychainAddGenericPassword.argtypes = lookup + [
        size,
        c.c_char_p,
        c.POINTER(pointer),
    ]
    security.SecKeychainFindGenericPassword.argtypes = lookup + [
        c.POINTER(size),
        c.POINTER(pointer),
        c.POINTER(pointer),
    ]
    security.SecKeychainItemDelete.argtypes = [pointer]
    security.SecKeychainItemModifyAttributesAndData.argtypes = [
        pointer,
        pointer,
        size,
        c.c_char_p,
    ]
    security.SecKeychainItemFreeContent.argtypes = [pointer, pointer]
    core.CFRelease.argtypes = [pointer]

    def check(status):
        if status:
            raise ValueError(
                f"Schlüsselbundzugriff fehlgeschlagen ({status}). Zugriff erlauben oder Schlüssel manuell eingeben."
            )

    item = c.c_void_p()
    data = c.c_void_p()
    length = c.c_uint32()
    try:
        if operation == "save":
            value = secret.encode("ascii")
            status = security.SecKeychainAddGenericPassword(
                *identity, len(value), value, None
            )
            if status != DUPLICATE:
                check(status)
                return
        read = operation == "read"
        status = security.SecKeychainFindGenericPassword(
            *identity,
            c.byref(length) if read else None,
            c.byref(data) if read else None,
            c.byref(item),
        )
        if status == MISSING:
            if operation == "delete":
                return
            raise MissingKey(
                "Kein Schlüssel im Schlüsselbund gefunden. Bitte erneut eingeben."
            )
        check(status)
        if read:
            if not data.value or not length.value:
                raise ValueError("Schlüssel im Schlüsselbund ist leer.")
            try:
                return c.string_at(data, length.value).decode("ascii")
            except UnicodeDecodeError:
                raise ValueError("Ungültiger Schlüssel. Bitte neu eingeben.") from None
        if operation == "delete":
            check(security.SecKeychainItemDelete(item))
        else:
            check(
                security.SecKeychainItemModifyAttributesAndData(
                    item, None, len(value), value
                )
            )
    finally:
        if data.value:
            security.SecKeychainItemFreeContent(None, data)
        if item.value:
            core.CFRelease.restype = None
            core.CFRelease(item)


def read(port):
    try:
        return _access(port, "read")
    except MissingKey:
        secret = _access(port, "read", service=OLD_SERVICE)
        _access(port, "save", secret)
        if _access(port, "read") == secret:
            _access(port, "delete", service=OLD_SERVICE)
        return secret


def save(port, secret):
    _access(port, "save", secret)


def delete(port):
    _access(port, "delete", service=OLD_SERVICE)
    _access(port, "delete")
