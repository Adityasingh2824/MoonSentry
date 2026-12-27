PYTHON ?= python
.PHONY: setup up migrate seed test demo down e2e
setup up migrate seed test demo down e2e:
	$(PYTHON) -m infra.local $@
