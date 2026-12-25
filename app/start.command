#!/bin/sh
cd "$(dirname "$0")/web" || exit 1
url="http://localhost:8124/"
(sleep 1; open "$url") &
echo "$url をブラウザで開く。終わるときはこの窓を閉じる"
if /usr/bin/ruby -e 'require "webrick"' 2>/dev/null; then
  exec /usr/bin/ruby -run -e httpd . -p 8124 -b 127.0.0.1
fi
exec python3 -m http.server 8124 --bind 127.0.0.1
