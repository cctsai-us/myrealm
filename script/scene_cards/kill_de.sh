for p in $(pgrep -f "1600403 1600413 1600423 1600433$"); do kill $p; done
for p in $(pgrep -f "base=1600402 1600602"); do kill $p; done
