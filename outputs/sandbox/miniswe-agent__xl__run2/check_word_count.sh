#!/bin/bash
if [ -n "$1" ] && [ -f "$1" ]; then
  wc -w < "$1" | tr -d ' '
else
  wc -w | tr -d ' '
fi
