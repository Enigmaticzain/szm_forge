#!/bin/bash
export LD_LIBRARY_PATH=/tmp/al2023/lib
cd "/tmp/wt-11008/new ui"
node_modules/.bin/playwright test -c playwright.11008.config.ts > /tmp/replay2.log 2>&1
echo "EXIT $?" >> /tmp/replay2.log
