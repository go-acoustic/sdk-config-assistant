#!/usr/bin/env python3
"""Where this skill keeps its files, in Claude Cowork and in Claude Code.

Every profile, analytics sidecar and generated SDK Config lives under one folder,
the "storage root". Snippets in SKILL.md find it through MNT, a glob pattern:

    import sys; sys.path.insert(0, 'scripts'); from storage_root import MNT
    dirs = glob.glob(MNT + '/sdk-config-assistant/profiles')

Order:
1. SDK_CONFIG_ROOT, when set: that folder, on any surface.
2. Cowork: the folder added to the session appears at /sessions/<id>/mnt.
3. Claude Code on macOS or Windows: ~/Documents/Acoustic SDK Configs.
   Code has no "add a folder" step, so the skill uses this fixed folder, outside
   any git repository, so customer data can't be committed by accident.
4. Anything else (Linux with no Cowork mount, which is how Cowork looks before a
   folder is added): no root, so the Pre-step shows its workspace_required gate.
   A Code user on Linux sets SDK_CONFIG_ROOT.

CLI:
    python3 scripts/storage_root.py            prints the root, or nothing
    python3 scripts/storage_root.py --check    prints connected/not_connected and
                                               the surface; in Code it creates the
                                               folder first
"""
import glob
import os
import platform
import sys

COWORK_GLOB = "/sessions/*/mnt"
CODE_DEFAULT = os.path.join("~", "Documents", "Acoustic SDK Configs")


def surface():
    if os.environ.get("SDK_CONFIG_ROOT"):
        return "custom"
    if glob.glob(COWORK_GLOB):
        return "cowork"
    if platform.system() in ("Darwin", "Windows"):
        return "code"
    return "none"


def code_root():
    raw = os.environ.get("SDK_CONFIG_ROOT") or CODE_DEFAULT
    return os.path.abspath(os.path.expanduser(raw))


def mount_glob():
    s = surface()
    # "none" returns the Cowork pattern too: it matches nothing, so root() is None
    # and the Pre-step shows its add-a-folder gate. Never fall through to code_root()
    # here, or Cowork with no folder added would write to its ephemeral home folder.
    if s == "cowork" or s == "none":
        return COWORK_GLOB
    return glob.escape(code_root())


MNT = mount_glob()


def root():
    found = sorted(glob.glob(MNT))
    return found[0] if found else None


def main(argv):
    if "--check" in argv:
        s = surface()
        if s in ("code", "custom"):
            os.makedirs(code_root(), exist_ok=True)
        r = root()
        print(("connected" if r else "not_connected") + "|" + s + "|" + (r or ""))
        return 0
    r = root()
    if r:
        print(r)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
