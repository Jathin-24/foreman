.PHONY: install test scenarios run mcp smoke-llm data
install:   ; pip install -r requirements.txt
test:      ; python -m pytest -q
scenarios: ; python -m sim.runner all --out evidence
run:       ; python -m api.app
mcp:       ; python -m mcp_server.server
smoke-llm: ; python -m agent.smoke
data:      ; python data/generate.py
