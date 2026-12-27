"""Prepare a cargo-deny config for this CI job. Local audits stay strict."""

from collections import defaultdict
from pathlib import Path
import tomllib


REGISTRY = "registry+https://github.com/rust-lang/crates.io-index"
ZBUS = "zbus 5.19.0"
CHECKSUM = "5db4be7c075cb421e4b7ee645541604239bd243ba7c357511f4ff3a74b555907"

# Review again when any of these Linux accessibility or portal paths changes.
# cargo-deny checks direct parents. Also guard the paths back to GPUI here.
PARENTS = {
    ZBUS: {
        "accesskit_unix 0.22.1", "accesskit_unix 0.24.2", "ashpd 0.13.13",
        "atspi-common 0.13.0", "atspi-proxies 0.13.0",
    },
    "atspi-common 0.13.0": {
        "accesskit_atspi_common 0.19.1", "accesskit_atspi_common 0.21.2",
        "atspi 0.29.0", "atspi-proxies 0.13.0",
    },
    "atspi-proxies 0.13.0": {"atspi 0.29.0"},
    "atspi 0.29.0": {"accesskit_unix 0.22.1", "accesskit_unix 0.24.2"},
    "accesskit_atspi_common 0.19.1": {"accesskit_unix 0.22.1"},
    "accesskit_atspi_common 0.21.2": {"accesskit_unix 0.24.2"},
    "accesskit_unix 0.22.1": {"gpui_platform_linux 0.3.0"},
    "accesskit_unix 0.24.2": {"gpui-fast-linux 0.1.23"},
    "ashpd 0.13.13": {"gpui_platform_linux 0.3.0", "gpui-base 1.0.0"},
}


def reviewed_paths(packages):
    by_id = defaultdict(list)
    parents = defaultdict(set)
    for package in packages:
        key = f"{package['name']} {package['version']}"
        by_id[key].append(package)
        for dependency in package.get("dependencies", []):
            parents[dependency].add(key)

    # Fall back to the standard audit on removal, rollback, or any new copy.
    if {key for key in by_id if key.startswith("zbus ")} != {ZBUS, "zbus 6.9.0"}:
        return False
    reviewed = set(PARENTS).union(*PARENTS.values(), {"zbus 6.9.0"})
    for key in reviewed:
        if len(by_id[key]) != 1 or by_id[key][0].get("source") != REGISTRY:
            return False
    if by_id[ZBUS][0].get("checksum") != CHECKSUM:
        return False
    for key, expected in PARENTS.items():
        # Cargo omits the version only for unambiguous package names.
        if parents[key] | parents[key.split()[0]] != expected:
            return False
    return True


def policy(original, packages):
    if not reviewed_paths(packages):
        return original
    # The optional gpui-fast path is locked but absent from the current
    # all-features graph. Its activation must trigger a fresh review.
    active = PARENTS[ZBUS] - {"accesskit_unix 0.24.2"}
    allow = ", ".join(f'"{key.replace(" ", "@")}"' for key in sorted(active))
    return original + f"""
[[advisories.ignore]]
id = "RUSTSEC-2026-0724"
allow = [{allow}]
expiry = "2027-01-26"
reason = "Remove when GPUI can use patched Zbus for AT-SPI and portals (https://github.com/AccessKit/accesskit/issues/927)."
"""


if __name__ == "__main__":
    original = Path("deny.toml").read_text(encoding="utf-8")
    packages = tomllib.loads(Path("Cargo.lock").read_text(encoding="utf-8"))["package"]
    config = policy(original, packages)
    if config != original:
        print("::warning::RUSTSEC-2026-0724 still affects Zbus 5.19.0 on Linux. "
              "D-Bus access may be lost through the GPUI accessibility and portal paths. "
              "Temporary exception expires 2027-01-26.")
    with Path("deny.ci.toml").open("x", encoding="utf-8") as output:
        output.write(config)
