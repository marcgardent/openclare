/* The interactive figure of docs/CURVES_ROLLED.md: a Bezier segment drawn on
   the unfolded sheet of two faces hinged along an edge, and the same segment
   folded. Left, the sheet (the chart of the start of the segment); right, the
   two faces folded by an angle. Three lines are compared: the segment rolled
   (what the engine does: the sheet, folded), the 3D Bezier of the same four
   points laid on the nearest place of the faces (what the add-on did before
   and still does where rolling fails, without its gap closing), and the
   shortest path between the two ends. Plain script, no dependency; the words
   come from the figure's data-words. */
(function(){
var root=document.getElementById('roll'),words=JSON.parse(root.getAttribute('data-words')),$=function(i){return document.getElementById(i)};
var S=100,OX=190,OY=345,W=1.8,H=2.8;            // the sheet: pixels per unit, origin on the hinge foot
var START={c0:[-0.5,0.4],h1:[-0.9,1.9],h2:[0.9,1.9],c3:[0.5,0.4]};
var P={},theta=90,steps=12,showProj=true,showGeo=true;
function reset(){for(var k in START)P[k]=START[k].slice();theta=90;steps=12}
reset();
var rad=function(d){return d*Math.PI/180};
function f(x,n){return x.toFixed(n==null?2:n)}
function px(q){return [OX+q[0]*S,OY-q[1]*S]}
function ptsAttr(l){return l.map(function(q){return q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ')}
// The sheet folded: the left face stays in its plane, the right one turns about the hinge (the y axis) away from the viewer.
function fold(q){var c=Math.cos(rad(theta)),s=Math.sin(rad(theta));return q[0]<0?[q[0],q[1],0]:[q[0]*c,q[1],-q[0]*s]}
function tangent(from,d){var c=Math.cos(rad(theta)),s=Math.sin(rad(theta));return from[0]<0?[d[0],d[1],0]:[d[0]*c,d[1],-d[0]*s]}
var PITCH=rad(24),S2=62,CX=205,CY=262;
function view(p){
  var YAW=rad(-theta/2+20);   // the camera looks along the bisector of the two faces, a little to the side
  var x=p[0]*Math.cos(YAW)+p[2]*Math.sin(YAW),z=-p[0]*Math.sin(YAW)+p[2]*Math.cos(YAW),y=p[1];
  var y2=y*Math.cos(PITCH)-z*Math.sin(PITCH);
  return [CX+x*S2,CY-y2*S2];
}
function cubic(k,t){var a=P.c0,b=P.h1,c=P.h2,d=P.c3,s=1-t;
  return [0,1].map(function(i){return s*s*s*a[i]+3*s*s*t*b[i]+3*s*t*t*c[i]+t*t*t*d[i]}) }
// The rolled line in the sheet: the steps of the planar curve and the places where they cross the hinge.
function rolled(n){
  var out=[cubic(0,0)];
  for(var k=1;k<=n;k++){
    var a=out[out.length-1],b=cubic(0,k/n);
    if((a[0]<0)!==(b[0]<0)&&a[0]!==0){var r=(0-a[0])/(b[0]-a[0]);out.push([0,a[1]+r*(b[1]-a[1])]);}
    out.push(b);
  }
  return out;
}
function across(a,b){var out=[a];if((a[0]<0)!==(b[0]<0)){var r=(0-a[0])/(b[0]-a[0]);out.push([0,a[1]+r*(b[1]-a[1])])}out.push(b);return out}
function sub(a,b){return [a[0]-b[0],a[1]-b[1],a[2]-b[2]]}
function len3(a){return Math.hypot(a[0],a[1],a[2])}
function bez3(p,t){var s=1-t;return [0,1,2].map(function(i){return s*s*s*p[0][i]+3*s*s*t*p[1][i]+3*s*t*t*p[2][i]+t*t*t*p[3][i]})}
// The nearest place of the two faces to a point in space.
function nearest(p){
  var c=Math.cos(rad(theta)),s=Math.sin(rad(theta)),best=null;
  var y=Math.min(H,Math.max(0,p[1]));
  var l=[Math.min(0,Math.max(-W,p[0])),y,0];
  var d=Math.min(W,Math.max(0,p[0]*c-p[2]*s));
  var r=[d*c,y,-d*s];
  [l,r].forEach(function(q){var e=len3(sub(p,q));if(!best||e<best[0])best=[e,q]});
  return best[1];
}
function projected(){
  var p0=fold(P.c0),p3=fold(P.c3);
  var p1=[0,1,2].map(function(i){return p0[i]+tangent(P.c0,[P.h1[0]-P.c0[0],P.h1[1]-P.c0[1]])[i]});
  var p2=[0,1,2].map(function(i){return p3[i]+tangent(P.c3,[P.h2[0]-P.c3[0],P.h2[1]-P.c3[1]])[i]});
  var ctrl=[p0,p1,p2,p3],line=[];
  for(var k=0;k<=80;k++)line.push(nearest(bez3(ctrl,k/80)));
  return {ctrl:ctrl,line:line};
}
function nearLine(p,line){var best=1e9;for(var i=0;i<line.length-1;i++){
  var a=line[i],b=line[i+1],ab=sub(b,a),ap=sub(p,a),L=ab[0]*ab[0]+ab[1]*ab[1]+ab[2]*ab[2],t=L>0?Math.max(0,Math.min(1,(ap[0]*ab[0]+ap[1]*ab[1]+ap[2]*ab[2])/L)):0;
  var q=[a[0]+t*ab[0],a[1]+t*ab[1],a[2]+t*ab[2]];best=Math.min(best,len3(sub(p,q)))}return best}
function sheetLen(l){var s=0;for(var i=0;i<l.length-1;i++)s+=Math.hypot(l[i+1][0]-l[i][0],l[i+1][1]-l[i][1]);return s}
var pointer={c0:'c0',h1:'h1',h2:'h2',c3:'c3'};
function render(){
  // the sheet
  $('rsL').setAttribute('points',ptsAttr([px([-W,0]),px([0,0]),px([0,H]),px([-W,H])]));
  $('rsR').setAttribute('points',ptsAttr([px([0,0]),px([W,0]),px([W,H]),px([0,H])]));
  var line=rolled(steps),geo=across(P.c0,P.c3);
  $('rLine').setAttribute('points',ptsAttr(line.map(px)));
  $('rGeo').setAttribute('points',ptsAttr(geo.map(px)));
  $('rHandles').setAttribute('d','M'+px(P.c0)+'L'+px(P.h1)+'M'+px(P.c3)+'L'+px(P.h2));
  var dots='';line.forEach(function(q,i){dots+='<circle cx="'+px(q)[0].toFixed(1)+'" cy="'+px(q)[1].toFixed(1)+'" r="'+((i>0&&i<line.length-1)?2.6:0)+'"/>'});
  $('rDots').innerHTML=dots;
  var hinge=line.filter(function(q){return q[0]===0});
  $('rCross').innerHTML=hinge.map(function(q){return '<circle cx="'+px(q)[0].toFixed(1)+'" cy="'+px(q)[1].toFixed(1)+'" r="5.5"/>'}).join('');
  ['c0','h1','h2','c3'].forEach(function(k){var q=px(P[k]);$('g'+k).setAttribute('transform','translate('+q[0].toFixed(1)+','+q[1].toFixed(1)+')')});
  $('rGeo').style.display=showGeo?'':'none';
  // the folded faces
  var F=function(q){return view(fold(q))};
  $('fL').setAttribute('points',ptsAttr([[-W,0],[0,0],[0,H],[-W,H]].map(F)));
  $('fR').setAttribute('points',ptsAttr([[0,0],[W,0],[W,H],[0,H]].map(F)));
  $('fHinge').setAttribute('d','M'+F([0,0])+'L'+F([0,H]));
  $('fLine').setAttribute('points',ptsAttr(line.map(F)));
  $('fGeo').setAttribute('points',ptsAttr(geo.map(F)));
  $('fGeo').style.display=showGeo?'':'none';
  var pr=projected(),pv=pr.line.map(view);
  $('fProj').setAttribute('points',ptsAttr(pv));
  $('fProjDots').innerHTML=pv.filter(function(_,i){return i%4===0}).map(function(q){return '<circle cx="'+q[0].toFixed(1)+'" cy="'+q[1].toFixed(1)+'" r="2.2"/>'}).join('');
  $('fCtrl').setAttribute('points',ptsAttr(pr.ctrl.map(view)));
  $('fCtrlDots').innerHTML=pr.ctrl.map(function(p,i){var q=view(p);return '<circle cx="'+q[0].toFixed(1)+'" cy="'+q[1].toFixed(1)+'" r="'+(i===0||i===3?0:3.5)+'"/>'}).join('');
  ['fProj','fProjDots','fCtrl','fCtrlDots'].forEach(function(i){$(i).style.display=showProj?'':'none'});
  var e0=view(fold(P.c0)),e3=view(fold(P.c3));
  $('fE0').setAttribute('transform','translate('+e0+')');$('fE3').setAttribute('transform','translate('+e3+')');
  // the numbers
  var dense=rolled(200).map(fold),chord=Math.hypot(P.c3[0]-P.c0[0],P.c3[1]-P.c0[1]);
  var gap=0;pr.line.forEach(function(p){gap=Math.max(gap,nearLine(p,dense))});
  var L=sheetLen(rolled(200));
  var t=words.rolled+': '+words.length+' '+f(L)+'   ('+words.chart+')\n'
    +words.shortest+': '+words.length+' '+f(chord)+'\n';
  if(showProj)t+=words.gap+': '+f(gap/chord)+' '+words.ofchord;
  else t+=words.gap+': '+words.hidden;
  $('rOut').textContent=t;
  $('rTheta').textContent=Math.round(theta)+'°';$('rSteps').textContent=steps;
  $('rLegendP').style.opacity=showProj?1:.35;$('rLegendG').style.opacity=showGeo?1:.35;
}
var svg=$('rsvg');
function local(e){var r=svg.getBoundingClientRect(),vb=svg.viewBox.baseVal;return [(e.clientX-r.left)*vb.width/r.width,(e.clientY-r.top)*vb.height/r.height]}
var drag=null;
['c0','h1','h2','c3'].forEach(function(k){
  var el=$('g'+k);el.style.touchAction='none';
  el.addEventListener('pointerdown',function(e){drag=k;el.setPointerCapture(e.pointerId);e.preventDefault()});
  el.addEventListener('pointermove',function(e){
    if(drag!==k)return;var q=local(e),u=(q[0]-OX)/S,v=(OY-q[1])/S;
    P[k]=[Math.min(W,Math.max(-W,u)),Math.min(H,Math.max(0,v))];
    render();
  });
  var end=function(){drag=null};el.addEventListener('pointerup',end);el.addEventListener('pointercancel',end);
});
$('inTheta').addEventListener('input',function(e){theta=parseFloat(e.target.value);render()});
$('inSteps').addEventListener('input',function(e){steps=parseInt(e.target.value,10);render()});
$('inProj').addEventListener('change',function(e){showProj=e.target.checked;render()});
$('inGeo').addEventListener('change',function(e){showGeo=e.target.checked;render()});
$('rReset').addEventListener('click',function(){reset();$('inTheta').value=theta;$('inSteps').value=steps;render()});
$('inTheta').value=theta;$('inSteps').value=steps;
// The texts of the figure.
['sheet','folded','hinge','legendRolled','legendProj','legendGeo','face1','face2'].forEach(function(k){var e=$('t_'+k);if(e)e.textContent=words[k]});
render();
})();
