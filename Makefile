.PHONY: bootstrap verify test backup child

bootstrap:
	python3 core/bootstrap.py

verify:
	python3 core/verify.py

test:
	python3 tests/test_invariants.py

backup:
	python3 ops/backup_restore.py backup

child:
	python3 core/child_identity.py
