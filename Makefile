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

phase1: verify test-phase1 dashboard
	python3 core/verify.py
	python3 tests/test_invariants.py
	python3 tests/test_phase1_runtime.py
