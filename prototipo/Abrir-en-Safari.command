#!/bin/zsh
cd "${0:A:h}" || exit 1
exec python3 -u fuentes/servidor.py
