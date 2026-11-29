"""Build translationAcademy as Paratext extra books for en_uta (shortcut for `build_articles.py ta`).

  python -I -X utf8 tool/build_ta.py            # build + validate
  python -I -X utf8 tool/build_ta.py install    # copy a PASSED build into en_uta (Paratext must be closed)"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_articles import main

if __name__ == '__main__':
    sys.exit(main(['ta'] + sys.argv[1:]))
