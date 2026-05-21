.PHONY: setup doctor inventory safety smoke standard dashboard test
setup:
	./scripts/setup.sh

doctor:
	uv run loto-harness doctor

inventory:
	uv run loto-harness inventory

safety:
	uv run loto-harness scan-safety

smoke:
	uv run loto-harness run-checks --profile smoke

standard:
	uv run loto-harness run-checks --profile standard

dashboard:
	./scripts/run_dashboard.sh

test:
	uv run pytest -q
