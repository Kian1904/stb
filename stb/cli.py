"""Command-line entry points (console_scripts) for see-think-build.

Thin wrappers that re-export the pipeline scripts' main() functions.
"""
import os
import shutil
import subprocess
import sys


def _run_script(name, args=None):
    """Run a bundled pipeline script with the current interpreter."""
    here = os.path.dirname(os.path.abspath(__file__))
    script = os.path.join(here, name)
    cmd = [sys.executable, script] + (list(args) if args else sys.argv[1:])
    sys.exit(subprocess.run(cmd).returncode)


def see():
    """stb-see <package> [--max-screens N --max-taps N] — traverse an app."""
    _run_script("traverse.py")


def dissect():
    """stb-dissect <package> — one-command full flow: acquire APK,
    install, traverse, decompile+bridge, HTML report."""
    _run_script("dissect.py")


def think():
    """stb-think <uimap.json> <decompiled_dir> — bridge UI to code."""
    _run_script("bridge.py")


def build():
    """stb-build <uimap.json> <bridge.json> — generate the HTML report."""
    _run_script("report.py")


def validate():
    """stb-validate [uimap.json] [source_dir] — ground-truth check."""
    _run_script("validate.py")


def server():
    """stb-server — run the MCP server (stdio)."""
    if shutil.which("adb") is None and not os.environ.get("STB_ADB"):
        print("stb: adb not found — install Android platform-tools "
              "or set STB_ADB", file=sys.stderr)
    _run_script("server.py")


def scan():
    """stb-scan <path> — scan skills/plugins/stb artifacts for
    prompt-injection-shaped text before trusting them."""
    _run_script("sanitize.py")


def appmap():
    """stb-appmap <uimap.json> [bridge.json] [--traversal-log F] —
    unified JSON app map (screens+flows+states+functions)."""
    _run_script("appmap.py")


def clone():
    """stb-clone <appmap.json> — build-parts decomposition, easy→hard,
    per-part toolchain + acceptance."""
    _run_script("clone.py")


def scaffold():
    """stb-scaffold <appmap.json> [plan.json] — compilable project
    skeleton from the app map (GTK3 / Android)."""
    _run_script("scaffold.py")


def verify():
    """stb-verify <appmap.json> <plan.json> [--uimap F | --see --app N] —
    round-trip grader: See(clone) vs original app map."""
    _run_script("verify.py")


def see_native():
    """stb-see-native --app NAME — See phase for Linux desktop apps
    (AT-SPI/X11). Needs system python3 with pyatspi."""
    _run_script("see_native.py")


def bridge_native():
    """stb-bridge-native <uimap.json> --source DIR [--ext-dep DIR]… —
    bridge native desktop uimap to source/ext-dep evidence."""
    _run_script("bridge_native.py")


def canvas():
    """stb-canvas <target> [--max-taps N --out uimap.json] —
    screenshot-diff navigation for Flutter/canvas apps (no AT-SPI nodes)."""
    _run_script("canvas_mode.py")


def see_native_win():
    """stb-see-native-win --app NAME — See phase for Windows desktop apps
    via UIA (pywinauto). NOT TESTED on this Linux VM; verify on Windows."""
    _run_script("see_native_win.py")


def see_native_mac():
    """stb-see-native-mac --app NAME — See phase for macOS desktop apps
    via Accessibility API (pyobjc). NOT TESTED on this Linux VM; verify on Mac."""
    _run_script("see_native_mac.py")


def preflight():
    """stb-preflight <path> [--block-on high|medium|low] — gate loading of
    skills/plugins/APKs on untrusted-content scan before proceeding."""
    _run_script("preflight_hook.py")


_COMMANDS = {
    "see": see,
    "dissect": dissect,
    "think": think,
    "build": build,
    "validate": validate,
    "server": server,
    "scan": scan,
    "appmap": appmap,
    "clone": clone,
    "scaffold": scaffold,
    "verify": verify,
    "see-native": see_native,
    "bridge-native": bridge_native,
    "canvas": canvas,
    "see-native-win": see_native_win,
    "see-native-mac": see_native_mac,
    "preflight": preflight,
}


def main(argv=None):
    """Dispatch stb subcommands from ``python3 -m stb.cli <cmd> [args]``."""
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print("stb — See, Think, Build")
        print("")
        print("Usage: python3 -m stb.cli <command> [args...]")
        print("")
        print("Commands:")
        for name in sorted(_COMMANDS):
            print(f"  {name}")
        print("")
        print("Run 'python3 -m stb.cli <command> --help' for command help.")
        return 0
    cmd = _COMMANDS.get(argv[0])
    if cmd is None:
        print(f"stb: unknown command {argv[0]!r}", file=sys.stderr)
        print(
            "Available: "
            + ", ".join(sorted(_COMMANDS)),
            file=sys.stderr,
        )
        return 2
    # Strip the command name so the underlying script sees only its own args.
    sys.argv = ["stb-cli " + argv[0]] + argv[1:]
    cmd()
    return 0


if __name__ == "__main__":
    sys.exit(main())
