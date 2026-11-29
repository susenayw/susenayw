#!/bin/sh
# Strip credit badge after expressive-profile render
set -e
sed -i '/metawka.github.io/d' README.md
rm -f assets/credit-*.svg