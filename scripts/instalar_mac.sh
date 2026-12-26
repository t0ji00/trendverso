#!/bin/bash
# Se mantiene por compatibilidad: el instalador ahora es scripts/instalar.sh (Mac, Linux y Windows con WSL2).
exec bash "$(dirname "$0")/instalar.sh" "$@"
