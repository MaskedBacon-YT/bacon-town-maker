"""Bacon Town Maker. Start here:  python bacon.py --help"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OWN = os.path.join(HERE, ".tools", "Scripts", "python.exe") if os.name == "nt" else os.path.join(HERE, ".tools", "bin", "python")

if __name__ == "__main__":
    if os.path.exists(OWN) and os.path.abspath(sys.prefix) != os.path.join(HERE, ".tools"):
        import subprocess                                       # always use our own Python, whichever one started us
        sys.exit(subprocess.call([OWN, "-X", "utf8", os.path.abspath(__file__), *sys.argv[1:]]))
    sys.path.insert(0, HERE)
    os.environ["PYTHONUTF8"] = "1"
    for out in (sys.stdout, sys.stderr):                        # old Windows windows can't show every letter
        out.reconfigure(encoding="utf-8", errors="replace")
    try:
        from btm.cli import main
    except ImportError as e:
        sys.exit(f"Not set up yet ({e.name} is missing). Run:  python setup.py")
    main()
