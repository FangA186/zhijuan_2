"""Read-only official model list; never log credentials or send a generation request."""
import json
from pathlib import Path
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError
import services.api.settings
from services.material_understanding.runtime import UnderstandingRuntime

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None

adapter = UnderstandingRuntime().adapter
result = {'credential_loaded': bool(adapter.api_key), 'operation': 'GET /models',
          'host': 'api.deepseek.com', 'generation_request_sent': False}
try:
    request = Request('https://api.deepseek.com/models',
                      headers={'Authorization': 'Bearer ' + adapter.api_key})
    with build_opener(NoRedirect()).open(request, timeout=20) as response:
        data = json.load(response)
        result.update(http_status=response.status,
                      configured_model_available=adapter.default_model in
                      [row.get('id') for row in data.get('data', [])])
except HTTPError as exc:
    result.update(http_status=exc.code)
except Exception as exc:
    result.update(error_type=type(exc).__name__)
Path(__file__).with_suffix('.json').write_text(json.dumps(result, indent=2))
print(json.dumps(result))
