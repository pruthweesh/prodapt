import pathlib, sys, re
root = pathlib.Path(r'C:/dev/prodapt/backend')
# 1. Fix settings imports
for p in root.rglob('*.py'):
    txt = p.read_text(encoding='utf-8')
    if 'from app.config.config import settings' in txt:
        new = txt.replace('from app.config.config import settings', 'from app.config.config import settings')
        p.write_text(new, encoding='utf-8')
        print('Fixed settings import in', p)
# 2. Clean products.py
prod_file = root / 'app' / 'api' / 'products.py'
content = prod_file.read_text(encoding='utf-8')
# Remove duplicated block after line 30 (the second half)
lines = content.split('\n')
new_lines = []
skip = False
for i, line in enumerate(lines):
    if i > 30 and line.strip().startswith('from fastapi import APIRouter'):
        skip = True
        continue
    if skip and line.strip() == '' and i + 1 < len(lines) and lines[i+1].strip().startswith('router = APIRouter()'):
        skip = False
        continue
    if not skip:
        new_lines.append(line)
cleaned = '\n'.join(new_lines)
# Fix stray parenthesis in create_product signature
cleaned = re.sub(r'def create_product\(([^)]+)\),\s*db:', r'def create_product(\1, db', cleaned)
prod_file.write_text(cleaned, encoding='utf-8')
print('Cleaned products.py')
