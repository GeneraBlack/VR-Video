import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, ValidationError

ROOT = Path(__file__).resolve().parents[1] / "v1"
SCHEMAS_DIR = ROOT / "schemas"
FIXTURES_DIR = ROOT / "fixtures"

ALL_SCHEMA_NAMES = [
    "config",
    "catalog",
    "error",
    "server_lists_index",
    "server_lists_page",
    "room_state",
    "subtitles",
]


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _validator(schema_name: str) -> Draft202012Validator:
    schema = _load_json(SCHEMAS_DIR / f"{schema_name}.schema.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


@pytest.mark.parametrize("schema_name", ALL_SCHEMA_NAMES)
def test_all_v1_schemas_are_valid_draft_2020_12_and_allow_additional_props(schema_name: str) -> None:
    schema = _load_json(SCHEMAS_DIR / f"{schema_name}.schema.json")
    Draft202012Validator.check_schema(schema)
    assert schema.get("additionalProperties") is True
    if schema_name != "error":
        assert schema["properties"]["protocolVersion"]["const"] == 1


def test_catalog_additive_fields_validate_and_stay_backwards_compatible() -> None:
    validator = _validator("catalog")
    # Existing v1.0 fixture without new fields MUST still pass
    base = _load_json(FIXTURES_DIR / "catalog.valid.json")
    validator.validate(base)

    # Enriched v1.3-v1.5 catalog item with thumbnails, subtitles, chapters, and skipSegments
    enriched = _load_json(FIXTURES_DIR / "catalog.valid.json")
    enriched["playlists"][0]["items"][0].update(
        {
            "hasThumbnail": True,
            "hasSubtitles": True,
            "chapters": [
                {"t": 0.0, "title": "Intro"},
                {"t": 45.5, "title": "Main Set"},
            ],
            "skipSegments": [[10.0, 22.5], [120.0, 135.2]],
            "futureClientField": "ignored-safely",
        }
    )
    validator.validate(enriched)


def test_catalog_rejects_malformed_chapters_or_skip_segments() -> None:
    validator = _validator("catalog")

    bad_chapters = _load_json(FIXTURES_DIR / "catalog.valid.json")
    bad_chapters["playlists"][0]["items"][0]["chapters"] = [{"t": -5, "title": "Negative"}]
    with pytest.raises(ValidationError):
        validator.validate(bad_chapters)

    bad_skip = _load_json(FIXTURES_DIR / "catalog.valid.json")
    bad_skip["playlists"][0]["items"][0]["skipSegments"] = [[1.0, 2.0, 3.0]]
    with pytest.raises(ValidationError):
        validator.validate(bad_skip)

    bad_thumb_type = _load_json(FIXTURES_DIR / "catalog.valid.json")
    bad_thumb_type["playlists"][0]["items"][0]["hasThumbnail"] = "yes"
    with pytest.raises(ValidationError):
        validator.validate(bad_thumb_type)


def test_server_lists_page_additive_thumbnail_and_subtitle_flags() -> None:
    validator = _validator("server_lists_page")
    payload = {
        "protocolVersion": 1,
        "revision": 3,
        "page": 0,
        "pageSize": 64,
        "totalPages": 1,
        "items": [
            {
                "slot": 0,
                "listId": "movies",
                "title": "Sample Film (2024)",
                "subtitle": "Sci-Fi · 1h 45m",
                "duration": 6300,
                "mediaType": "video",
                "preferredBackend": "auto",
                "sourceUrl": "https://cdn.example.com/Videos/abc/stream.mp4?Static=true",
                "hasThumbnail": True,
                "hasSubtitles": True,
            },
            {
                # Legacy item omitting optional flags MUST remain valid
                "slot": 1,
                "listId": "movies",
                "title": "Legacy Entry",
                "duration": 120,
                "mediaType": "audio",
            },
        ],
    }
    validator.validate(payload)

    payload["items"][0]["hasSubtitles"] = 1
    with pytest.raises(ValidationError):
        validator.validate(payload)


def test_config_additive_feature_flags_and_nested_features() -> None:
    validator = _validator("config")
    # Existing v1.0 fixture MUST still pass
    validator.validate(_load_json(FIXTURES_DIR / "config.valid.json"))

    # Top-level optional flags (v1.7.0: 512 rooms + 512 dynamic slots + suggestedFreeRooms)
    top_level = _load_json(FIXTURES_DIR / "config.valid.json")
    top_level.update(
        {
            "remoteRoomsCount": 512,
            "dynamicSlotCount": 512,
            "suggestedFreeRooms": [0, 42, 511],
            "subtitlesEnabled": True,
            "sponsorBlockEnabled": False,
            "mobileTranscodeEnabled": False,
            "preferredAudioLang": "deu",
        }
    )
    validator.validate(top_level)

    # Nested features object
    nested = _load_json(FIXTURES_DIR / "config.valid.json")
    nested["features"] = {
        "remoteRoomsCount": 512,
        "dynamicSlotCount": 512,
        "subtitlesEnabled": True,
        "sponsorBlockEnabled": True,
        "mobileTranscodeEnabled": True,
        "preferredAudioLang": "auto",
    }
    validator.validate(nested)

    # Reject out-of-range remoteRoomsCount (> 512)
    bad_rooms = _load_json(FIXTURES_DIR / "config.valid.json")
    bad_rooms["remoteRoomsCount"] = 513
    with pytest.raises(ValidationError):
        validator.validate(bad_rooms)

    # Reject out-of-range dynamicSlotCount (> 512)
    bad_dyn = _load_json(FIXTURES_DIR / "config.valid.json")
    bad_dyn["dynamicSlotCount"] = 513
    with pytest.raises(ValidationError):
        validator.validate(bad_dyn)

    # Reject out-of-range suggestedFreeRooms entry (> 511)
    bad_suggested = _load_json(FIXTURES_DIR / "config.valid.json")
    bad_suggested["suggestedFreeRooms"] = [0, 512]
    with pytest.raises(ValidationError):
        validator.validate(bad_suggested)

    # Reject invalid preferredAudioLang
    bad_lang = _load_json(FIXTURES_DIR / "config.valid.json")
    bad_lang["preferredAudioLang"] = "INVALID_999"
    with pytest.raises(ValidationError):
        validator.validate(bad_lang)


def test_room_state_schema_validates_valid_and_rejects_invalid() -> None:
    validator = _validator("room_state")
    valid = {
        "protocolVersion": 1,
        "room": 511,
        "revision": 7,
        "updatedAt": "2026-12-13T10:00:00Z",
        "expiresAt": "2026-12-13T22:00:00Z",
        "maxSlots": 16,
        "pinProtected": False,
        "items": [
            {
                "slot": 0,
                "globalSlot": 8176,
                "dynSlot": 511,
                "seq": 1,
                "title": "Sample Stream",
                "artist": "Creator",
                "duration": 180.5,
                "mediaType": "video",
                "preferredBackend": "auto",
                "submittedBy": "Guest",
                "addedAt": "2026-12-13T10:00:00Z",
                "hasThumbnail": True,
                "hasSubtitles": False,
                "playNow": True,
                "sourceUrl": "https://media.example.com/video.mp4",
            }
        ],
        "extraForwardCompatField": True,
    }
    validator.validate(valid)

    # Out-of-range room id (must be 0..511)
    bad_room = dict(valid, room=512)
    with pytest.raises(ValidationError):
        validator.validate(bad_room)

    # Out-of-range dynSlot id (must be -1..511)
    bad_dyn_slot = dict(valid, items=[dict(valid["items"][0], dynSlot=512)])
    with pytest.raises(ValidationError):
        validator.validate(bad_dyn_slot)

    # Out-of-range slot id (must be 0..15)
    bad_slot = dict(valid, items=[dict(valid["items"][0], slot=16)])
    with pytest.raises(ValidationError):
        validator.validate(bad_slot)

    # Wrong protocol version
    bad_ver = dict(valid, protocolVersion=2)
    with pytest.raises(ValidationError):
        validator.validate(bad_ver)


def test_subtitles_schema_validates_valid_and_rejects_invalid() -> None:
    validator = _validator("subtitles")
    valid = {
        "protocolVersion": 1,
        "lang": "de",
        "label": "Deutsch",
        "source": "jellyfin",
        "truncated": False,
        "cues": [
            [1.25, 4.5, "Hallo Welt"],
            [5.0, 8.2, "Zweite Zeile\nFortsetzung"],
        ],
    }
    validator.validate(valid)

    # Reject wrong tuple length
    bad_tuple = dict(valid, cues=[[1.0, 2.0]])
    with pytest.raises(ValidationError):
        validator.validate(bad_tuple)

    # Reject negative timestamp
    bad_time = dict(valid, cues=[[-0.5, 2.0, "Oops"]])
    with pytest.raises(ValidationError):
        validator.validate(bad_time)

    # Reject empty cue text
    bad_empty = dict(valid, cues=[[0.0, 2.0, ""]])
    with pytest.raises(ValidationError):
        validator.validate(bad_empty)

    # Reject > 2500 cues
    too_many = dict(valid, cues=[[float(i), float(i) + 0.5, "x"] for i in range(2501)])
    with pytest.raises(ValidationError):
        validator.validate(too_many)


def test_v200_additive_config_room_state_and_server_list_kinds() -> None:
    cfg_validator = _validator("config")
    cfg = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg.update(
        {
            "serverVersion": "2.0.0",
            "liveIngestEnabled": True,
            "audioDspEnabled": True,
            "worldProfileSlug": "club-main",
            "profileDefaultServerListId": "navidrome-music",
        }
    )
    cfg_validator.validate(cfg)

    room_validator = _validator("room_state")
    room_state = {
        "protocolVersion": 1,
        "room": 4,
        "revision": 12,
        "updatedAt": "2026-12-13T10:00:00Z",
        "upvoteQueueEnabled": True,
        "autoDjUrl": "https://cdn.example.com/radio.mp3",
        "autoDjTitle": "24/7 Chill Radio",
        "items": [
            {
                "slot": 0,
                "seq": 1,
                "title": "Karaoke Hit",
                "mediaType": "audio",
                "votes": 5,
                "pitchSemitones": -2,
                "playbackSpeed": 1.25,
                "normalizeAudio": True,
                "vocalReduce": True,
            }
        ],
    }
    room_validator.validate(room_state)

    bad_pitch = dict(room_state, items=[dict(room_state["items"][0], pitchSemitones=9)])
    with pytest.raises(ValidationError):
        room_validator.validate(bad_pitch)

    sli_validator = _validator("server_lists_index")
    sli = {
        "protocolVersion": 1,
        "revision": 2,
        "updatedAt": "2026-12-13T10:00:00Z",
        "pageSize": 64,
        "maxSlots": 2048,
        "totalItems": 10,
        "totalPages": 1,
        "lists": [
            {"id": "plex-movies", "title": "Plex Movies", "kind": "plex", "startSlot": 0, "itemCount": 4},
            {"id": "sub-music", "title": "Navidrome", "kind": "subsonic", "startSlot": 8, "itemCount": 6},
        ],
    }
    sli_validator.validate(sli)


def test_v210_additive_room_branding_config_and_room_state() -> None:
    cfg_validator = _validator("config")
    cfg = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg.update(
        {
            "serverVersion": "2.1.0",
            "roomBrandingEnabled": True,
            "roomBrandingRequirePin": False,
        }
    )
    cfg_validator.validate(cfg)

    bad_cfg_enabled = dict(cfg, roomBrandingEnabled="yes")
    with pytest.raises(ValidationError):
        cfg_validator.validate(bad_cfg_enabled)

    bad_cfg_pin = dict(cfg, roomBrandingRequirePin=1)
    with pytest.raises(ValidationError):
        cfg_validator.validate(bad_cfg_pin)

    room_validator = _validator("room_state")
    for mode in ("global", "custom", "none"):
        room_state = {
            "protocolVersion": 1,
            "room": 12,
            "revision": 4,
            "updatedAt": "2026-12-13T10:00:00Z",
            "brandingMode": mode,
            "brandingVersion": "0123456789abcdef" if mode == "custom" else "",
            "brandingSeq": 3,
            "brandingPinTag": "deadbeef",
            "hasRoomBranding": mode == "custom",
            "items": [],
        }
        room_validator.validate(room_state)

    base_state = {
        "protocolVersion": 1,
        "room": 12,
        "revision": 4,
        "updatedAt": "2026-12-13T10:00:00Z",
        "items": [],
    }
    room_validator.validate(base_state)

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, brandingMode="invalid"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, brandingSeq=-1))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, hasRoomBranding="true"))


def test_v220_additive_radio_catalog_and_auto_dj_mode() -> None:
    cfg_validator = _validator("config")
    cfg = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg.update(
        {
            "serverVersion": "2.2.0",
            "publishRadioCatalog": True,
            "radioCatalogTitle": "Web Radio (24/7)",
            "radioCatalogCount": 20,
            "autoDjEnabled": True,
            "autoDjDefaultTitle": "Nightride FM",
        }
    )
    cfg_validator.validate(cfg)

    with pytest.raises(ValidationError):
        cfg_validator.validate(dict(cfg, publishRadioCatalog="yes"))

    with pytest.raises(ValidationError):
        cfg_validator.validate(dict(cfg, radioCatalogCount=-1))

    with pytest.raises(ValidationError):
        cfg_validator.validate(dict(cfg, autoDjEnabled=1))

    room_validator = _validator("room_state")
    for mode in ("global", "custom", "off"):
        room_state = {
            "protocolVersion": 1,
            "room": 7,
            "revision": 2,
            "updatedAt": "2026-12-13T10:00:00Z",
            "autoDjMode": mode,
            "autoDjUrl": "https://stream.nightride.fm/nightride.mp3" if mode == "custom" else "",
            "autoDjTitle": "Nightride FM" if mode == "custom" else "",
            "autoDjActive": mode != "off",
            "autoDjEffectiveTitle": "Nightride FM" if mode != "off" else "",
            "items": [],
        }
        room_validator.validate(room_state)

    # Backwards-compatible legacy payload without v2.2.0 fields MUST remain valid
    base_state = {
        "protocolVersion": 1,
        "room": 7,
        "revision": 2,
        "updatedAt": "2026-12-13T10:00:00Z",
        "items": [],
    }
    room_validator.validate(base_state)

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, autoDjMode="invalid"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, autoDjActive="yes"))


def test_v240_additive_fast_sync_defaults_and_prewarm_config() -> None:
    cfg_validator = _validator("config")
    # Legacy v1.0 fixture MUST still pass
    cfg_validator.validate(_load_json(FIXTURES_DIR / "config.valid.json"))

    cfg = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg["serverVersion"] = "2.4.0"
    cfg["defaults"]["syncIntervalSeconds"] = 2.0
    cfg["defaults"]["syncDriftThresholdSeconds"] = 1.0
    cfg["crossPlatformPrewarmEnabled"] = True
    cfg_validator.validate(cfg)

    # Lower bound 0.4s MUST be accepted; below 0.4s MUST be rejected
    cfg_min = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg_min["defaults"]["syncDriftThresholdSeconds"] = 0.4
    cfg_min["crossPlatformPrewarmEnabled"] = False
    cfg_validator.validate(cfg_min)

    cfg_too_low = _load_json(FIXTURES_DIR / "config.valid.json")
    cfg_too_low["defaults"]["syncDriftThresholdSeconds"] = 0.39
    with pytest.raises(ValidationError):
        cfg_validator.validate(cfg_too_low)

    with pytest.raises(ValidationError):
        cfg_validator.validate(dict(cfg, crossPlatformPrewarmEnabled="yes"))


def test_v260_additive_branding_atlas_and_venue_theme() -> None:
    room_validator = _validator("room_state")
    base_state = {
        "protocolVersion": 1,
        "room": 5,
        "revision": 1,
        "updatedAt": "2026-12-15T12:00:00Z",
        "items": [],
    }
    # Legacy room_state without v2.6.0 fields MUST remain valid
    room_validator.validate(base_state)

    for layout in ("single", "atlas2048"):
        for venue_mode in ("default", "club", "bar", "cinema", "karaoke", "panel", "expo"):
            state = dict(
                base_state,
                brandingMode="custom",
                brandingLayout=layout,
                venueMode=venue_mode,
                brandColorA="#00E5FF",
                brandColorB="#FF1FAD",
                eventTitle="VR-Video Live Showcase",
                eventTicker="Scan QR to customize Logo, Poster, Banner and Venue Theme!",
            )
            room_validator.validate(state)

    # Empty hex strings are valid
    room_validator.validate(dict(base_state, brandColorA="", brandColorB=""))

    # Invalid enum / pattern / length rejections
    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, brandingLayout="atlas4096"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, venueMode="stadium"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, brandColorA="00E5FF"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, brandColorB="#ZZZZZZ"))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, eventTitle="x" * 81))

    with pytest.raises(ValidationError):
        room_validator.validate(dict(base_state, eventTicker="x" * 161))
