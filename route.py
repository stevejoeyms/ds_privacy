"""由 DSH 子进程管理，父进程管道关闭即退出。"""

import os
import re
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from privacy_guard.gateway import Gateway

if __name__ == "__main__":
    local_token = sys.stdin.readline(50).rstrip("\r\n")
    if not re.fullmatch(r"[0-9a-f]{48}", local_token):
        sys.exit("缺少有效的本地脱敏服务令牌")
    with Gateway(os.environ["DS_PRIVACY_UPSTREAM"], auth_token=local_token) as gateway:
        server = threading.Thread(target=gateway.serve_forever, daemon=True)
        server.start()
        print(gateway.server_port, flush=True)
        try:
            for line in sys.stdin:
                gateway.end(line.strip())
        finally:
            gateway.shutdown()
            server.join()
