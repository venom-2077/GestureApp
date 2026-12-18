// Dependency-free gesture math. Safe to unit-test without a camera or browser.
export const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
export const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
export function pinchRatio(landmarks, tip=8) {
  return distance(landmarks[4], landmarks[tip]) / Math.max(distance(landmarks[5], landmarks[17]), 0.001);
}
const extended = (p,tip,pip,mcp,r=1.36) => distance(p[tip],p[mcp]) > distance(p[pip],p[mcp])*r;
export const scrollPose = p => extended(p,8,6,5) && extended(p,12,10,9) && !extended(p,16,14,13,1.25) && !extended(p,20,18,17,1.25) && pinchRatio(p)>0.68 && pinchRatio(p,12)>0.68;
export const zoomPose = p => extended(p,8,6,5) && !extended(p,12,10,9,1.25) && !extended(p,16,14,13,1.25) && !extended(p,20,18,17,1.25);
export class MotionGesture {
  constructor(step,dwell=160,cooldown=120) {Object.assign(this,{step,dwell,cooldown});this.reset();}
  reset(){this.since=null;this.anchor=null;this.previous=null;this.last=null;}
  update(value,now){
    if(value===null){this.reset();return 0;}
    if(this.since===null){this.since=now;this.anchor=this.previous=value;return 0;}
    this.previous += .65*(value-this.previous);
    if(now-this.since<this.dwell){this.anchor=this.previous;return 0;}
    const delta=this.previous-this.anchor;
    if(Math.abs(delta)<this.step || (this.last!==null && now-this.last<this.cooldown))return 0;
    this.anchor=this.previous=value;this.last=now;return Math.sign(delta);
  }
}
export function isOpenPalm(landmarks) {
  const raised = [8, 12, 16, 20].every((tip, i) => landmarks[tip].y < landmarks[[6, 10, 14, 18][i]].y);
  const thumbWide = distance(landmarks[4], landmarks[2]) / Math.max(distance(landmarks[0], landmarks[9]), 0.001) > 0.55;
  return raised && thumbWide;
}
export function mapHandToViewport(tip, width, height, reach = 0.80) {
  const margin = (1 - reach) / 2;
  return {
    x: clamp(((1 - tip.x) - margin) / reach, 0, 1) * (width - 1),
    y: clamp((tip.y - margin) / reach, 0, 1) * (height - 1)
  };
}
export class PinchDetector {
  constructor({start = 0.36, end = 0.58, stableFrames = 2, cooldownMs = 180} = {}) {
    this.start = start;
    this.end = end;
    this.stableFrames = stableFrames;
    this.cooldownMs = cooldownMs;
    this.active = false;
    this.frames = 0;
    this.nextAllowed = 0;
  }
  update(ratio, now) {
    if (this.active) {
      if (ratio > this.end) {
        this.active = false;
        this.frames = 0;
        this.nextAllowed = now + this.cooldownMs;
        return 'end';
      }
      return null;
    }
    if (ratio < this.start && now >= this.nextAllowed) {
      this.frames += 1;
      if (this.frames >= this.stableFrames) {
        this.active = true;
        this.frames = 0;
        return 'start';
      }
    } else {
      this.frames = 0;
    }
    return null;
  }
  cancel() {
    const wasActive = this.active;
    this.active = false;
    this.frames = 0;
    return wasActive;
  }
}
