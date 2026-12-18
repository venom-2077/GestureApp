import {clamp, distance, pinchRatio, isOpenPalm, mapHandToViewport, PinchDetector, scrollPose, zoomPose, MotionGesture} from './gesture-core.mjs';

// MediaPipe is loaded only after Start camera. The interface remains usable without a webcam.
const VISION_VERSION = '0.10.22';
const VISION_CDN = `https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@${VISION_VERSION}`;
const MODEL_URL = 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task';
const $ = id => document.getElementById(id);
const els = {
  video: $('cameraVideo'), overlay: $('cameraOverlay'), cameraBox: $('cameraBox'), cameraEmpty: $('cameraEmpty'),
  cameraButton: $('cameraButton'), cameraBtnText: $('cameraBtnText'), cameraBtnIcon: $('cameraBtnIcon'),
  cameraStatus: $('cameraStatus'), cameraStatusText: $('cameraStatusText'), handStatus: $('handStatus'),
  gestureStatus: $('gestureStatus'), fpsStatus: $('fpsStatus'), gestureFeedback: $('gestureFeedback'),
  cursor: $('gestureCursor'), log: $('activityLog'), toast: $('toast'), workTitle: $('workspaceTitle'),
  workSub: $('workspaceSub'), hitCounter: $('hitCounter'), guide: $('guideDialog'),
  smoothing: $('smoothingSlider'), reach: $('reachSlider'), paintCanvas: $('paintCanvas'),
  paintStage: $('paintStage'), paintEmpty: $('paintEmpty')
};
const ctx = els.paintCanvas.getContext('2d');
const cameraCtx = els.overlay.getContext('2d');
const pinch = new PinchDetector();
const secondaryPinch = new PinchDetector({cooldownMs:130});
const scrollMotion = new MotionGesture(.028,150,90);
const zoomMotion = new MotionGesture(.05,180,180);
let secondaryOwner=null, secondaryTarget=null, labZoom=100, motionLatch=false;
const state = {
  cameraRunning: false, loading: false, model: null, stream: null, mode: 'pointer', paused: false,
  cursor: null, hovered: null, handSeen: false, smoothing: 68, reach: .8,
  hits: 0, brushColor: '#54e4ff', brushSize: 5, strokes: [], activeStroke: null,
  pinchAction: null, lastVideoTime: -1, lastDetectAt: 0, fps: 0, lastFrameAt: 0,
  palmStart: null, palmLatch: false, currentGesture: 'Standby', previousSwipeX: null,
  lastSlideMove: 0, currentSlide: 0, frameToken: 0
};
const slides = [
  {mark:'✳', title:'Beyond the mouse.', text:'Natural hand gestures can become an intuitive interface for interactive experiences.'},
  {mark:'🤏', title:'One pinch. One action.', text:'Stable gesture recognition, instant feedback, and a clear separation between click and drag.'},
  {mark:'✎', title:'Creativity in the air.', text:'Write and sketch with your fingertips. Export your artwork as a PNG for your presentation.'}
];
const connections = [[0,1],[1,2],[2,3],[3,4],[0,5],[5,6],[6,7],[7,8],[5,9],[9,10],[10,11],[11,12],[9,13],[13,14],[14,15],[15,16],[13,17],[0,17],[17,18],[18,19],[19,20]];
let toastTimer;

function toast(message) {
  els.toast.textContent = message;
  els.toast.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => els.toast.classList.remove('show'), 2500);
}
function logAction(message, symbol = '✳') {
  const li = document.createElement('li');
  const marker = document.createElement('span');
  marker.className = 'event-mark'; marker.textContent = symbol;
  const txt = document.createElement('span'); txt.textContent = message;
  li.append(marker, txt);
  els.log.prepend(li);
  while (els.log.children.length > 5) els.log.lastElementChild.remove();
}
function setCameraStatus(active, label) {
  els.cameraStatus.classList.toggle('online', active);
  els.cameraStatusText.textContent = label;
  els.cameraBtnText.textContent = active ? 'Stop camera' : 'Start camera';
  els.cameraBtnIcon.textContent = active ? '■' : '◉';
  els.video.classList.toggle('active', active);
  els.cameraBox.classList.toggle('active', active);
  els.cameraEmpty.hidden = active;
}
function feedback(gesture, sentence) {
  state.currentGesture = gesture;
  els.gestureStatus.textContent = gesture;
  els.gestureFeedback.textContent = sentence;
}
function cancelGesture({preservePinch = false} = {}) {
  if (!preservePinch) pinch.cancel();
  if (state.activeStroke) endStroke();
  state.pinchAction = null;
  state.cursor = null;
  state.previousSwipeX = null;
  els.cursor.classList.remove('show', 'pinched', 'drawing');
  if (state.hovered) state.hovered.classList.remove('gesture-hover');
  state.hovered = null;
  secondaryPinch.cancel();secondaryOwner=secondaryTarget=null;
  scrollMotion.reset();zoomMotion.reset();motionLatch=false;
}
function setMode(mode) {
  if (!['pointer','draw','slides'].includes(mode)) return;
  cancelGesture({preservePinch: true});
  state.mode = mode;
  document.querySelectorAll('[data-mode]').forEach(button => {
    const selected = button.dataset.mode === mode;
    button.classList.toggle('selected', selected);
    button.setAttribute('aria-pressed', String(selected));
  });
  for (const key of ['pointer','draw','slides']) $(key+'Workspace').hidden = (mode !== key);
  els.workTitle.textContent = ({pointer:'INTERACTION PLAYGROUND',draw:'AIR DRAWING STUDIO',slides:'PRESENTATION CONTROL'})[mode];
  els.workSub.textContent = ({pointer:'Pointer mode',draw:'Drawing mode',slides:'Slides mode'})[mode];
  logAction(({pointer:'Pointer control',draw:'Air drawing',slides:'Presentation'})[mode] + ' selected', '↗');
  if (mode === 'draw') requestAnimationFrame(resizeDrawingCanvas);
  if (state.cameraRunning) feedback('Ready', ({pointer:'Pinch to click a target',draw:'Pinch and move to draw',slides:'Pinch an arrow or swipe to navigate'})[mode]);
}
document.querySelectorAll('[data-mode]').forEach(button => button.addEventListener('click', () => setMode(button.dataset.mode)));

function onTarget(target) {
  const alreadyHit = target.classList.contains('hit');
  target.classList.add('hit');
  state.hits++;
  els.hitCounter.textContent = `${state.hits} interaction${state.hits === 1 ? '' : 's'}`;
  logAction(`${target.dataset.target} target clicked`, '✓');
  toast(alreadyHit ? `${target.dataset.target} clicked again!` : `${target.dataset.target} activated!`);
}
document.querySelectorAll('[data-target]').forEach(target => {
  target.addEventListener('click', () => onTarget(target));
  target.addEventListener('contextmenu', event => {event.preventDefault();feedback('RIGHT CLICK',target.dataset.target+' right clicked');logAction(target.dataset.target+' right click','✓');toast('Right click!');});
  target.addEventListener('dblclick', () => {feedback('DOUBLE CLICK',target.dataset.target+' double clicked');logAction(target.dataset.target+' double click','✓');toast('Double click!');});
});
for(let i=1;i<=16;i++){
  const line=document.createElement('div');line.textContent=String(i).padStart(2,'0')+'  ·  Gesture App interaction sample';$('labContent').append(line);
}
function labZoomBy(step){
  labZoom=clamp(labZoom+step*10,50,200);$('labContent').style.fontSize=`${14*labZoom/100}px`;$('labZoom').textContent=`${labZoom}%`;
  feedback(step>0?'ZOOM IN':'ZOOM OUT',`Lab scale: ${labZoom}%`);
}
$('labPlus').addEventListener('click',()=>labZoomBy(1));$('labMinus').addEventListener('click',()=>labZoomBy(-1));
$('labReset').addEventListener('click',()=>{labZoom=100;$('labContent').style.fontSize='14px';$('labZoom').textContent='100%';$('labScroll').scrollTop=0;});
$('resetTargets').addEventListener('click', () => {
  document.querySelectorAll('[data-target]').forEach(el => el.classList.remove('hit'));
  state.hits = 0; els.hitCounter.textContent = '0 interactions';
  logAction('Click targets reset', '↺');
});
$('helpButton').addEventListener('click', () => els.guide.showModal());
$('closeGuide').addEventListener('click', () => els.guide.close());
$('gotIt').addEventListener('click', () => els.guide.close());
$('fullscreenButton').addEventListener('click', async () => {
  try { if (document.fullscreenElement) await document.exitFullscreen(); else await document.documentElement.requestFullscreen(); }
  catch { toast('Fullscreen is not available in this browser.'); }
});
els.smoothing.addEventListener('input', () => {
  state.smoothing = Number(els.smoothing.value);
  $('smoothOutput').textContent = `${state.smoothing}%`;
});
els.reach.addEventListener('input', () => {
  state.reach = Number(els.reach.value) / 100;
  $('reachOutput').textContent = `${els.reach.value}%`;
});

function resizeDrawingCanvas() {
  const rect = els.paintStage.getBoundingClientRect();
  if (!rect.width || !rect.height) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  els.paintCanvas.width = Math.round(rect.width * dpr);
  els.paintCanvas.height = Math.round(rect.height * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  redraw();
}
function normalizedPaintPoint(clientX, clientY) {
  const rect = els.paintCanvas.getBoundingClientRect();
  if (!rect.width || !rect.height) return null;
  if (clientX < rect.left || clientX > rect.right || clientY < rect.top || clientY > rect.bottom) return null;
  return {x: clamp((clientX - rect.left)/rect.width,0,1), y:clamp((clientY - rect.top)/rect.height,0,1)};
}
function strokePoint(point, rect) { return {x:point.x*rect.width, y:point.y*rect.height}; }
function paintStroke(stroke) {
  if (!stroke?.points?.length) return;
  const rect = els.paintCanvas.getBoundingClientRect();
  const p = stroke.points.map(point => strokePoint(point, rect));
  ctx.strokeStyle = stroke.color;
  ctx.fillStyle = stroke.color;
  ctx.lineWidth = stroke.size;
  ctx.lineCap = 'round';
  ctx.lineJoin = 'round';
  if (p.length === 1) {
    ctx.beginPath();ctx.arc(p[0].x,p[0].y,stroke.size/2,0,Math.PI*2);ctx.fill();return;
  }
  ctx.beginPath(); ctx.moveTo(p[0].x,p[0].y);
  for(let i=1;i<p.length-1;i++) {
    ctx.quadraticCurveTo(p[i].x,p[i].y,(p[i].x+p[i+1].x)/2,(p[i].y+p[i+1].y)/2);
  }
  const end = p[p.length-1]; ctx.lineTo(end.x,end.y);ctx.stroke();
}
function redraw() {
  const rect = els.paintCanvas.getBoundingClientRect();
  ctx.clearRect(0,0,rect.width,rect.height);
  for(const stroke of state.strokes) paintStroke(stroke);
  if(state.activeStroke) paintStroke(state.activeStroke);
  els.paintEmpty.classList.toggle('hidden', state.strokes.length > 0 || Boolean(state.activeStroke));
}
function startStroke(clientX, clientY) {
  const p = normalizedPaintPoint(clientX,clientY);
  if(!p || state.activeStroke) return false;
  state.activeStroke = {color:state.brushColor,size:state.brushSize,points:[p]};
  redraw(); return true;
}
function continueStroke(clientX, clientY) {
  if (!state.activeStroke) return;
  const p = normalizedPaintPoint(clientX, clientY);
  if (!p) return;
  const last = state.activeStroke.points.at(-1);
  if (Math.hypot(p.x-last.x,p.y-last.y) < .0015) return;
  state.activeStroke.points.push(p);
  redraw();
}
function endStroke() {
  if (!state.activeStroke) return;
  state.strokes.push(state.activeStroke);state.activeStroke = null;
  redraw(); logAction('Air drawing stroke completed', '✎');
}
els.paintCanvas.addEventListener('pointerdown', event => {
  if (state.mode !== 'draw') return;
  els.paintCanvas.setPointerCapture(event.pointerId);
  startStroke(event.clientX,event.clientY);
});
els.paintCanvas.addEventListener('pointermove', event => {
  if (event.buttons || event.pointerType === 'touch') continueStroke(event.clientX,event.clientY);
});
els.paintCanvas.addEventListener('pointerup',endStroke);
els.paintCanvas.addEventListener('pointercancel',endStroke);
window.addEventListener('resize',resizeDrawingCanvas);
window.addEventListener('resize',resizeCameraOverlay);
const resizeObserver = new ResizeObserver(() => { if (state.mode==='draw') resizeDrawingCanvas(); });
resizeObserver.observe(els.paintStage);
const cameraResizeObserver = new ResizeObserver(resizeCameraOverlay);
cameraResizeObserver.observe(els.cameraBox);
document.querySelectorAll('[data-color]').forEach(button => button.addEventListener('click', () => {
  state.brushColor=button.dataset.color;
  document.querySelectorAll('[data-color]').forEach(b=>b.classList.toggle('active',b===button));
}));
function setBrushSize(value){state.brushSize=clamp(value,2,24);$('brushSizeDisplay').textContent=`${state.brushSize}px`;}
$('smallerBrush').addEventListener('click',()=>setBrushSize(state.brushSize-2));
$('largerBrush').addEventListener('click',()=>setBrushSize(state.brushSize+2));
$('undoButton').addEventListener('click',()=>{endStroke();state.strokes.pop();redraw();logAction('Last stroke undone','↶');});
$('clearButton').addEventListener('click',()=>{state.activeStroke=null;state.strokes=[];redraw();logAction('Canvas cleared','⌫');});
$('saveButton').addEventListener('click',()=>{
  // Composite onto a dark background for a consistent exported PNG.
  const source=els.paintCanvas; const exportCanvas=document.createElement('canvas');
  exportCanvas.width=source.width;exportCanvas.height=source.height;
  const context=exportCanvas.getContext('2d');context.fillStyle='#0e1932';context.fillRect(0,0,source.width,source.height);
  context.drawImage(source,0,0);
  const a=document.createElement('a');a.download='gestureflow-artwork.png';a.href=exportCanvas.toDataURL('image/png');a.click();
  toast('Your drawing was saved as a PNG.');logAction('Artwork exported as PNG','↓');
});

function renderSlide() {
  const slide=slides[state.currentSlide];
  $('slideGraphic').textContent=slide.mark;
  $('slideTitle').textContent=slide.title;$('slideText').textContent=slide.text;
  $('slideIndexLabel').textContent=`0${state.currentSlide+1} / 0${slides.length}`;
  $('slideDots').innerHTML=slides.map((_,i)=>`<i class="${i===state.currentSlide?'on':''}"></i>`).join('');
  $('prevSlide').disabled=state.currentSlide===0;$('nextSlide').disabled=state.currentSlide===slides.length-1;
}
function slideBy(offset){const next=clamp(state.currentSlide+offset,0,slides.length-1);if(next===state.currentSlide)return;state.currentSlide=next;renderSlide();logAction(`Slide ${next+1} of ${slides.length}`,'▣');}
$('prevSlide').addEventListener('click',()=>slideBy(-1));
$('nextSlide').addEventListener('click',()=>slideBy(1));
renderSlide();

function updateHovered() {
  if (state.hovered) state.hovered.classList.remove('gesture-hover');
  state.hovered = null;
  if (!state.cursor || state.paused || !state.cameraRunning) return;
  const match = document.elementFromPoint(state.cursor.x, state.cursor.y)?.closest('[data-gesture-click]');
  if (match && !match.disabled && match.getClientRects().length && !match.closest('[hidden]')) {
    state.hovered=match;
    match.classList.add('gesture-hover');
  }
}
function burst(x,y) {
  const el=document.createElement('span');el.className='click-burst';el.style.left=`${x}px`;el.style.top=`${y}px`;
  document.body.append(el);setTimeout(()=>el.remove(),460);
}
function clickAtCursor() {
  if (!state.cursor) return false;
  updateHovered();
  if (!state.hovered) return false;
  const target=state.hovered;
  const {x,y}=state.cursor;
  target.click();
  burst(x,y);
  feedback('CLICK','Pinch click detected!');
  return true;
}
function moveCursor(tip) {
  const target=mapHandToViewport(tip, window.innerWidth, window.innerHeight,state.reach);
  if (!state.cursor) state.cursor=target;
  else {
    // High smoothing slider = more stable, lower per-frame gain.
    const alpha=.55-(state.smoothing/100)*.45;
    const dx=target.x-state.cursor.x,dy=target.y-state.cursor.y;
    const fast=Math.min(Math.hypot(dx,dy)/240,.20);
    const factor=clamp(alpha+fast,.10,.78);
    state.cursor={x:state.cursor.x+factor*dx,y:state.cursor.y+factor*dy};
  }
  els.cursor.style.left=`${state.cursor.x}px`;els.cursor.style.top=`${state.cursor.y}px`;
  els.cursor.classList.add('show');
  updateHovered();
  if (state.activeStroke && state.pinchAction==='drawing') continueStroke(state.cursor.x,state.cursor.y);
}
function onPinchStart() {
  els.cursor.classList.add('pinched');
  // Clicking action buttons remains available in EVERY mode, including drawing mode.
  if (clickAtCursor()) {state.pinchAction='button';return;}
  if (state.mode==='draw' && state.cursor && startStroke(state.cursor.x,state.cursor.y)) {
    state.pinchAction='drawing';els.cursor.classList.add('drawing');feedback('DRAWING','Move your pinched hand to draw');
    return;
  }
  state.pinchAction='none';
  feedback('PINCH','Pinch recognized — move over an interactive target');
}
function onPinchEnd() {
  els.cursor.classList.remove('pinched','drawing');
  if(state.pinchAction==='drawing')endStroke();
  state.pinchAction=null;
  if(state.cameraRunning&&!state.paused) feedback('TRACKING','Move your index finger to control the cursor');
}
function cancelHand() {
  state.handSeen=false;els.handStatus.textContent='Not detected';
  cancelGesture();
  state.palmStart=null;state.palmLatch=false;
  feedback(state.paused?'PAUSED':'Searching','Show one hand to the webcam');
}

function resizeCameraOverlay(){
  const rect=els.cameraBox.getBoundingClientRect(), dpr=Math.min(window.devicePixelRatio||1,2);
  els.overlay.width=Math.round(rect.width*dpr);els.overlay.height=Math.round(rect.height*dpr);
  cameraCtx.setTransform(dpr,0,0,dpr,0,0);
}
function drawSkeleton(landmarks) {
  const W=els.cameraBox.clientWidth,H=els.cameraBox.clientHeight;
  cameraCtx.clearRect(0,0,W,H);
  if(!landmarks) return;
  // Match CSS object-fit:cover after the video is horizontally mirrored.
  const vw=els.video.videoWidth||640,vh=els.video.videoHeight||480;
  const scale=Math.max(W/vw,H/vh),offsetX=(W-vw*scale)/2,offsetY=(H-vh*scale)/2;
  const p=landmarks.map(point=>({x:(1-point.x)*vw*scale+offsetX,y:point.y*vh*scale+offsetY}));
  cameraCtx.lineWidth=2;cameraCtx.strokeStyle='rgba(106,238,255,.85)';cameraCtx.lineCap='round';
  for(const [a,b] of connections){cameraCtx.beginPath();cameraCtx.moveTo(p[a].x,p[a].y);cameraCtx.lineTo(p[b].x,p[b].y);cameraCtx.stroke();}
  p.forEach((point,i)=>{cameraCtx.beginPath();cameraCtx.fillStyle=i===8?'#ff7aa4':'#95d7fc';cameraCtx.arc(point.x,point.y,i===8?5:2.7,0,Math.PI*2);cameraCtx.fill();});
}
function handlePalm(landmarks,now) {
  if(isOpenPalm(landmarks)) {
    if (state.palmStart === null) state.palmStart=now;
    else if(!state.palmLatch && now-state.palmStart>=1050) {
      state.palmLatch=true;
      state.paused=!state.paused;
      cancelGesture();
      const text=state.paused?'Controller paused (hold open palm to resume)':'Controller resumed';
      feedback(state.paused?'PAUSED':'TRACKING',text);
      logAction(text,state.paused?'Ⅱ':'▶');toast(text);
    }
    return true;
  }
  state.palmStart=null;state.palmLatch=false;
  return false;
}
function handleHand(landmarks,now) {
  state.handSeen=true;
  els.handStatus.textContent='1 hand detected';
  const palm=handlePalm(landmarks,now);
  if(state.paused || palm){
    if(state.pinchAction==='drawing')endStroke();
    pinch.cancel();state.pinchAction=null;
    secondaryPinch.cancel();secondaryOwner=secondaryTarget=null;scrollMotion.reset();zoomMotion.reset();motionLatch=true;
    els.cursor.classList.remove('show','pinched','drawing');
    if(state.hovered)state.hovered.classList.remove('gesture-hover');state.hovered=null;
    if(!state.paused) feedback('OPEN PALM','Keep your palm open to pause / resume');
    return;
  }
  zoomMotion.reset();
  if(state.mode==='pointer' && !pinch.active && !secondaryOwner && scrollPose(landmarks)){
    const ticks=scrollMotion.update((landmarks[0].y+landmarks[9].y)/2,now);
    if(ticks){$('labScroll').scrollTop+=ticks*42;feedback(ticks>0?'SCROLL DOWN':'SCROLL UP','Two-finger scroll');}
    else feedback('SCROLL READY','Move the hand vertically');
    motionLatch=true;return;
  }
  scrollMotion.reset();
  const ratios=[pinchRatio(landmarks),pinchRatio(landmarks,12),pinchRatio(landmarks,16)];
  if(motionLatch){if(ratios.every(r=>r>.58))motionLatch=false;else return;}
  moveCursor(landmarks[8]);
  const order=[0,1,2].sort((a,b)=>ratios[a]-ratios[b]);
  const owner=ratios[order[0]]<.36 && ratios[order[1]]-ratios[order[0]]>=.07?order[0]:null;
  if(state.mode==='pointer' && !pinch.active && (secondaryOwner!==null || owner===1 || owner===2)){
    if(secondaryOwner===null){secondaryOwner=owner;secondaryTarget=state.hovered?.closest('[data-target]')||null;}
    const event=secondaryPinch.update(ratios[secondaryOwner],now);
    if(event==='end'){
      if(secondaryTarget){secondaryTarget.dispatchEvent(new MouseEvent(secondaryOwner===1?'contextmenu':'dblclick',{bubbles:true,cancelable:true}));}
      secondaryOwner=secondaryTarget=null;
    }else if(!secondaryPinch.active && ratios[secondaryOwner]>.58){secondaryPinch.cancel();secondaryOwner=secondaryTarget=null;}
    return;
  }
  const ratio=(state.mode!=='pointer'||pinch.active||owner===0)?ratios[0]:99;
  const action=pinch.update(ratio,now);
  if(action==='start')onPinchStart();
  else if(action==='end')onPinchEnd();
  else if(!pinch.active && state.pinchAction===null) feedback('TRACKING',state.mode==='draw'?'Pinch to draw on the canvas':'Move your finger, then pinch to click');
  if(state.mode==='slides'&&!pinch.active){
    const x=1-landmarks[8].x;
    if(state.previousSwipeX===null)state.previousSwipeX=x;
    else if(now-state.lastSlideMove>800 && Math.abs(x-state.previousSwipeX)>.23){
      slideBy(x>state.previousSwipeX?1:-1);state.lastSlideMove=now;state.previousSwipeX=x;
    }else if(Math.abs(x-state.previousSwipeX)<.06)state.previousSwipeX=state.previousSwipeX*.96+x*.04;
  }else state.previousSwipeX=null;
}

function detectLoop(token) {
  if (!state.cameraRunning || token!==state.frameToken) return;
  requestAnimationFrame(()=>detectLoop(token));
  if (document.hidden || els.video.readyState<2) return;
  const now=performance.now();
  if (now-state.lastDetectAt<34 || els.video.currentTime===state.lastVideoTime) return;
  state.lastDetectAt=now;state.lastVideoTime=els.video.currentTime;
  try {
    const result=state.model.detectForVideo(els.video,now);
    if (state.lastFrameAt) state.fps=state.fps ? state.fps*.82+(1000/(now-state.lastFrameAt))*.18 : 1000/(now-state.lastFrameAt);
    state.lastFrameAt=now;els.fpsStatus.textContent=`${Math.round(state.fps)} FPS`;
    const hands=result.landmarks||[];
    if(hands.length>=2){
      drawSkeleton(hands[0]);els.handStatus.textContent='2 hands detected';
      if(state.mode==='pointer'&&!state.paused&&hands.slice(0,2).every(zoomPose)){
        pinch.cancel();secondaryPinch.cancel();secondaryOwner=secondaryTarget=null;scrollMotion.reset();motionLatch=true;
        if(state.activeStroke)endStroke();state.pinchAction=null;
        const step=zoomMotion.update(distance(hands[0][8],hands[1][8]),now);
        if(step)labZoomBy(step);else feedback('ZOOM READY','Spread or close both index fingers');
      }else{cancelGesture();motionLatch=true;feedback('TRACKING','Use one hand, or both index fingers to zoom');}
    }else if(hands.length){drawSkeleton(hands[0]);handleHand(hands[0],now);}
    else{drawSkeleton(null);cancelHand();}
  }catch(err){
    console.error('Hand tracking error',err);
    toast('Tracking error. Restart camera to retry.');stopCamera();
  }
}
async function startCamera() {
  if(state.cameraRunning||state.loading)return;
  if(!navigator.mediaDevices?.getUserMedia) {
    toast('Camera access needs HTTPS or localhost. Deploy the site over HTTPS.');return;
  }
  state.loading=true;els.cameraButton.disabled=true;els.cameraBtnText.textContent='Opening camera...';
  try {
    const stream=await navigator.mediaDevices.getUserMedia({audio:false,video:{facingMode:'user',width:{ideal:640},height:{ideal:480},frameRate:{ideal:30}}});
    state.stream=stream;els.video.srcObject=stream;
    await els.video.play();
    els.cameraBtnText.textContent='Loading AI...';
    if(!state.model) {
      const {FilesetResolver,HandLandmarker}=await import(`${VISION_CDN}/vision_bundle.mjs`);
      const vision=await FilesetResolver.forVisionTasks(`${VISION_CDN}/wasm`);
      state.model=await HandLandmarker.createFromOptions(vision,{
        baseOptions:{modelAssetPath:MODEL_URL,delegate:'CPU'},
        runningMode:'VIDEO',numHands:2,minHandDetectionConfidence:.6,minHandPresenceConfidence:.55,minTrackingConfidence:.6
      });
    }
    state.cameraRunning=true;state.paused=false;state.frameToken++;
    state.lastVideoTime=-1;state.lastDetectAt=0;state.lastFrameAt=0;state.fps=0;
    setCameraStatus(true,'LIVE');resizeCameraOverlay();
    feedback('SEARCHING','Show your hand to the camera');
    logAction('Camera started; tracking locally','◉');
    detectLoop(state.frameToken);
  }catch(err){
    console.error('Could not start camera/hand model:',err);
    const message=err?.name==='NotAllowedError'?'Camera permission denied. Allow access in browser settings.':
      err?.name==='NotFoundError'?'No webcam found. Connect a camera and retry.':
      'Could not initialize the camera or AI model. Check internet and camera permissions.';
    toast(message);logAction(message,'!');
    if(state.stream){state.stream.getTracks().forEach(track=>track.stop());state.stream=null;}
    els.video.srcObject=null;
    setCameraStatus(false,'OFFLINE');
  }finally{state.loading=false;els.cameraButton.disabled=false;}
}
function stopCamera() {
  state.cameraRunning=false;state.frameToken++;
  if(state.stream){state.stream.getTracks().forEach(track=>track.stop());state.stream=null;}
  els.video.pause();els.video.srcObject=null;
  state.paused=false;cancelHand();drawSkeleton(null);
  els.fpsStatus.textContent='— FPS';setCameraStatus(false,'OFFLINE');
  feedback('Standby','Camera stopped — start again to interact');
  logAction('Camera stopped','■');
}
els.cameraButton.addEventListener('click',()=>state.cameraRunning?stopCamera():startCamera());
window.addEventListener('beforeunload',()=>{state.stream?.getTracks().forEach(track=>track.stop());});
document.addEventListener('visibilitychange',()=>{if(document.hidden){pinch.cancel();if(state.activeStroke)endStroke();state.pinchAction=null;}});

// Initial state / friendly mouse-driven demo prior to camera permission.
setCameraStatus(false,'OFFLINE');
feedback('Standby','Waiting for your hand...');

// Installability: after HTTPS deployment Chrome/Edge may offer "Install app".
if ('serviceWorker' in navigator && window.isSecureContext) {
  window.addEventListener('load', () => navigator.serviceWorker.register('./sw.js').catch(console.warn));
}
