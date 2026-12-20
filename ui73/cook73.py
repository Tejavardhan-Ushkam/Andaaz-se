import demo_guard
demo_guard.install_meter()
from server72 import app
import kitchen73,intake73
from fastapi.responses import FileResponse
app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None)!='/' or 'GET' not in (getattr(r,'methods',None) or set())]
kitchen73.mount(app)
intake73.mount(app)
@app.get('/',include_in_schema=False)
def home():
    return FileResponse(kitchen73.ROOT/'index.html',headers={'Cache-Control':'no-store'})
@app.get('/api/release73')
def release():
    return {'interface':'7.3','engine':'7.2','upload':'parts','editor':kitchen73.editor_name()}

demo_guard.mount(app,intake73)
