#!/bin/sh
set -eu

# Only share the HTML template. Nginx continues to serve the hashed assets.
cp /usr/share/nginx/html/index.html /web-shell/index.html.tmp
mv /web-shell/index.html.tmp /web-shell/index.html
