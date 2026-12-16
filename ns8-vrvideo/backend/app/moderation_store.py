from __future__ import annotations

import json
import os
import secrets
import tempfile
from pathlib import Path
from typing import Any, Literal

from .community import sanitize_text
from .models import ModerationMatchMode, utc_now_iso

MAX_LEAD_STAFF = 32
MAX_STAFF = 64
MAX_VIP_AUTO_APPROVE = 64
MAX_BLOCKED_USERS = 128
MAX_ADMIN_ROOM_STAFF = 32
MAX_MOD_NAME_LEN = 64
MAX_HASH_SALT_LEN = 64
MAX_SHUTDOWN_MESSAGE_LEN = 160

POLICY_TOGGLE_KEYS: tuple[str, ...] = (
    "spawnProtectionDefault",
    "controlBoothStaffOnlyDefault",
    "masterFallbackAllowed",
    "allowLocalPinUnlock",
)

DEFAULT_MODERATION_POLICY: dict[str, Any] = {
    "spawnProtectionDefault": False,
    "controlBoothStaffOnlyDefault": True,
    "masterFallbackAllowed": True,
    "allowLocalPinUnlock": True,
    "worldShutdown": False,
    "shutdownMessage": "",
}

_UNSET = object()


class ModerationError(RuntimeError):
    """Raised on invalid remote moderation configuration or input."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def compute_moderation_identity_hash(display_name: str, hash_salt: str = "") -> str:
    """Compute Dual-FNV-1a-32 16-hex token matching C# VRVideoRules.ComputeModerationIdentityHash bit-for-bit."""
    normalized = (display_name or "").strip().lower()
    if not normalized:
        return ""
    salt = (hash_salt or "").strip()

    h1 = 0x811C9DC5
    for byte in f"{salt}:{normalized}".encode("utf-8"):
        h1 = ((h1 ^ byte) * 0x01000193) & 0xFFFFFFFF

    h2 = 0xDEADBEEF
    for byte in f"{normalized}#{salt}".encode("utf-8"):
        h2 = ((h2 ^ byte) * 0x9E3779B1) & 0xFFFFFFFF

    return f"{h1:08x}{h2:08x}"


def normalize_match_mode(value: Any, *, default: ModerationMatchMode = "hash") -> ModerationMatchMode:
    if value is None:
        return default
    clean = str(value).strip().lower()
    if not clean:
        return default
    if clean not in ("hash", "plain"):
        raise ModerationError("matchMode must be 'hash' or 'plain'.", status_code=400)
    return clean  # type: ignore[return-value]


def normalize_hash_salt(value: Any) -> str:
    if value is None:
        return ""
    return sanitize_text(str(value), MAX_HASH_SALT_LEN)


def normalize_moderation_names(raw: Any, *, max_items: int) -> list[str]:
    """Normalize display name list (accepts list/tuple/set or newline-delimited string), deduplicated case-insensitively."""
    if raw is None:
        return []
    if isinstance(raw, str):
        candidates = raw.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    elif isinstance(raw, (list, tuple, set)):
        candidates = list(raw)
    else:
        raise ModerationError("Moderation name list must be an array of strings or newline-separated text.", status_code=400)

    out: list[str] = []
    seen: set[str] = set()
    for item in candidates:
        if item is None:
            continue
        clean = sanitize_text(str(item), MAX_MOD_NAME_LEN)
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= max_items:
            break
    return out


def merge_name_lists(primary: list[str], secondary: list[str], *, max_items: int) -> list[str]:
    """Union two display name lists preserving order and deduplicating case-insensitively."""
    out: list[str] = []
    seen: set[str] = set()
    for name in [*primary, *secondary]:
        clean = sanitize_text(str(name or ""), MAX_MOD_NAME_LEN)
        if not clean:
            continue
        key = clean.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(clean)
        if len(out) >= max_items:
            break
    return out


def encode_moderation_tokens(
    names: list[str],
    *,
    match_mode: ModerationMatchMode,
    hash_salt: str,
    max_items: int,
) -> list[str]:
    """Encode plaintext display names to Dual-FNV-1a-32 hex hashes (in 'hash' mode) or normalized plain names."""
    out: list[str] = []
    seen: set[str] = set()
    for raw_name in names:
        clean = sanitize_text(str(raw_name or ""), MAX_MOD_NAME_LEN)
        if not clean:
            continue
        token = (
            compute_moderation_identity_hash(clean, hash_salt)
            if match_mode == "hash"
            else clean
        )
        if not token:
            continue
        key = token.lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(token)
        if len(out) >= max_items:
            break
    return out


def _atomic_write_json(target: Path, payload: dict[str, Any], *, prefix: str) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(payload, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    fd, tmp_name = tempfile.mkstemp(dir=str(target.parent), prefix=prefix, suffix=".json")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
        os.replace(tmp_name, target)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _parse_policy_toggle(value: Any, *, allow_none: bool) -> bool | None:
    if value is None:
        return None if allow_none else False
    if isinstance(value, str):
        low = value.strip().lower()
        if low in ("", "inherit", "null", "none"):
            return None if allow_none else False
        if low in ("true", "1", "yes", "on"):
            return True
        if low in ("false", "0", "no", "off"):
            return False
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return bool(value)
    raise ModerationError("Policy toggle must be a boolean (or null/inherit on profile).", status_code=400)


class DiskModerationStore:
    """Atomic JSON persistence for Global or World Profile remote moderation & kill-switch policy."""

    def __init__(
        self,
        store_path: Path,
        *,
        is_profile: bool = False,
        default_salt_prefix: str = "vrv",
    ) -> None:
        self.store_path = store_path
        self.is_profile = bool(is_profile)
        clean_prefix = "".join(ch for ch in (default_salt_prefix or "vrv").lower() if ch.isalnum() or ch in ("_", "-"))[:16]
        self.default_salt_prefix = clean_prefix or "vrv"

    def _default_policy(self) -> dict[str, Any]:
        if self.is_profile:
            return {
                "spawnProtectionDefault": None,
                "controlBoothStaffOnlyDefault": None,
                "masterFallbackAllowed": None,
                "allowLocalPinUnlock": None,
                "worldShutdown": False,
                "shutdownMessage": "",
            }
        return dict(DEFAULT_MODERATION_POLICY)

    def _default_state(self) -> dict[str, Any]:
        return {
            "version": 1,
            "revision": 0,
            "inheritGlobal": True if self.is_profile else False,
            "matchMode": "hash",
            "hashSalt": "",
            "policy": self._default_policy(),
            "leadStaff": [],
            "staff": [],
            "vipAutoApprove": [],
            "blockedUsers": [],
            "updatedAt": "",
        }

    def _read_raw(self) -> dict[str, Any]:
        defaults = self._default_state()
        if not self.store_path.is_file():
            return defaults
        try:
            raw = json.loads(self.store_path.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            return defaults
        if not isinstance(raw, dict):
            return defaults

        try:
            revision = max(0, int(raw.get("revision", 0) or 0))
        except (TypeError, ValueError):
            revision = 0

        inherit_global = bool(raw.get("inheritGlobal", True)) if self.is_profile else False
        try:
            match_mode = normalize_match_mode(raw.get("matchMode", "hash"))
        except ModerationError:
            match_mode = "hash"
        hash_salt = normalize_hash_salt(raw.get("hashSalt", ""))

        raw_policy = raw.get("policy")
        policy = self._default_policy()
        if isinstance(raw_policy, dict):
            for key in POLICY_TOGGLE_KEYS:
                if key in raw_policy:
                    try:
                        parsed = _parse_policy_toggle(raw_policy[key], allow_none=self.is_profile)
                    except ModerationError:
                        parsed = policy[key]
                    if parsed is None and not self.is_profile:
                        parsed = DEFAULT_MODERATION_POLICY[key]
                    policy[key] = parsed
            policy["worldShutdown"] = bool(raw_policy.get("worldShutdown", False))
            policy["shutdownMessage"] = sanitize_text(
                str(raw_policy.get("shutdownMessage", "") or ""),
                MAX_SHUTDOWN_MESSAGE_LEN,
            )

        def _safe_names(val: Any, limit: int) -> list[str]:
            try:
                return normalize_moderation_names(val, max_items=limit)
            except ModerationError:
                return []

        return {
            "version": 1,
            "revision": revision,
            "inheritGlobal": inherit_global,
            "matchMode": match_mode,
            "hashSalt": hash_salt,
            "policy": policy,
            "leadStaff": _safe_names(raw.get("leadStaff"), MAX_LEAD_STAFF),
            "staff": _safe_names(raw.get("staff"), MAX_STAFF),
            "vipAutoApprove": _safe_names(raw.get("vipAutoApprove"), MAX_VIP_AUTO_APPROVE),
            "blockedUsers": _safe_names(raw.get("blockedUsers"), MAX_BLOCKED_USERS),
            "updatedAt": str(raw.get("updatedAt", "") or "").strip(),
        }

    def get_admin_state(self) -> dict[str, Any]:
        """Return stored moderation state (with plaintext display names) for Cockpit UI."""
        data = self._read_raw()
        data.pop("version", None)
        return data

    def save(
        self,
        *,
        inherit_global: bool | None = None,
        match_mode: Any = _UNSET,
        hash_salt: Any = _UNSET,
        policy: dict[str, Any] | None = None,
        lead_staff: Any = _UNSET,
        staff: Any = _UNSET,
        vip_auto_approve: Any = _UNSET,
        blocked_users: Any = _UNSET,
    ) -> dict[str, Any]:
        """Validate, update, increment revision, and atomically write moderation.json."""
        current = self._read_raw()

        next_inherit = (
            bool(inherit_global)
            if (self.is_profile and inherit_global is not None)
            else current["inheritGlobal"]
        )
        next_match_mode: ModerationMatchMode = (
            normalize_match_mode(match_mode, default=current["matchMode"])
            if match_mode is not _UNSET
            else current["matchMode"]
        )
        next_salt = (
            normalize_hash_salt(hash_salt)
            if hash_salt is not _UNSET
            else current["hashSalt"]
        )

        next_policy = dict(current["policy"])
        if policy is not None:
            if not isinstance(policy, dict):
                raise ModerationError("policy must be an object.", status_code=400)
            for key in POLICY_TOGGLE_KEYS:
                if key in policy:
                    parsed = _parse_policy_toggle(policy[key], allow_none=self.is_profile)
                    if parsed is None and not self.is_profile:
                        parsed = DEFAULT_MODERATION_POLICY[key]
                    next_policy[key] = parsed
            if "worldShutdown" in policy and policy["worldShutdown"] is not None:
                next_policy["worldShutdown"] = bool(policy["worldShutdown"])
            if "shutdownMessage" in policy and policy["shutdownMessage"] is not None:
                next_policy["shutdownMessage"] = sanitize_text(
                    str(policy["shutdownMessage"]),
                    MAX_SHUTDOWN_MESSAGE_LEN,
                )

        next_lead = (
            normalize_moderation_names(lead_staff, max_items=MAX_LEAD_STAFF)
            if lead_staff is not _UNSET
            else list(current["leadStaff"])
        )
        next_staff = (
            normalize_moderation_names(staff, max_items=MAX_STAFF)
            if staff is not _UNSET
            else list(current["staff"])
        )
        next_vip = (
            normalize_moderation_names(vip_auto_approve, max_items=MAX_VIP_AUTO_APPROVE)
            if vip_auto_approve is not _UNSET
            else list(current["vipAutoApprove"])
        )
        next_blocked = (
            normalize_moderation_names(blocked_users, max_items=MAX_BLOCKED_USERS)
            if blocked_users is not _UNSET
            else list(current["blockedUsers"])
        )

        if next_match_mode == "hash" and not next_salt:
            next_salt = f"{self.default_salt_prefix}_{secrets.token_hex(4)}"

        next_payload = {
            "version": 1,
            "revision": int(current["revision"]) + 1,
            "inheritGlobal": next_inherit,
            "matchMode": next_match_mode,
            "hashSalt": next_salt,
            "policy": next_policy,
            "leadStaff": next_lead,
            "staff": next_staff,
            "vipAutoApprove": next_vip,
            "blockedUsers": next_blocked,
            "updatedAt": utc_now_iso(),
        }
        _atomic_write_json(self.store_path, next_payload, prefix=".tmp-moderation-")
        return self.get_admin_state()

    def clear(self) -> dict[str, Any]:
        """Reset all moderation lists & policies to defaults while keeping revision monotonic."""
        current = self._read_raw()
        next_payload = self._default_state()
        next_payload["revision"] = int(current["revision"]) + 1
        next_payload["updatedAt"] = utc_now_iso()
        _atomic_write_json(self.store_path, next_payload, prefix=".tmp-moderation-")
        return self.get_admin_state()


def resolve_effective_moderation(
    global_store: DiskModerationStore,
    profile_store: DiskModerationStore | None = None,
    *,
    profile_slug: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Resolve 3-tier moderation inheritance (Profile -> Global -> Safe Default).

    Returns `(effective_admin_plaintext, public_config_moderation_block)`.
    """
    g = global_store.get_admin_state()

    if profile_store is None:
        match_mode: ModerationMatchMode = g["matchMode"]
        has_any_names = bool(
            g["leadStaff"] or g["staff"] or g["vipAutoApprove"] or g["blockedUsers"]
        )
        salt = g["hashSalt"] or ("vrv_global" if (match_mode == "hash" and has_any_names) else "")
        eff_policy = {
            "spawnProtectionDefault": bool(g["policy"]["spawnProtectionDefault"]),
            "controlBoothStaffOnlyDefault": bool(g["policy"]["controlBoothStaffOnlyDefault"]),
            "masterFallbackAllowed": bool(g["policy"]["masterFallbackAllowed"]),
            "allowLocalPinUnlock": bool(g["policy"]["allowLocalPinUnlock"]),
            "worldShutdown": bool(g["policy"]["worldShutdown"]),
            "shutdownMessage": str(g["policy"]["shutdownMessage"] or ""),
        }
        admin_eff = {
            "revision": int(g["revision"]),
            "inheritGlobal": False,
            "matchMode": match_mode,
            "hashSalt": salt if match_mode == "hash" else "",
            "policy": eff_policy,
            "leadStaff": list(g["leadStaff"]),
            "staff": list(g["staff"]),
            "vipAutoApprove": list(g["vipAutoApprove"]),
            "blockedUsers": list(g["blockedUsers"]),
        }
    else:
        p = profile_store.get_admin_state()
        inherit = bool(p["inheritGlobal"])
        eff_rev = (int(g["revision"]) + int(p["revision"])) if inherit else int(p["revision"])

        if int(p["revision"]) > 0 or not inherit:
            match_mode = p["matchMode"]
        else:
            match_mode = g["matchMode"]

        if inherit:
            eff_lead = merge_name_lists(g["leadStaff"], p["leadStaff"], max_items=MAX_LEAD_STAFF)
            eff_staff = merge_name_lists(g["staff"], p["staff"], max_items=MAX_STAFF)
            eff_vip = merge_name_lists(g["vipAutoApprove"], p["vipAutoApprove"], max_items=MAX_VIP_AUTO_APPROVE)
            eff_blocked = merge_name_lists(g["blockedUsers"], p["blockedUsers"], max_items=MAX_BLOCKED_USERS)
        else:
            eff_lead = list(p["leadStaff"])
            eff_staff = list(p["staff"])
            eff_vip = list(p["vipAutoApprove"])
            eff_blocked = list(p["blockedUsers"])

        has_any_names = bool(eff_lead or eff_staff or eff_vip or eff_blocked)
        salt = p["hashSalt"] or (g["hashSalt"] if inherit else "")
        if match_mode == "hash" and not salt and has_any_names:
            slug_part = "".join(ch for ch in (profile_slug or "prof").lower() if ch.isalnum())[:8] or "prof"
            salt = f"vrv_{slug_part}"

        eff_policy = {}
        for key in POLICY_TOGGLE_KEYS:
            p_val = p["policy"].get(key)
            if p_val is None:
                eff_policy[key] = bool(g["policy"][key]) if inherit else bool(DEFAULT_MODERATION_POLICY[key])
            else:
                eff_policy[key] = bool(p_val)

        g_shut = bool(inherit and g["policy"]["worldShutdown"])
        p_shut = bool(p["policy"]["worldShutdown"])
        eff_policy["worldShutdown"] = bool(p_shut or g_shut)
        p_msg = str(p["policy"].get("shutdownMessage") or "")
        g_msg = str(g["policy"].get("shutdownMessage") or "") if inherit else ""
        if p_shut and p_msg:
            eff_policy["shutdownMessage"] = p_msg
        elif g_shut and g_msg:
            eff_policy["shutdownMessage"] = g_msg
        else:
            eff_policy["shutdownMessage"] = p_msg or g_msg

        admin_eff = {
            "revision": eff_rev,
            "inheritGlobal": inherit,
            "matchMode": match_mode,
            "hashSalt": salt if match_mode == "hash" else "",
            "policy": eff_policy,
            "leadStaff": eff_lead,
            "staff": eff_staff,
            "vipAutoApprove": eff_vip,
            "blockedUsers": eff_blocked,
        }

    eff_salt = admin_eff["hashSalt"]
    eff_mode: ModerationMatchMode = admin_eff["matchMode"]
    public_config = {
        "revision": admin_eff["revision"],
        "matchMode": eff_mode,
        "hashSalt": eff_salt if eff_mode == "hash" else "",
        "policy": dict(admin_eff["policy"]),
        "leadStaff": encode_moderation_tokens(
            admin_eff["leadStaff"],
            match_mode=eff_mode,
            hash_salt=eff_salt,
            max_items=MAX_LEAD_STAFF,
        ),
        "staff": encode_moderation_tokens(
            admin_eff["staff"],
            match_mode=eff_mode,
            hash_salt=eff_salt,
            max_items=MAX_STAFF,
        ),
        "vipAutoApprove": encode_moderation_tokens(
            admin_eff["vipAutoApprove"],
            match_mode=eff_mode,
            hash_salt=eff_salt,
            max_items=MAX_VIP_AUTO_APPROVE,
        ),
        "blockedUsers": encode_moderation_tokens(
            admin_eff["blockedUsers"],
            match_mode=eff_mode,
            hash_salt=eff_salt,
            max_items=MAX_BLOCKED_USERS,
        ),
    }
    return admin_eff, public_config
