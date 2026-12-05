.PHONY: install test scenarios run mcp smoke-llm ui-test data
install:   ; pip install -r requirements.txt
test:      ; python -m pytest -q
scenarios: ; python -m sim.runner all --out evidence
run:       ; python -m api.app
mcp:       ; python -m mcp_server.server
smoke-llm: ; python -m agent.smoke --run --json smoke.json
ui-test:   ; python tests/e2e/ui_smoke.py $(or $(URL),http://localhost:8000)
data:      ; python data/generate.py
