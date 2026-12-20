function handler(event) {
    var r = event.request;
    var u = r.uri;
    var get = r.method === 'GET';
    var post = r.method === 'POST';
    var allowed = get && (u === '/' || u === '/health' || u === '/api/release73');
    if (get && u === '/new') { u = '/'; allowed = true; }
    if (get && /^\/api\/intake73\/[0-9a-f-]{36}$/.test(u)) allowed = true;
    if (get && /^\/api\/jobs\/[0-9a-f-]{36}(\/media)?$/.test(u)) allowed = true;
    if (post && /^\/api\/intake73\/[0-9a-f-]{36}\/(auto|en|hi|te)\/[0-9]{1,8}\/[0-9]{1,2}$/.test(u)) allowed = true;
    if (post && /^\/api\/wording73\/[0-9a-f-]{36}\/(hi|te)$/.test(u)) allowed = true;
    if (!allowed) return {statusCode:404,statusDescription:'Not Found',headers:{'cache-control':{value:'no-store'}}};
    r.uri = '/demo73' + u;
    r.querystring = {};
    r.cookies = {};
    delete r.headers.authorization;
    return r;
}