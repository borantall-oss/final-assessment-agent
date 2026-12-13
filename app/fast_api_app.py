from google.adk.apps.fast_api import create_fast_api_app

from app.agent import app as adk_app

app = create_fast_api_app(adk_app)
