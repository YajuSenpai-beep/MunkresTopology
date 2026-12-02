#!/bin/sh
# CI helper: run inside the TeX Live container.
# The TOC is gitignored, so generate it once before preview generation.
set -e

apt-get update -qq
apt-get install -y -qq python3

# Two passes stabilize chapter start pages in the TOC.
xelatex -interaction=nonstopmode -shell-escape Topology_by_Munkres.tex >/tmp/xe1.log 2>&1 || true
xelatex -interaction=nonstopmode -shell-escape Topology_by_Munkres.tex >/tmp/xe2.log 2>&1 || true

if [ ! -f Topology_by_Munkres.toc ]; then
  echo "TOC was not generated; tail of xelatex log:"
  tail -80 /tmp/xe2.log || true
  exit 1
fi

python3 preview/preview.py verify --all --no-baseline
