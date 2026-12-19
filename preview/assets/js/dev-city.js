/* Developer mode: ask the city bot for a new city from the app.

   The app starts the "City pipeline" workflow on GitHub with a token saved only on this
   device, then locks itself behind a "working on <city>" screen until the run finishes and
   the new version is online, and finally asks to restart. The lock survives a reload: the
   request is kept in localStorage and the app picks it up again on start. */
window.ArchiSpotterDevCity = (function () {
  var REPO = 'mauro26289-ui/ArchiSpotter-Test';
  var WORKFLOW = 'city-pipeline.yml';
  var API = 'https://api.github.com/repos/' + REPO;
  var TOKEN_KEY = 'archispotter_dev_github_token';
  var JOB_KEY = 'archispotter_dev_city_job';
  var RETRY_KEY = 'archispotter_dev_city_retry';  // the last failed run, to continue it without paying twice
  var POLL_MS = 15000;
  var FIND_TIMEOUT_MS = 3 * 60 * 1000;   // the run must appear within 3 minutes
  var DEPLOY_TIMEOUT_MS = 10 * 60 * 1000; // after that, offer the restart anyway
  var DATA_FILES = ['./assets/data/food-catalog.js', './assets/data/monument-catalog.js'];
  var pollTimer = null, clockTimer = null;

  function read(key) { try { return localStorage.getItem(key); } catch (_) { return null; } }
  function write(key, value) {
    try { if (value === null) localStorage.removeItem(key); else localStorage.setItem(key, value); return true; }
    catch (_) { return false; }
  }
  function job() { try { return JSON.parse(read(JOB_KEY) || 'null'); } catch (_) { return null; } }
  function saveJob(j) { write(JOB_KEY, j ? JSON.stringify(j) : null); }
  function el(id) { return document.getElementById(id); }

  function github(path, options) {
    options = options || {};
    var headers = {'Accept': 'application/vnd.github+json', 'Authorization': 'Bearer ' + read(TOKEN_KEY),
                   'X-GitHub-Api-Version': '2022-11-28'};
    if (options.body) headers['Content-Type'] = 'application/json';
    return fetch(API + path, {method: options.method || 'GET', headers: headers, body: options.body, cache: 'no-store'})
      .then(function (r) {
        if (r.status === 401) throw new Error('El token de GitHub no es válido o venció.');
        if (r.status === 403 || r.status === 404) throw new Error('El token no tiene permiso para ejecutar Actions en ' + REPO + '.');
        if (!r.ok) throw new Error('GitHub respondió ' + r.status + '.');
        return r.status === 204 ? null : r.json();
      });
  }

  /* A cheap fingerprint of the published data, to know when the new version is online. */
  function dataSignature() {
    return Promise.all(DATA_FILES.map(function (f) {
      return fetch(f + '?t=' + Date.now(), {cache: 'no-store'}).then(function (r) { return r.ok ? r.text() : ''; });
    })).then(function (texts) {
      var s = texts.join('\n'), h = 0;
      for (var i = 0; i < s.length; i++) h = (h * 31 + s.charCodeAt(i)) | 0;
      return s.length + ':' + h;
    });
  }

  function cleanName(value) { return String(value || '').replace(/\s+/g, ' ').trim(); }
  function validName(value) { return /^[\p{L}][\p{L}\p{M} .'’-]{0,58}$/u.test(value); }

  /* ------------------------------------------------------------------ settings panel */

  function renderPanel() {
    var root = el('dev-city-panel');
    if (!root) return;
    var hasToken = !!read(TOKEN_KEY);
    el('dev-token-form').hidden = hasToken;
    el('dev-city-form').hidden = !hasToken;
    el('dev-city-error').textContent = '';
  }

  function showError(message) { el('dev-city-error').textContent = message; }

  function saveToken(e) {
    e.preventDefault();
    var token = el('dev-token').value.trim();
    if (!/^(github_pat_|ghp_)[A-Za-z0-9_]{20,}$/.test(token)) { showError('Eso no parece un token de GitHub.'); return; }
    if (!write(TOKEN_KEY, token)) { showError('No se pudo guardar el token en este dispositivo.'); return; }
    el('dev-token').value = '';
    github('/actions/workflows/' + WORKFLOW).then(renderPanel).catch(function (err) {
      write(TOKEN_KEY, null); renderPanel(); showError(err.message);
    });
  }

  function forgetToken() { write(TOKEN_KEY, null); renderPanel(); }

  function requestCity(e) {
    e.preventDefault();
    var city = cleanName(el('dev-city-name').value), country = cleanName(el('dev-city-country').value);
    if (!validName(city) || !validName(country)) { showError('Escribí la ciudad y el país solo con letras.'); return; }
    if (!window.confirm('Se va a investigar y publicar ' + city + ' (' + country + '). Usa hasta 100 llamadas pagas ' +
                        'y tarda entre 10 y 20 minutos. ¿Seguir?')) return;
    var button = el('dev-city-submit');
    button.disabled = true;
    start(city, country, '').then(function () {
      el('dev-city-name').value = ''; el('dev-city-country').value = '';
    }).catch(function (err) { showError(err.message); }).then(function () { button.disabled = false; });
  }

  /* Starts the pipeline; with reuseRunId it continues that run, so finished research is not paid again. */
  function start(city, country, reuseRunId) {
    var requestId = Date.now().toString(36) + '-' + Math.random().toString(36).slice(2, 8);
    var inputs = {city: city, country: country, request_id: requestId};
    if (reuseRunId) inputs.reuse_run_id = String(reuseRunId);
    return dataSignature().then(function (signature) {
      return github('/actions/workflows/' + WORKFLOW + '/dispatches', {method: 'POST', body: JSON.stringify(
        {ref: 'main', inputs: inputs})}).then(function () {
        write(RETRY_KEY, null);
        saveJob({city: city, country: country, requestId: requestId, startedAt: Date.now(), phase: 'starting',
                 signature: signature});
        resume();
      });
    });
  }

  function retry() {
    var r = null;
    try { r = JSON.parse(read(RETRY_KEY) || 'null'); } catch (_) {}
    if (!r) return;
    var button = el('dev-city-retry');
    button.disabled = true;
    start(r.city, r.country, r.runId).catch(function (err) {
      setStatus('No se pudo reintentar: ' + err.message, 'failed');
    }).then(function () { button.disabled = false; });
  }

  /* ------------------------------------------------------------------ lock screen */

  function overlay(j) {
    var o = el('dev-city-overlay');
    o.hidden = false;
    document.documentElement.classList.add('dev-city-locked');
    el('dev-city-title').textContent = 'Trabajando en la ciudad ' + j.city;
    el('dev-city-subtitle').textContent = j.country;
    return o;
  }

  function setStatus(text, state) {
    el('dev-city-step').textContent = text;
    el('dev-city-overlay').setAttribute('data-state', state || 'working');
  }

  function tick() {
    var j = job();
    if (!j) return;
    var s = Math.max(0, Math.floor((Date.now() - j.startedAt) / 1000));
    el('dev-city-clock').textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }

  function finish(state, text, link) {
    clearTimeout(pollTimer);
    clearInterval(clockTimer);
    setStatus(text, state);
    el('dev-city-restart').hidden = state !== 'done';
    el('dev-city-retry').hidden = !(state === 'failed' && read(RETRY_KEY));
    el('dev-city-close').hidden = state === 'done';
    el('dev-city-cancel').hidden = true;
    var a = el('dev-city-link');
    a.hidden = !link;
    if (link) a.href = link;
  }

  function stepName(jobs) {
    var steps = (jobs.jobs && jobs.jobs[0] && jobs.jobs[0].steps) || [];
    var current = steps.filter(function (s) { return s.status === 'in_progress'; })[0];
    return current ? current.name : '';
  }

  function failedStep(jobs) {
    var steps = (jobs.jobs && jobs.jobs[0] && jobs.jobs[0].steps) || [];
    var failed = steps.filter(function (s) { return s.conclusion === 'failure'; })[0];
    return failed ? failed.name : '';
  }

  function poll() {
    var j = job();
    if (!j) return;
    var next = function () { pollTimer = setTimeout(poll, POLL_MS); };
    var p;
    if (j.phase === 'starting') {
      p = github('/actions/workflows/' + WORKFLOW + '/runs?event=workflow_dispatch&per_page=20').then(function (data) {
        var run = (data.workflow_runs || []).filter(function (r) {
          return (r.display_title || '').indexOf('[' + j.requestId + ']') !== -1;
        })[0];
        if (run) { j.runId = run.id; j.runUrl = run.html_url; j.phase = 'running'; saveJob(j); setStatus('Empezando…'); }
        else if (Date.now() - j.startedAt > FIND_TIMEOUT_MS) throw new Error('GitHub no inició el proceso.');
        else setStatus('Esperando a GitHub…');
      });
    } else if (j.phase === 'running') {
      p = Promise.all([github('/actions/runs/' + j.runId), github('/actions/runs/' + j.runId + '/jobs')]).then(function (r) {
        var run = r[0], jobs = r[1];
        if (run.status !== 'completed') {
          setStatus(stepName(jobs) || (run.status === 'queued' ? 'En cola: hay otra ciudad en proceso…' : 'Trabajando…'));
          return;
        }
        if (run.conclusion === 'success') {
          j.phase = 'deploying'; j.finishedAt = Date.now(); saveJob(j);
          setStatus('Publicada. Esperando a que la nueva versión esté en línea…');
          return;
        }
        var step = failedStep(jobs);
        saveJob(null);
        // Research is saved by every run: a retry continues it, paying only for what is missing.
        write(RETRY_KEY, run.conclusion === 'failure' ? JSON.stringify({city: j.city, country: j.country, runId: j.runId}) : null);
        finish('failed', run.conclusion === 'cancelled' ? 'Se canceló el proceso.' :
          step === 'Revisar que la ciudad esté completa'
            ? j.city + ' no quedó completa y no se publicó. Podés reintentar: lo ya investigado no se vuelve a pagar.'
            : 'No se pudo completar: ' + (step || run.conclusion) + '.', j.runUrl);
        return 'stop';
      });
    } else if (j.phase === 'deploying') {
      p = dataSignature().then(function (signature) {
        if (signature !== j.signature || Date.now() - j.finishedAt > DEPLOY_TIMEOUT_MS) {
          saveJob(null);
          finish('done', j.city + ' ya está lista. Reiniciá la app para ver los cambios.', null);
          return 'stop';
        }
      });
    }
    p.then(function (r) { if (r !== 'stop') next(); }).catch(function (err) {
      // Network errors are temporary: keep the lock and try again. Only a missing run ends it.
      if (/no inició/.test(err.message)) { saveJob(null); finish('failed', err.message, null); return; }
      setStatus('Sin conexión con GitHub, reintentando… (' + err.message + ')');
      next();
    });
  }

  function resume() {
    var j = job();
    if (!j) return;
    overlay(j);
    el('dev-city-restart').hidden = true;
    el('dev-city-retry').hidden = true;
    el('dev-city-close').hidden = true;
    el('dev-city-cancel').hidden = false;
    el('dev-city-link').hidden = true;
    setStatus('Conectando…');
    clearInterval(clockTimer);
    clockTimer = setInterval(tick, 1000);
    tick();
    clearTimeout(pollTimer);
    poll();
  }

  function cancel() {
    var j = job();
    if (!j || !window.confirm('¿Cancelar el trabajo en ' + j.city + '?')) return;
    var stop = j.runId ? github('/actions/runs/' + j.runId + '/cancel', {method: 'POST'}) : Promise.resolve();
    stop.catch(function () {}).then(function () {
      saveJob(null);
      write(RETRY_KEY, null);
      finish('failed', 'Se canceló el proceso.', j.runUrl || null);
    });
  }

  function unlock() {
    el('dev-city-overlay').hidden = true;
    document.documentElement.classList.remove('dev-city-locked');
  }

  function restart() {
    // Bypass the HTTP cache for this load: the new catalog has the same file names.
    var url = location.pathname + '?updated=' + Date.now() + location.hash;
    location.replace(url);
  }

  function init() {
    if (!el('dev-city-overlay')) return;
    el('dev-token-form').addEventListener('submit', saveToken);
    el('dev-city-form').addEventListener('submit', requestCity);
    el('dev-token-forget').addEventListener('click', forgetToken);
    el('dev-city-cancel').addEventListener('click', cancel);
    el('dev-city-close').addEventListener('click', unlock);
    el('dev-city-restart').addEventListener('click', restart);
    el('dev-city-retry').addEventListener('click', retry);
    renderPanel();
    resume();
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
  return {resume: resume, _validName: validName};
})();
