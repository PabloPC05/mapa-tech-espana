#!/bin/zsh
cd "${0:A:h}" || exit 1
python=python3
[[ -x ../.venv/bin/python ]] && python=../.venv/bin/python
exec "$python" -u fuentes/servidor.py
