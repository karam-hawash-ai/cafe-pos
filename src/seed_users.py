# -*- coding: utf-8 -*-
"""Seed the 5 default user accounts + role-based permission matrix.

There is no built-in PIN. On the first start every account gets its own random 4-digit
PIN (or POS_PIN_<USERNAME> from the environment, e.g. POS_PIN_ADMIN, if set), and the
list is written once to `first-pins.txt` in the data folder. Change the PINs in
Settings > Users, then delete that file.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from werkzeug.security import generate_password_hash

from src.models import Permission, User

DEFAULT_USERS = [
    {"username": "admin",    "name_ar": "المدير",   "role": "admin"},
    {"username": "cashier1", "name_ar": "كاشير 1",  "role": "cashier"},
    {"username": "cashier2", "name_ar": "كاشير 2",  "role": "cashier"},
    {"username": "waiter1",  "name_ar": "نادل 1",   "role": "waiter"},
    {"username": "waiter2",  "name_ar": "نادل 2",   "role": "waiter"},
]


def _first_pin(username: str) -> str:
    """The PIN from POS_PIN_<USERNAME> if set (4 digits), else a random one."""
    env = os.environ.get("POS_PIN_" + username.upper(), "").strip()
    return env if env.isdigit() and len(env) == 4 else f"{secrets.randbelow(10000):04d}"


def _write_first_pins(pins: dict[str, str]) -> None:
    """Leave the first PINs next to the database, so the owner can log in and change them."""
    from src.database import DB_PATH
    path = Path(DB_PATH).parent / "first-pins.txt"
    lines = ["First PINs. Change them in Settings > Users, then delete this file.", ""]
    lines += [f"{name}: {pin}" for name, pin in pins.items()]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


PERMISSION_KEYS = [
    "take_order",
    "send_to_kitchen",
    "take_payment",
    "void_line",
    "apply_discount",
    "view_reports",
    "edit_items",
    "manage_users",
    "manage_settings",
    "manage_printers",
]

# Default permission matrix. Admin gets everything; cashier handles money;
# waiter takes orders + sends to kitchen but cannot settle payment.
ROLE_DEFAULTS = {
    "admin":   {k: True for k in PERMISSION_KEYS},
    "cashier": {
        "take_order": True, "send_to_kitchen": True, "take_payment": True,
        "void_line": True, "apply_discount": False, "view_reports": False,
        "edit_items": False, "manage_users": False, "manage_settings": False,
        "manage_printers": False,
    },
    "waiter": {
        "take_order": True, "send_to_kitchen": True, "take_payment": False,
        "void_line": False, "apply_discount": False, "view_reports": False,
        "edit_items": False, "manage_users": False, "manage_settings": False,
        "manage_printers": False,
    },
}


def seed_users_and_permissions(session) -> None:
    existing_usernames = {u.username for u in session.query(User).all()}
    new_pins: dict[str, str] = {}
    for u in DEFAULT_USERS:
        if u["username"] in existing_usernames:
            continue
        pin = new_pins[u["username"]] = _first_pin(u["username"])
        session.add(User(
            username=u["username"],
            name_ar=u["name_ar"],
            role=u["role"],
            pin_hash=generate_password_hash(pin),
            active=True,
        ))
    if new_pins:
        _write_first_pins(new_pins)

    existing_perms = {(p.role, p.permission_key) for p in session.query(Permission).all()}
    for role, perms in ROLE_DEFAULTS.items():
        for key, granted in perms.items():
            if (role, key) in existing_perms:
                continue
            session.add(Permission(role=role, permission_key=key, granted=granted))

