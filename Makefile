SHELL := /bin/sh
.PHONY: build check test integration
build:
	@mkdir -p .build
	blood build -o .build/bloodlog
check:
	blood check
test: check
	blood test
integration: build
	python3 scripts/integration.py
