"""Generate an allowlist-only Caddy gateway; never serves files itself."""
import json
from pathlib import Path

import security


def config(upstream, key, static, port=8788):
    paths = " ".join(json.dumps(p) for p in sorted(security.public_paths(static)))
    api_paths = " ".join(sorted(security.PUBLIC_POST_PATHS))
    return f"""{{
    admin off
    persist_config off
    auto_https off
    servers {{
        max_header_size 16KB
        timeouts {{
            read_header 5s
            read_body 10s
            write 60s
            idle 15s
        }}
    }}
}}

(bear_member_proxy) {{
    reverse_proxy {upstream} {{
        header_up Host 127.0.0.1:{upstream.rsplit(':', 1)[1]}
        header_up X-Bear-Gateway {key}
        header_up X-Bear-Client-IP {{http.request.header.CF-Connecting-IP}}
        header_up X-Bear-Public-Host {{hostport}}
        header_up -CF-Connecting-IP
        header_up -X-Admin-Token
        header_up -Authorization
        header_up -Cookie
        header_up -X-Forwarded-For
        request_buffers 64KiB
        transport http {{
            dial_timeout 2s
            response_header_timeout 50s
            keepalive off
        }}
    }}
}}

http://:{port} {{
    bind 127.0.0.1
    header {{
        -Server
        X-Content-Type-Options nosniff
        X-Frame-Options DENY
        Referrer-Policy no-referrer
        Strict-Transport-Security max-age=86400
    }}
    request_body {{
        max_size 64KiB
    }}
    @member {{
        method GET
        path {paths}
    }}
    @api {{
        method POST
        path {api_paths}
    }}
    handle @member {{
        import bear_member_proxy
    }}
    handle @api {{
        import bear_member_proxy
    }}
    handle {{
        respond 404
    }}
}}
"""


def write_config(path, upstream, key, static, port=8788):
    path = Path(path)
    path.write_text(config(upstream, key, static, port))
    path.chmod(0o600)
