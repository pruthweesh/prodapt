import sys, os, pathlib
# Add repository root (parent of 'scratch') to path
repo_root = pathlib.Path(__file__).resolve().parents[1]
sys.path.append(str(repo_root))

from app.config.config import settings
print('SETTINGS OK')

from app.database import Base, engine, SessionLocal
print('DATABASE OK')

from app.models import Product, PipelineJob, AgentOutput
print('MODELS OK')

from app.llm import generate_structured
print('LLM OK')

from app.api import router
print('API ROUTER OK')

from main import app
print('FASTAPI APP OK')

sys.path.append(os.getcwd())

from app.config.config import settings
print('SETTINGS OK')

from app.database import Base, engine, SessionLocal
print('DATABASE OK')

from app.models import Product, PipelineJob, AgentOutput
print('MODELS OK')

from app.llm import generate_structured  # just import something
print('LLM OK')

from app.api import router
print('API ROUTER OK')

from main import app
print('FASTAPI APP OK')
