#!/bin/sh
set -eu
test -n "${ZHIJUAN_BUDGET_PROXY_TOKEN:-}"
test -n "${API_SERVER_KEY:-}"
test -n "${HERMES_HOME:-}"
test -n "${HERMES_SOLVER_MODEL_ID:-}"
mkdir -p "$HERMES_HOME"
python - <<'PY'
import json
import os
from ruamel.yaml import YAML
yaml = YAML(typ='safe')
with open('/etc/hermes-solver/config.yaml', encoding='utf-8') as source:
    config = yaml.load(source)
config['model']['default'] = os.environ['HERMES_SOLVER_MODEL_ID']
config['model']['provider'] = 'custom:totokens'
capabilities = os.path.join(os.environ['HERMES_HOME'], 'zhijuan-parser-capabilities.json')
if os.path.isfile(capabilities):
    with open(capabilities, encoding='utf-8') as source:
        parser_capabilities = json.load(source)
    if parser_capabilities != {'native_vision': True} or not os.path.isfile(
            os.path.join(os.environ['HERMES_HOME'], 'skills/template-parser/SKILL.md')):
        raise RuntimeError('Invalid isolated parser capabilities configuration')
    config['model']['supports_vision'] = True
    config.setdefault('agent', {})['image_input_mode'] = 'native'
with open(os.path.join(os.environ['HERMES_HOME'], 'config.yaml'), 'w', encoding='utf-8') as target:
    yaml.dump(config, target)
PY
exec hermes gateway run
