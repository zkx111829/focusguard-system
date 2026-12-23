import os
import sys
from pathlib import Path

from waitress import serve


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from focusguard import app


if __name__ == '__main__':
    port = int(os.environ.get('PORT', '5002'))
    serve(
        app,
        host='0.0.0.0',
        port=port,
        threads=12,
        channel_timeout=180,
        ident='FocusGuard',
    )
