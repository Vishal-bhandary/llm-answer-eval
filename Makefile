.PHONY: all validate parity analyse check api-dry

all: validate parity analyse

## Structural validation of the construction specs and band separation.
validate:
	cd harness && python3 corpus.py

## Pin the Python lexical scorer to the production TypeScript one.
parity:
	cd harness && python3 tests/test_parity.py

## Re-derive results/ from the committed scores.
analyse:
	cd harness && python3 analyse.py

## What CI runs.
check: validate parity analyse

## Show what a real API run would send, without sending it.
api-dry:
	cd harness && python3 score_api.py --prompt v3 --dry-run --limit 1
