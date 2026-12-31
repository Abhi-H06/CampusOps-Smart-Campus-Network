"""FastAPI backend serving both the dashboard and the simulated campus API."""
from __future__ import annotations

from contextlib import asynccontextmanager

import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, PlainTextResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from .store import CampusStore
from .local_telemetry import LocalTelemetry
from .monitoring import LocalMonitor
from .infrastructure import InfrastructureMonitor
from .security import AuthStore, ROLES, SESSION_SECONDS
from .ml_security import TrafficML
from ops.runtime import RuntimeLock, data_dir
from ops.diagnostics import get_status

ROOT = Path(__file__).resolve().parent.parent
FRONTEND = ROOT / "frontend"
local_telemetry = LocalTelemetry()
local_monitor = LocalMonitor(local_telemetry.db_path)
traffic_ml = TrafficML(local_telemetry.db_path)

def record_sample(adapters, selected, preference):
    # The statistical and ML detectors operate on the same REAL OS snapshot.
    local_monitor.process(adapters, selected, preference)
    traffic_ml.process(adapters, selected, preference)

local_telemetry.on_sample = record_sample
infrastructure = InfrastructureMonitor()


@asynccontextmanager
async def app_lifespan(_application: FastAPI):
    # An offline restore must never overwrite a database used by this process.
    with RuntimeLock():
        local_telemetry.start()
        infrastructure.start()
        try:
            yield
        finally:
            infrastructure.stop()
            local_telemetry.stop()


app = FastAPI(title="Smart Campus Network", version="7.0.0", lifespan=app_lifespan,
              description="Local-only, authenticated campus simulation, real PC counters, and explicitly authorized private-device checks.")
store = CampusStore(os.environ.get("SMARTCAMPUS_DB", "") or None) if os.environ.get("SMARTCAMPUS_DB") else CampusStore()
auth_store = AuthStore(os.environ.get('SMARTCAMPUS_AUTH_DB', '') or data_dir() / 'security.sqlite3')
COOKIE = 'campusops_session'


def role_for(path: str, method: str) -> str:
    if path in ('/api/auth/logout','/api/auth/change-password'):
        return 'viewer'
    if path.startswith('/api/auth/users') or path.startswith('/api/auth/audit'):
        return 'admin'
    if path.startswith('/api/operations/') or path in ('/docs','/redoc','/openapi.json'):
        return 'admin'
    if path.startswith('/api/security/'):
        return 'analyst'
    if method == 'GET':
        if path.endswith('.csv'):
            return 'analyst'
        return 'viewer'
    if path.startswith('/api/ml/events/') and (path.endswith('/acknowledge') or path.endswith('/resolve')):
        return 'analyst'
    if path == '/api/ml/benchmark':
        return 'analyst'
    if path.endswith('/acknowledge') or path.endswith('/resolve'):
        return 'analyst'
    return 'admin'


@app.middleware('http')
async def access_control(request: Request, call_next):
    path = request.url.path
    host = (request.headers.get('host') or '').split(':')[0].lower()
    if host not in ('127.0.0.1', 'localhost'):
        return JSONResponse({'detail': 'Only localhost is supported'}, status_code=403)
    unsafe = request.method not in ('GET','HEAD','OPTIONS')
    if unsafe and path.startswith('/api/'):
        try:
            if int(request.headers.get('content-length', '0')) > 65536:
                return JSONResponse({'detail':'Request too large (64 KiB limit)'},status_code=413)
        except ValueError:
            return JSONResponse({'detail':'Invalid content length'},status_code=400)
    if unsafe:
        expected = f'{request.url.scheme}://{request.headers.get("host")}'
        origin = request.headers.get('origin')
        if origin and origin.rstrip('/') != expected:
            return JSONResponse({'detail':'Cross-origin requests are not allowed'}, status_code=403)
        if request.headers.get('x-campusops-request') != 'dashboard':
            return JSONResponse({'detail':'Missing same-origin request marker'}, status_code=403)
    exempt = {'/api/health','/api/auth/state','/api/auth/login','/api/auth/bootstrap'}
    api_path = path.startswith('/api/') or path in ('/openapi.json','/docs','/redoc')
    if api_path and path not in exempt:
        session = auth_store.session(request.cookies.get(COOKIE))
        if not session:
            return JSONResponse({'detail':'Sign in to continue','code':'AUTH_REQUIRED'}, status_code=401,
                                headers={'Cache-Control':'no-store'})
        request.state.session = session
        permission = role_for(path, request.method)
        actor = session['user']
        if ROLES.get(actor['role'],0) < ROLES[permission]:
            auth_store.audit('access_denied','warning',actor['username'],f'Insufficient role: {request.method} {path}')
            return JSONResponse({'detail':'Your role cannot perform this action'},status_code=403)
        if unsafe and request.headers.get('x-csrf-token') != session['csrf']:
            auth_store.audit('csrf_denied','warning',actor['username'],f'Invalid CSRF token: {path}')
            return JSONResponse({'detail':'Security token expired. Refresh the dashboard.'}, status_code=403)
    response = await call_next(request)
    if unsafe and api_path and path not in exempt and response.status_code < 400:
        actor = request.state.session['user']['username']
        auth_store.audit('operator_action','info',actor,f'{request.method} {path}')
    if api_path or path == '/':
        response.headers['Cache-Control']='no-store'
        response.headers['X-Content-Type-Options']='nosniff'
        response.headers['X-Frame-Options']='DENY'
        response.headers['Referrer-Policy']='no-referrer'
    return response


@app.middleware('http')
async def hardened_response_headers(request: Request, call_next):
    # Outer middleware adds protections even to authentication failures.
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
    response.headers['Cross-Origin-Resource-Policy'] = 'same-origin'
    response.headers['Content-Security-Policy'] = (
        "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data:; connect-src 'self'; font-src 'self'; "
        "base-uri 'none'; frame-ancestors 'none'; form-action 'self'; object-src 'none'"
    )
    if request.url.path.startswith('/api/') or request.url.path == '/':
        response.headers['Cache-Control'] = 'no-store'
    return response


class ScenarioRequest(BaseModel):
    device_id: str
    scenario: str


class SettingsRequest(BaseModel):
    utilization_warning_pct: int
    latency_warning_ms: int


@app.get("/api/health")
def health():
    return {"ok": True, "mode": "simulation + real local counters + opt-in private device checks", "version": "7.0.0"}



@app.get('/api/operations/status')
def operations_status():
    # The authorization middleware applies ADMIN-only access to this route.
    return get_status(deep=False)


class AdapterSelection(BaseModel):
    adapter: str


@app.get("/api/local/status")
def local_status(window: str = "15m"):
    try:
        return local_telemetry.status(window)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/local/adapter")
def choose_local_adapter(payload: AdapterSelection):
    try:
        return local_telemetry.set_adapter(payload.adapter)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.get("/api/local/export.csv")
def local_csv(window: str = "6h"):
    try:
        content = local_telemetry.export_csv(window)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PlainTextResponse(content, media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="local-network-telemetry.csv"',
        "Cache-Control": "no-store",
    })




class RuleUpdate(BaseModel):
    updates: dict


@app.get("/api/monitor/status")
def monitor_status():
    status = local_monitor.status()
    if local_telemetry._observer_error:
        status['error'] = 'Detector callback failed: ' + local_telemetry._observer_error
    return status


@app.post("/api/monitor/rules")
def monitor_rules(payload: RuleUpdate):
    try:
        return {"ok": True, "rules": local_monitor.save_rules(payload.updates)}
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/api/monitor/alerts/{alert_id}/acknowledge")
def monitor_acknowledge(alert_id: int):
    try:
        return local_monitor.acknowledge(alert_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/monitor/alerts/{alert_id}/resolve")
def monitor_resolve(alert_id: int):
    try:
        return local_monitor.resolve(alert_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/monitor/test-alert")
def monitor_test_alert():
    return local_monitor.test_alert()


@app.get("/api/monitor/export.csv")
def monitor_csv():
    return PlainTextResponse(local_monitor.export_csv(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="local-monitoring-alerts.csv"',
        "Cache-Control": "no-store",
    })


class InfraTargetCreate(BaseModel):
    name: str
    ip: str
    kind: str = 'router'
    method: str = 'icmp'
    authorized: bool = False


class InfraEnable(BaseModel):
    enabled: bool


@app.get('/api/infrastructure/status')
def infra_status(target_id: int | None = None):
    return infrastructure.status(target_id)


@app.post('/api/infrastructure/targets')
def infra_add(payload: InfraTargetCreate):
    try:
        return infrastructure.add_target(payload.name, payload.ip, payload.kind, payload.method, payload.authorized)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.delete('/api/infrastructure/targets/{target_id}')
def infra_delete(target_id: int):
    try:
        return infrastructure.remove_target(target_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post('/api/infrastructure/targets/{target_id}/enabled')
def infra_enabled(target_id: int, payload: InfraEnable):
    try:
        return infrastructure.set_enabled(target_id, payload.enabled)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post('/api/infrastructure/targets/{target_id}/check')
def infra_check(target_id: int):
    try:
        return infrastructure.check_target(target_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post('/api/infrastructure/alerts/{alert_id}/acknowledge')
def infra_ack(alert_id: int):
    try:
        return infrastructure.acknowledge(alert_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get('/api/infrastructure/export.csv')
def infra_export():
    return PlainTextResponse(infrastructure.csv_export(), media_type='text/csv', headers={
        'Content-Disposition': 'attachment; filename="authorized-device-checks.csv"',
        'Cache-Control': 'no-store',
    })


@app.get("/api/snapshot")
def snapshot():
    return store.snapshot()


@app.post("/api/simulate")
def simulate(payload: ScenarioRequest):
    try:
        return store.set_scenario(payload.device_id, payload.scenario)
    except (KeyError, ValueError) as error:
        raise HTTPException(status_code=400, detail=str(error)) from error


@app.post("/api/devices/{device_id}/restore")
def restore_device(device_id: str):
    try:
        return store.set_scenario(device_id, "recover")
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/alerts/{alert_id}/acknowledge")
def acknowledge_alert(alert_id: int):
    try:
        return store.acknowledge(alert_id)
    except KeyError as error:
        raise HTTPException(status_code=404, detail=str(error)) from error


@app.post("/api/restore-all")
def restore_all():
    return store.restore_all()


@app.get("/api/export/devices.csv")
def export_csv():
    return PlainTextResponse(store.csv_export(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="campus-network-devices.csv"'
    })




# ---- Phase 6: local-only account setup, sessions and user management ----
class Credentials(BaseModel):
    username: str
    password: str

class SetupCredentials(Credentials):
    display_name: str

class NewUser(SetupCredentials):
    role: str

class ChangePassword(BaseModel):
    current_password: str
    new_password: str


def auth_response(token: str, csrf: str, user: dict):
    response = JSONResponse({'ok':True, 'user':user, 'csrf':csrf})
    # Local HTTP only; HttpOnly, SameSite=Strict, unpredictable server-side token.
    response.set_cookie(COOKIE, token, max_age=SESSION_SECONDS,
                        httponly=True, samesite='strict', secure=False, path='/')
    response.headers['Cache-Control']='no-store'
    return response


@app.get('/api/auth/state')
def auth_state(request: Request):
    session = auth_store.session(request.cookies.get(COOKIE))
    return {'initialized':auth_store.initialized(), 'authenticated':bool(session),
            'user':session['user'] if session else None, 'csrf':session['csrf'] if session else None}


@app.post('/api/auth/bootstrap')
def auth_bootstrap(payload: SetupCredentials):
    try:
        return auth_response(*auth_store.bootstrap(payload.username,payload.display_name,payload.password))
    except ValueError as error:
        raise HTTPException(status_code=422,detail=str(error)) from error


@app.post('/api/auth/login')
def auth_login(payload: Credentials):
    try:
        return auth_response(*auth_store.login(payload.username,payload.password))
    except PermissionError as error:
        raise HTTPException(status_code=401 if 'Invalid' in str(error) else 429,detail=str(error)) from error


@app.post('/api/auth/logout')
def auth_logout(request: Request):
    auth_store.logout(request.cookies.get(COOKIE), request.state.session['user']['username'])
    response=JSONResponse({'ok':True})
    response.delete_cookie(COOKIE,path='/')
    return response


@app.get('/api/auth/users')
def auth_users():
    return {'users':auth_store.users()}


@app.post('/api/auth/users')
def auth_create_user(request: Request,payload: NewUser):
    try:
        return auth_store.add_user(request.state.session['user']['username'],payload.username,
                                   payload.display_name,payload.password,payload.role)
    except ValueError as error:
        raise HTTPException(status_code=422,detail=str(error)) from error


@app.post('/api/auth/users/{user_id}/deactivate')
def auth_disable_user(request: Request,user_id: int):
    try:
        return auth_store.deactivate(request.state.session['user'],user_id)
    except (ValueError,KeyError) as error:
        raise HTTPException(status_code=422,detail=str(error)) from error


@app.post('/api/auth/change-password')
def auth_change_password(request: Request,payload: ChangePassword):
    try:
        return auth_store.change_password(request.state.session['user'],payload.current_password,payload.new_password)
    except (ValueError,PermissionError) as error:
        raise HTTPException(status_code=422,detail=str(error)) from error


@app.get('/api/auth/audit')
def auth_audit():
    return {'events':auth_store.events()}


# ---- Phase 6: trained, explainably limited real-PC anomaly scoring ----
@app.get('/api/ml/status')
def ml_status():
    selected=local_telemetry.status('15m').get('selected_adapter')
    return traffic_ml.status(selected)


@app.post('/api/ml/train')
def ml_train(request: Request):
    selected=local_telemetry.status('15m').get('selected_adapter')
    if not selected:
        raise HTTPException(status_code=422,detail='Select a live network adapter first')
    try:
        result=traffic_ml.train(selected)
    except (ValueError,RuntimeError) as error:
        raise HTTPException(status_code=422,detail=str(error)) from error
    auth_store.audit('ml_training','info',request.state.session['user']['username'],
                     f'Retrained local anomaly model for {selected[:60]}')
    return result


@app.post('/api/ml/benchmark')
def ml_benchmark():
    try:
        return traffic_ml.benchmark()
    except ValueError as error:
        raise HTTPException(status_code=422,detail=str(error)) from error


@app.post('/api/ml/events/{event_id}/acknowledge')
def ml_ack(event_id: int):
    try:
        return traffic_ml.acknowledge(event_id)
    except KeyError as error:
        raise HTTPException(status_code=404,detail=str(error)) from error


@app.post('/api/ml/events/{event_id}/resolve')
def ml_resolve(event_id: int):
    try:
        return traffic_ml.resolve(event_id)
    except KeyError as error:
        raise HTTPException(status_code=404,detail=str(error)) from error


@app.get('/api/ml/export.csv')
def ml_export():
    return PlainTextResponse(traffic_ml.csv_export(),media_type='text/csv',headers={
        'Content-Disposition':'attachment; filename="local-ml-anomaly-events.csv"','Cache-Control':'no-store'})


@app.get('/api/security/timeline')
def security_timeline():
    events=[]
    for row in auth_store.events(90):
        events.append({'id':f'audit-{row["id"]}','occurred_at':row['occurred_at'],
                       'source':'AUTH_AUDIT','severity':row['severity'],
                       'title':row['category'].replace('_',' ').title(),
                       'detail':row['description'],'actor':row['actor']})
    for row in traffic_ml.events()[:40]:
        events.append({'id':f'ml-{row["id"]}','occurred_at':row['created_at'],
                       'source':'REAL_PC_ML','severity':'warning','title':'Traffic baseline deviation',
                       'detail':f'{row["adapter"]} - score {row["score"]:.3f}. Not an attack classification.',
                       'actor':'local-collector'})
    for row in local_monitor.status(limit=70)['alerts'][:35]:
        events.append({'id':f'monitor-{row["id"]}','occurred_at':row['created_at'],
                       'source':'REAL_PC_RULE','severity':row['severity'],
                       'title':row['title'],'detail':row['detail'],'actor':row['adapter']})
    for row in infrastructure.status()['alerts'][:25]:
        events.append({'id':f'infra-{row["id"]}','occurred_at':row['created_at'],
                       'source':'AUTH_DEVICE_CHECK','severity':'warning',
                       'title':'Device did not respond','detail':row.get('detail') or 'ICMP/SNMP check reported a problem',
                       'actor':row.get('name','device')})
    events.sort(key=lambda x:x['occurred_at'],reverse=True)
    return {'events':events[:120], 'security_claim':'Diagnostic events and audit actions; no evidence of confirmed attacks'}

app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")


@app.get("/")
def dashboard():
    return FileResponse(FRONTEND / "index.html")


@app.get("/api/settings")
def get_settings():
    return store.get_settings()


@app.post("/api/settings")
def update_settings(payload: SettingsRequest):
    try:
        return store.update_settings(payload.utilization_warning_pct, payload.latency_warning_ms)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@app.get("/api/export/incidents.csv")
def export_incidents_csv():
    return PlainTextResponse(store.alerts_csv_export(), media_type="text/csv", headers={
        "Content-Disposition": 'attachment; filename="campus-network-incidents.csv"'
    })
