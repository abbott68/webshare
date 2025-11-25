from flask import Flask, render_template, request
from flask import Flask, render_template, request, jsonify
from flask_socketio import SocketIO, emit
import logging
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or os.urandom(24)

async_mode = os.environ.get('ASYNC_MODE', 'threading')
cors_origins = os.environ.get('CORS_ORIGINS', '*')
socketio = SocketIO(app, cors_allowed_origins=cors_origins, async_mode=async_mode)

# currently registered presenter sid (None if none)
presenter_sid = None
# map viewer_sid -> True
viewers = {}

logging.basicConfig(level=logging.INFO, format='[%(asctime)s] %(levelname)s: %(message)s')
logger = logging.getLogger(__name__)

@app.route('/')
def index():
    return render_template('presenter.html')

@app.route('/viewer')
def viewer():
    return render_template('viewer.html')

@app.route('/health')
def health():
    return jsonify({'status': 'ok'})


@app.route('/config')
def config():
    """Return ICE server configuration for WebRTC.

    Provide a JSON via environment variable `ICE_SERVERS` (a JSON array of rtcIceServer dicts),
    otherwise returns a sensible default with public Google STUN.
    """
    raw = os.environ.get('ICE_SERVERS')
    if raw:
        try:
            import json
            ice_servers = json.loads(raw)
        except Exception:
            logger.exception('Failed to parse ICE_SERVERS env; falling back to default')
            ice_servers = [ { 'urls': 'stun:stun.l.google.com:19302' } ]
    else:
        ice_servers = [ { 'urls': 'stun:stun.l.google.com:19302' } ]

    return jsonify({'iceServers': ice_servers})

@socketio.on('connect')
def on_connect():
    logger.info("Client connected: %s", request.sid)
    emit('connected', {'message': 'connected'})

@socketio.on('disconnect')
def on_disconnect():
    global presenter_sid
    sid = request.sid
    logger.info("Client disconnected: %s", sid)
    # if presenter disconnected, notify viewers
    if sid == presenter_sid:
        presenter_sid = None
        logger.info("Presenter disconnected, notifying viewers")
        socketio.emit('presenter_left')
    # if viewer disconnected, remove and notify presenter
    if sid in viewers:
        viewers.pop(sid, None)
        logger.info("Viewer left: %s, remaining viewers: %d", sid, len(viewers))
        if presenter_sid:
            socketio.emit('viewer_left', {'viewer_id': sid}, to=presenter_sid)
        # update viewer count to remaining viewers
        socketio.emit('viewer_count', {'count': len(viewers)})

@socketio.on('presenter_register')
def on_presenter_register(data=None):
    global presenter_sid
    presenter_sid = request.sid
    logger.info("Presenter registered: %s", presenter_sid)
    emit('presenter_registered', {'presenter_id': presenter_sid})

@socketio.on('join_as_viewer')
def on_join_as_viewer(data=None):
    sid = request.sid
    viewers[sid] = True
    logger.info("Viewer joined: %s, total: %d", sid, len(viewers))
    # notify presenter that a new viewer joined (so presenter can create offer)
    if presenter_sid:
        socketio.emit('viewer_joined', {'viewer_id': sid}, to=presenter_sid)
    # update viewer count for all viewers
    socketio.emit('viewer_count', {'count': len(viewers)})

# Signaling messages forwarded by server
# payloads should contain: 'to' (target sid), 'from' (optional), and body (sdp/candidate)
@socketio.on('offer')
def on_offer(data):
    # data: { 'to': <viewer_sid>, 'sdp': <offer_sdp> }
    target = data.get('to')
    if target:
        logger.info("Forwarding offer from %s to %s", request.sid, target)
        socketio.emit('offer', {'from': request.sid, 'sdp': data.get('sdp')}, to=target)
    else:
        logger.warning("Offer missing 'to' field")

@socketio.on('answer')
def on_answer(data):
    # data: { 'to': <presenter_sid>, 'sdp': <answer_sdp> }
    target = data.get('to')
    if target:
        logger.info("Forwarding answer from %s to %s", request.sid, target)
        socketio.emit('answer', {'from': request.sid, 'sdp': data.get('sdp')}, to=target)
    else:
        logger.warning("Answer missing 'to' field")

@socketio.on('ice-candidate')
def on_ice_candidate(data):
    # data: { 'to': <sid>, 'candidate': <candidate-object> }
    target = data.get('to')
    candidate = data.get('candidate')
    if target and candidate:
        logger.debug("Forwarding ICE candidate from %s to %s", request.sid, target)
        socketio.emit('ice-candidate', {'from': request.sid, 'candidate': candidate}, to=target)
    else:
        logger.warning("ICE candidate missing fields")

if __name__ == '__main__':
    host = os.environ.get('HOST', '0.0.0.0')
    port = int(os.environ.get('PORT', 5001))
    debug = os.environ.get('DEBUG', 'True').lower() in ('1', 'true', 'yes')
    logger.info("Starting server on %s:%d (async_mode=%s)", host, port, async_mode)
    socketio.run(app, host=host, port=port, debug=debug)