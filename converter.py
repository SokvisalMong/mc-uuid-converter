#!/usr/bin/env python3
import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Dict, List, Tuple


SERVER_ROOT = Path(".").resolve()


def offline_uuid_from_name(name: str) -> uuid.UUID:
    """
    Compute the exact offline-mode UUID for a given player name,
    matching Minecraft's UUID.nameUUIDFromBytes(
        ("OfflinePlayer:" + name).getBytes(StandardCharsets.UTF_8)
    ).
    """
    base = ("OfflinePlayer:" + name).encode("utf-8")

    # MD5 as in UUID v3
    md5_bytes = hashlib.md5(base).digest()
    b = bytearray(md5_bytes)

    # Set version to 3 (name-based MD5)
    b[6] = (b[6] & 0x0F) | 0x30
    # Set variant to IETF
    b[8] = (b[8] & 0x3F) | 0x80

    return uuid.UUID(bytes=bytes(b))


def dashed_to_nodash(u: str) -> str:
    return u.replace("-", "")


def load_usercache_mappings(usercache_path: Path) -> List[Dict[str, str]]:
    """
    Load usercache.json and build a list of mapping dicts:
    {name, online_dashed, online_nodash, offline_dashed, offline_nodash}
    Skips entries where the uuid already matches the offline uuid.
    """
    if not usercache_path.is_file():
        raise FileNotFoundError(f"usercache.json not found at {usercache_path}")

    with usercache_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("usercache.json must contain a list of entries")

    mappings: List[Dict[str, str]] = []

    for entry in data:
        name = entry.get("name")
        online_dashed = entry.get("uuid")
        if not name or not online_dashed:
            continue

        offline_uuid_obj = offline_uuid_from_name(name)
        offline_dashed = str(offline_uuid_obj)

        # If this entry is already using the offline UUID, skip it as "online" source
        if online_dashed == offline_dashed:
            continue

        mappings.append(
            {
                "name": name,
                "online_dashed": online_dashed,
                "online_nodash": dashed_to_nodash(online_dashed),
                "offline_dashed": offline_dashed,
                "offline_nodash": dashed_to_nodash(offline_dashed),
            }
        )

    return mappings


def process_single_file(path: Path, mappings: List[Dict[str, str]]):
    """
    For a single file:
      - Rename it if its filename contains any online UUID (dashed or nodash),
        overwriting any existing offline file name.
      - Replace contents: online -> offline (dashed + nodash) for all players.
    """
    if not path.is_file():
        return

    original_path = path

    # 1) Possibly rename based on filename
    name = path.name
    new_name = name

    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        f_d = m["offline_dashed"]
        f_n = m["offline_nodash"]

        if o_d in new_name:
            new_name = new_name.replace(o_d, f_d)
        if o_n in new_name:
            new_name = new_name.replace(o_n, f_n)

    if new_name != name:
        dst = path.with_name(new_name)
        if dst.exists():
            print(f"  [OVERWRITE] {dst} (removing existing offline file)")
            dst.unlink()
        print(f"  [RENAME] {path} -> {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dst))
        path = dst  # from now on, operate on the new name

    # 2) Replace contents
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        print(f"  [WARN] Could not read {path}: {e}")
        return

    original_text = text

    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        f_d = m["offline_dashed"]
        f_n = m["offline_nodash"]

        if o_d in text:
            text = text.replace(o_d, f_d)
        if o_n in text:
            text = text.replace(o_n, f_n)

    if text != original_text:
        try:
            path.write_text(text, encoding="utf-8")
            print(f"  [UPDATED] {path}")
        except Exception as e:
            print(f"  [ERROR] Could not write {path}: {e}")


def main():
    print(f"Server root: {SERVER_ROOT}")

    usercache_path = SERVER_ROOT / "usercache.json"
    world_dir = SERVER_ROOT / "world"

    # Load mappings from usercache.json
    print(f"Loading usercache from {usercache_path}")
    try:
        mappings = load_usercache_mappings(usercache_path)
    except Exception as e:
        print(f"ERROR loading usercache.json: {e}")
        return

    if not mappings:
        print("No online -> offline mappings found (maybe everyone is already offline?).")
        return

    print(f"Found {len(mappings)} player mappings from usercache.json.")
    for m in mappings:
        print(
            f"  {m['name']}: {m['online_dashed']} -> {m['offline_dashed']} "
            f"(nodash {m['online_nodash']} -> {m['offline_nodash']})"
        )
    print()

    if not world_dir.is_dir():
        print(f"ERROR: world directory not found at {world_dir}")
        return

    # Process every file under world/, once, applying all mappings
    print(f"Processing files under {world_dir} ...")
    all_files = sorted(p for p in world_dir.rglob("*") if p.is_file())
    print(f"Total files: {len(all_files)}\n")

    for path in all_files:
        process_single_file(path, mappings)

    print("\nDone processing all files.")

    # Optional: quick summary check
    print("\nQuick sanity check (old UUIDs should not appear anymore):")
    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        print(f"  Checking {m['name']} ...")
        # Just print the grep commands for the user to run manually if desired
        print(f"    grep -RIn '{o_d}' world || echo 'no dashed matches'")
        print(f"    grep -RIn '{o_n}' world || echo 'no nodash matches'")
    print("\nYou can now start the server in offline mode and test.")


if __name__ == "__main__":
    main()#!/usr/bin/env python3
import hashlib
import json
import shutil
import uuid
from pathlib import Path
from typing import Dict, List, Tuple


SERVER_ROOT = Path(".").resolve()


def offline_uuid_from_name(name: str) -> uuid.UUID:
    """
    Compute the exact offline-mode UUID for a given player name,
    matching Minecraft's UUID.nameUUIDFromBytes(
        ("OfflinePlayer:" + name).getBytes(StandardCharsets.UTF_8)
    ).
    """
    base = ("OfflinePlayer:" + name).encode("utf-8")

    # MD5 as in UUID v3
    md5_bytes = hashlib.md5(base).digest()
    b = bytearray(md5_bytes)

    # Set version to 3 (name-based MD5)
    b[6] = (b[6] & 0x0F) | 0x30
    # Set variant to IETF
    b[8] = (b[8] & 0x3F) | 0x80

    return uuid.UUID(bytes=bytes(b))


def dashed_to_nodash(u: str) -> str:
    return u.replace("-", "")


def load_usercache_mappings(usercache_path: Path) -> List[Dict[str, str]]:
    """
    Load usercache.json and build a list of mapping dicts:
    {name, online_dashed, online_nodash, offline_dashed, offline_nodash}
    Skips entries where the uuid already matches the offline uuid.
    """
    if not usercache_path.is_file():
        raise FileNotFoundError(f"usercache.json not found at {usercache_path}")

    with usercache_path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    if not isinstance(data, list):
        raise ValueError("usercache.json must contain a list of entries")

    mappings: List[Dict[str, str]] = []

    for entry in data:
        name = entry.get("name")
        online_dashed = entry.get("uuid")
        if not name or not online_dashed:
            continue

        offline_uuid_obj = offline_uuid_from_name(name)
        offline_dashed = str(offline_uuid_obj)

        # If this entry is already using the offline UUID, skip it as "online" source
        if online_dashed == offline_dashed:
            continue

        mappings.append(
            {
                "name": name,
                "online_dashed": online_dashed,
                "online_nodash": dashed_to_nodash(online_dashed),
                "offline_dashed": offline_dashed,
                "offline_nodash": dashed_to_nodash(offline_dashed),
            }
        )

    return mappings


def process_single_file(path: Path, mappings: List[Dict[str, str]]):
    """
    For a single file:
      - Rename it if its filename contains any online UUID (dashed or nodash),
        overwriting any existing offline file name.
      - Replace contents: online -> offline (dashed + nodash) for all players.
    """
    if not path.is_file():
        return

    original_path = path

    # 1) Possibly rename based on filename
    name = path.name
    new_name = name

    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        f_d = m["offline_dashed"]
        f_n = m["offline_nodash"]

        if o_d in new_name:
            new_name = new_name.replace(o_d, f_d)
        if o_n in new_name:
            new_name = new_name.replace(o_n, f_n)

    if new_name != name:
        dst = path.with_name(new_name)
        if dst.exists():
            print(f"  [OVERWRITE] {dst} (removing existing offline file)")
            dst.unlink()
        print(f"  [RENAME] {path} -> {dst}")
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(path), str(dst))
        path = dst  # from now on, operate on the new name

    # 2) Replace contents
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception as e:
        print(f"  [WARN] Could not read {path}: {e}")
        return

    original_text = text

    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        f_d = m["offline_dashed"]
        f_n = m["offline_nodash"]

        if o_d in text:
            text = text.replace(o_d, f_d)
        if o_n in text:
            text = text.replace(o_n, f_n)

    if text != original_text:
        try:
            path.write_text(text, encoding="utf-8")
            print(f"  [UPDATED] {path}")
        except Exception as e:
            print(f"  [ERROR] Could not write {path}: {e}")


def main():
    print(f"Server root: {SERVER_ROOT}")

    usercache_path = SERVER_ROOT / "usercache.json"
    world_dir = SERVER_ROOT / "world"

    # Load mappings from usercache.json
    print(f"Loading usercache from {usercache_path}")
    try:
        mappings = load_usercache_mappings(usercache_path)
    except Exception as e:
        print(f"ERROR loading usercache.json: {e}")
        return

    if not mappings:
        print("No online -> offline mappings found (maybe everyone is already offline?).")
        return

    print(f"Found {len(mappings)} player mappings from usercache.json.")
    for m in mappings:
        print(
            f"  {m['name']}: {m['online_dashed']} -> {m['offline_dashed']} "
            f"(nodash {m['online_nodash']} -> {m['offline_nodash']})"
        )
    print()

    if not world_dir.is_dir():
        print(f"ERROR: world directory not found at {world_dir}")
        return

    # Process every file under world/, once, applying all mappings
    print(f"Processing files under {world_dir} ...")
    all_files = sorted(p for p in world_dir.rglob("*") if p.is_file())
    print(f"Total files: {len(all_files)}\n")

    for path in all_files:
        process_single_file(path, mappings)

    print("\nDone processing all files.")

    # Optional: quick summary check
    print("\nQuick sanity check (old UUIDs should not appear anymore):")
    for m in mappings:
        o_d = m["online_dashed"]
        o_n = m["online_nodash"]
        print(f"  Checking {m['name']} ...")
        # Just print the grep commands for the user to run manually if desired
        print(f"    grep -RIn '{o_d}' world || echo 'no dashed matches'")
        print(f"    grep -RIn '{o_n}' world || echo 'no nodash matches'")
    print("\nYou can now start the server in offline mode and test.")


if __name__ == "__main__":
    main()