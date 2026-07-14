from typing import Any

BOOLEAN_HIDDEN_FLAGS = {
    "showOnAgenda": False,
    "show_on_agenda": False,
    "showAgenda": False,
    "isVisible": False,
    "is_visible": False,
    "visible": False,
    "hidden": True,
    "isHidden": True,
    "is_hidden": True,
    "published": False,
    "isPublished": False,
    "is_published": False,
    "displayOnWebsite": False,
    "showOnWebsite": False,
    "displayOnAgenda": False,
    "restricted": True,
    "isRestricted": True,
    "active": False,
    "isActive": False,
    "isApproved": False,
    "publicly_visible": False,
    "show": False,
}

STRING_HIDDEN_VALUES = {
    "draft",
    "unpublished",
    "hidden",
    "restricted",
    "private",
    "inactive",
    "pending",
    "archived",
    "not_published",
    "not-published",
    "scheduled",
    "declined",
    "waitlisted",
    "rejected",
    "cancelled",
}

STRING_HIDDEN_KEYS = {
    "status",
    "visibility",
    "publishstatus",
    "publish_status",
    "state",
    "publish_state",
}

MAX_FLATTEN_DEPTH = 25
MAX_FLATTEN_FIELDS = 5_000


def detect_hidden_items(probe_results: list) -> list:
    flagged = []

    for result in probe_results:
        if "data" not in result:
            continue
        items = _extract_items(result["data"])
        for item in items:
            if not isinstance(item, dict):
                continue
            hidden_fields = _check_hidden(item)
            if hidden_fields:
                flagged.append(
                    {
                        "endpoint": result.get("endpoint"),
                        "variant": result.get("variant", "original"),
                        "title": _extract_title(item),
                        "id": _extract_id(item),
                        "hidden_fields": hidden_fields,
                        "raw": item,
                    }
                )

    seen = set()
    deduped = []
    for item in flagged:
        key = (item["endpoint"], item["id"], item["title"])
        if key not in seen:
            seen.add(key)
            deduped.append(item)

    return deduped


def _extract_items(data: Any) -> list:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        wrapper_keys = [
            "data",
            "items",
            "sessions",
            "speakers",
            "results",
            "records",
            "agenda",
            "events",
            "presentations",
            "abstracts",
            "schedule",
            "program",
            "talks",
        ]
        for key in wrapper_keys:
            if key in data and isinstance(data[key], list):
                return data[key]
        for v in data.values():
            if isinstance(v, list) and len(v) > 0:
                return v
    return []


def _check_hidden(item: dict) -> dict:
    flat = _flatten(item)
    hidden = {}

    for full_key, value in flat.items():
        base_key = full_key.split(".")[-1]
        if base_key in BOOLEAN_HIDDEN_FLAGS:
            if _matches_boolean_flag(value, BOOLEAN_HIDDEN_FLAGS[base_key]):
                hidden[full_key] = value
        elif base_key.lower() in STRING_HIDDEN_KEYS:
            if str(value).lower() in STRING_HIDDEN_VALUES:
                hidden[full_key] = value

    return hidden


def _flatten(d: dict, prefix: str = "", depth: int = 0) -> dict:
    if depth > MAX_FLATTEN_DEPTH:
        return {}

    result: dict[str, Any] = {}
    for k, v in d.items():
        if len(result) >= MAX_FLATTEN_FIELDS:
            break
        key = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            result.update(_flatten(v, key, depth + 1))
        elif not isinstance(v, (list, dict)):
            result[key] = v
    return result


def _extract_title(item: dict) -> str:
    for key in [
        "title",
        "name",
        "sessionTitle",
        "session_title",
        "label",
        "heading",
        "topic",
        "abstract_title",
        "eventTitle",
        "talk_title",
        "presentation_title",
    ]:
        if key in item and item[key]:
            return str(item[key])[:200]
    return "untitled"


def _extract_id(item: dict) -> str:
    for key in ["id", "Id", "ID", "sessionId", "session_id", "uid", "uuid", "code", "slug"]:
        if key in item:
            return str(item[key])
    return "unknown"


def _matches_boolean_flag(value: Any, hidden_value: bool) -> bool:
    if isinstance(value, bool):
        return value is hidden_value
    if isinstance(value, str):
        normalized = value.strip().casefold()
        hidden_strings = {"true", "1", "yes"} if hidden_value else {"false", "0", "no"}
        return normalized in hidden_strings
    return False
