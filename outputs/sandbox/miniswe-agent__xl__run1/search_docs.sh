#!/bin/bash
# $1 = page number
page="$1"
if [ -f "pages/${page}.txt" ]; then
  cat "pages/${page}.txt"
else
  echo "Error: page ${page} does not exist. Available pages: 1, 21,2,4,5,6."
  exit 1
fi
