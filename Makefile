.PHONY : check

# Needs tox and the PostgreSQL server binaries, see tox.ini and test/conftest.py
check:
	tox
