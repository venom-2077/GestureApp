import test from 'node:test';
import assert from 'node:assert/strict';
import {mapHandToViewport,PinchDetector,pinchRatio,clamp,isOpenPalm,MotionGesture} from './gesture-core.mjs';

test('motion waits for confirmation and stops when stationary',()=>{
  const motion=new MotionGesture(.05,150,120);
  assert.equal(motion.update(.3,0),0);
  assert.equal(motion.update(.3,100),0);
  assert.equal(motion.update(.5,180),1);
  for(let i=0;i<30;i++)assert.equal(motion.update(.5,200+i*40),0);
  assert.equal(motion.update(.3,1500),-1);
  assert.equal(motion.update(null,1550),0);
});
test('pinch ratio supports middle and ring fingers',()=>{
  const p=Array.from({length:21},()=>({x:0,y:0}));
  p[17]={x:1,y:0};p[12]={x:.2,y:0};p[16]={x:.7,y:0};
  assert.equal(pinchRatio(p,12),.2);assert.equal(pinchRatio(p,16),.7);
});

test('screen coordinates mirror webcam and clamp to screen', () => {
  assert.equal(mapHandToViewport({x:.9,y:.1},1001,501).x,0);
  assert.equal(mapHandToViewport({x:.1,y:.9},1001,501).x,1000);
  assert.equal(mapHandToViewport({x:.5,y:.5},1001,501).y,250);
  assert.equal(clamp(-10,0,2),0);
});
test('pinch requires two frames, has hysteresis, and only starts once per hold', () => {
  const pinch=new PinchDetector();
  assert.equal(pinch.update(.21,100),null);
  assert.equal(pinch.update(.19,140),'start');
  assert.equal(pinch.update(.26,180),null);
  assert.equal(pinch.update(.42,220),null);
  assert.equal(pinch.update(.63,260),'end');
  assert.equal(pinch.update(.21,300),null);
  assert.equal(pinch.update(.21,450),null);
  assert.equal(pinch.update(.20,490),'start');
  assert.equal(pinch.cancel(),true);
});
test('intermittent spurious pinch is ignored', () => {
  const pinch=new PinchDetector();
  assert.equal(pinch.update(.2,0),null);
  assert.equal(pinch.update(.9,33),null);
  assert.equal(pinch.update(.2,66),null);
  assert.equal(pinch.active,false);
});
test('pinch ratio normalizes to palm size', () => {
  const lm=Array.from({length:21},()=>({x:0,y:0}));
  lm[5]={x:0,y:0};lm[17]={x:1,y:0};lm[4]={x:.25,y:0};lm[8]={x:.40,y:0};
  assert.ok(Math.abs(pinchRatio(lm)-.15)<1e-6);
});
test('open palm uses all four raised fingers and extended thumb', () => {
  const lm=Array.from({length:21},()=>({x:0,y:.5}));
  lm[0]={x:.3,y:.9};lm[9]={x:.3,y:.5};lm[2]={x:.32,y:.6};lm[4]={x:.7,y:.4};
  for(const [t,p] of [[8,6],[12,10],[16,14],[20,18]]){lm[t]={x:.5,y:.1};lm[p]={x:.5,y:.3};}
  assert.equal(isOpenPalm(lm),true);
  lm[8]={x:.5,y:.8}; assert.equal(isOpenPalm(lm),false);
});
