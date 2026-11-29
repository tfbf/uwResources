"""Build translationWords as Paratext extra books for en_utw (shortcut for `build_articles.py tw`).

  python -I -X utf8 tool/build_tw.py            # build + validate
  python -I -X utf8 tool/build_tw.py install    # copy a PASSED build into en_utw (Paratext must be closed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_articles import main

if __name__ == '__main__':
    sys.exit(main(['tw'] + sys.argv[1:]))
