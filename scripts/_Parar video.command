#!/bin/bash
pkill -f "python.* -m trendverso" && echo "Video detenido." || echo "No había video en marcha."
sleep 3
