import sys
import os
import traceback

# Ensure backend dir is on path
sys.path.insert(0, os.path.dirname(__file__))

try:
    # show file head
    p = os.path.join(os.path.dirname(__file__), 'main.py')
    print('main.py path:', p)
    try:
        print('main.py size:', os.path.getsize(p))
    except Exception as e:
        print('could not stat main.py:', e)
    print('=== main.py head ===')
    try:
        with open(p, 'r', encoding='utf-8') as f:
            for i, ln in enumerate(f):
                if i >= 40:
                    break
                print(f"{i+1:03d}: {ln.rstrip()}")
    except Exception as e:
        print('could not read main.py:', e)
    print('=== end head ===')

    import main
    print('main module file:', getattr(main, '__file__', '<?>'))
    print('app present:', hasattr(main, 'app'))
    print('module attrs snippet:', [k for k in dir(main) if k in ('app','uvicorn','FastAPI') or k.startswith('_')][:20])
except Exception:
    traceback.print_exc()
    raise
