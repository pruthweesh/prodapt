import sys
sys.path.append(r'C:/dev/prodapt/backend')
try:
    from app.models import Product, PipelineJob, AgentOutput
    print('Models imported successfully')
except Exception as e:
    print('Import error:', e)
