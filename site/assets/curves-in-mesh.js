/* The interactive figure of docs/CURVES_IN_MESH.md: a point of a triangle as a
   weighted average of its corners, reached from A along the edges AB and AC. Plain script,
   no dependency; the words come from the figure's data-words. */
(function(){
var root=document.getElementById('demo'),words=JSON.parse(root.getAttribute('data-words')),svg=document.getElementById('bary'),$=function(i){return document.getElementById(i)};
var NAMES=['A','B','C'],START=[[100,360],[420,360],[260,40]],W0=[.25,.5,.25];
var V=START.map(function(v){return v.slice()}),w=W0.slice();
var U=40; // pixels per unit
function P(){return [0,1].map(function(k){return w[0]*V[0][k]+w[1]*V[1][k]+w[2]*V[2][k]})}
function pts(l){return l.map(function(q){return q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ')}
function u(q){return '('+((q[0]-100)/U).toFixed(1)+','+((360-q[1])/U).toFixed(1)+')'}
function f(x){return x.toFixed(2)}
function render(){
  var p=P(),A=V[0],B=V[1],C=V[2];
  $('tri').setAttribute('points',pts(V));
  var cx=(A[0]+B[0]+C[0])/3,cy=(A[1]+B[1]+C[1])/3;
  for(var i=0;i<3;i++){
    $('v'+NAMES[i]).setAttribute('transform','translate('+V[i]+')');
    var dx=V[i][0]-cx,dy=V[i][1]-cy,d=Math.hypot(dx,dy)||1;
    var lx=V[i][0]+dx/d*46,ly=V[i][1]+dy/d*46;
    var l=$('l'+NAMES[i]);l.setAttribute('x',lx);l.setAttribute('y',ly-4);l.textContent=NAMES[i]+' '+u(V[i]);
    var m=$('w'+NAMES[i]);m.setAttribute('x',lx);m.setAttribute('y',ly+15);m.textContent='w'+NAMES[i]+' = '+f(w[i]);
  }
  $('pp').setAttribute('transform','translate('+p+')');
  $('dAG').setAttribute('d','M'+A+'L'+p);$('lG').setAttribute('x',p[0]+10);$('lG').setAttribute('y',p[1]-10);
  var Q=[A[0]+w[1]*(B[0]-A[0]),A[1]+w[1]*(B[1]-A[1])];
  $('fAB').setAttribute('d','M'+A+'L'+B);$('fAC').setAttribute('d','M'+A+'L'+C);
  $('dAQ').setAttribute('d','M'+A+'L'+Q);$('dQP').setAttribute('d','M'+Q+'L'+p);
  var mm=function(id,a,b,t){var e=$(id);e.setAttribute('x',(a[0]+b[0])/2+(id==='mB'?0:44));e.setAttribute('y',(a[1]+b[1])/2+(id==='mB'?22:4));e.textContent=t};
  mm('mB',A,Q,'');mm('mC',Q,p,'');
  // wB·AB and wC·AC: the weight with its index, the vector with its arrow above.
  [['mB','B','AB','hB'],['mC','C','AC','hC']].forEach(function(t){
    var e=$(t[0]);e.innerHTML='w<tspan baseline-shift="sub" font-size="10">'+t[1]+'</tspan>·'+t[2];
    var n=e.textContent.length,x0=e.getStartPositionOfChar(n-2).x,x1=e.getEndPositionOfChar(n-1).x,y=e.getStartPositionOfChar(n-1).y-14;
    $(t[3]).setAttribute('d','M'+x0+' '+y+'H'+x1+'M'+(x1-4)+' '+(y-3)+'L'+x1+' '+y+'L'+(x1-4)+' '+(y+3));
  });
}
function local(e){var r=svg.getBoundingClientRect();return [(e.clientX-r.left)*520/r.width,(e.clientY-r.top)*450/r.height-30]}
function bary(q){
  var A=V[0],B=V[1],C=V[2],d=(B[1]-C[1])*(A[0]-C[0])+(C[0]-B[0])*(A[1]-C[1]);
  if(Math.abs(d)<1e-9)return null;
  var a=((B[1]-C[1])*(q[0]-C[0])+(C[0]-B[0])*(q[1]-C[1]))/d,b=((C[1]-A[1])*(q[0]-C[0])+(A[0]-C[0])*(q[1]-C[1]))/d;
  var r=[a,b,1-a-b].map(function(x){return Math.max(0,x)}),s=r[0]+r[1]+r[2]||1;
  return r.map(function(x){return x/s});
}
var drag=null;
[['vA',0],['vB',1],['vC',2],['pp',3]].forEach(function(t){
  var el=$(t[0]);el.style.touchAction='none';
  el.addEventListener('pointerdown',function(e){drag=t[1];el.setPointerCapture(e.pointerId);e.preventDefault()});
  el.addEventListener('pointermove',function(e){
    if(drag!==t[1])return;var q=local(e);
    if(drag<3){V[drag]=[Math.min(490,Math.max(30,q[0])),Math.min(350,Math.max(30,q[1]))]}
    else{var r=bary(q);if(r)w=r}
    render();
  });
  var end=function(){drag=null};el.addEventListener('pointerup',end);el.addEventListener('pointercancel',end);
});
render();
})();
