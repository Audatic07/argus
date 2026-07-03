# Keep the demo suite self-contained: no plugin autoload from the parent
# tests/ tree, so `flakeguard demo` records exactly these four tests.
collect_ignore = []
