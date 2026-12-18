/* The interactive figure of docs/CURVES_IN_MESH.md: a point of a triangle as a
   weighted average of its corners, seen as areas or as vectors. Plain script,
   no dependency; the words come from the figure's data-words. */
(function(){
var root=document.getElementById('demo'),words=JSON.parse(root.getAttribute('data-words')),svg=document.getElementById('bary'),$=function(i){return document.getElementById(i)};
var NAMES=['A','B','C'],START=[[100,360],[420,360],[260,40]],W0=[.25,.5,.25];
var V=START.map(function(v){return v.slice()}),w=W0.slice(),vec=true;
var U=40; // pixels per unit
function P(){return [0,1].map(function(k){return w[0]*V[0][k]+w[1]*V[1][k]+w[2]*V[2][k]})}
function area(a,b,c){return Math.abs((b[0]-a[0])*(c[1]-a[1])-(c[0]-a[0])*(b[1]-a[1]))/2}
function pts(l){return l.map(function(q){return q[0].toFixed(1)+','+q[1].toFixed(1)}).join(' ')}
function u(q){return '('+((q[0]-100)/U).toFixed(1)+','+((360-q[1])/U).toFixed(1)+')'}
function u2(v){return '('+(v[0]/U).toFixed(1)+','+(-v[1]/U).toFixed(1)+')'}
function f(x){return x.toFixed(2)}
// The same computation in mathematical notation (MathML), shown by default beside the code notation.
function mi(x){return '<mi>'+x+'</mi>'}
function mn(x){return '<mn>'+x+'</mn>'}
function mo(x){return '<mo>'+x+'</mo>'}
function ws(n){return '<msub><mi>w</mi><mi>'+n+'</mi></msub>'}
function arrow(a){return '<mover><mrow><mi>'+a+'</mi></mrow><mo>→</mo></mover>'}
function pair(t){var m=t.match(/\((.*),(.*)\)/);return '<mo stretchy="false">(</mo>'+mn(m[1])+mo(',')+mn(m[2])+'<mo stretchy="false">)</mo>'}
function txt(t){return '<mtext>'+t.replace(/&/g,'&amp;').replace(/</g,'&lt;')+'</mtext>'}
function rows(l){return l.map(function(r){return '<div style="margin:4px 0"><math>'+r+'</math></div>'}).join('')}
function render(){
  var p=P(),A=V[0],B=V[1],C=V[2];
  $('tA').setAttribute('points',pts([p,B,C]));$('tB').setAttribute('points',pts([p,C,A]));$('tC').setAttribute('points',pts([p,A,B]));
  $('tri').setAttribute('points',pts(V));
  $('spokes').setAttribute('d','M'+p+'L'+A+'M'+p+'L'+B+'M'+p+'L'+C);
  var opp=[[p,B,C],[p,C,A],[p,A,B]],tot=area(A,B,C)/(U*U);
  var cx=(A[0]+B[0]+C[0])/3,cy=(A[1]+B[1]+C[1])/3;
  for(var i=0;i<3;i++){
    var t=opp[i],g=[(t[0][0]+t[1][0]+t[2][0])/3,(t[0][1]+t[1][1]+t[2][1])/3];
    var a=$('a'+NAMES[i]);a.setAttribute('x',g[0]);a.setAttribute('y',g[1]+4);
    a.textContent=(area(t[0],t[1],t[2])/(U*U)).toFixed(1);
    $('v'+NAMES[i]).setAttribute('transform','translate('+V[i]+')');
    var dx=V[i][0]-cx,dy=V[i][1]-cy,d=Math.hypot(dx,dy)||1;
    var lx=V[i][0]+dx/d*46,ly=V[i][1]+dy/d*46;
    var l=$('l'+NAMES[i]);l.setAttribute('x',lx);l.setAttribute('y',ly-4);l.textContent=NAMES[i]+' '+u(V[i]);
    var m=$('w'+NAMES[i]);m.setAttribute('x',lx);m.setAttribute('y',ly+15);m.textContent='w'+NAMES[i]+' = '+f(w[i]);
    $('s'+NAMES[i]).value=w[i];$('n'+NAMES[i]).textContent=f(w[i]);
  }
  $('pp').setAttribute('transform','translate('+p+')');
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
  var show=function(ids,on){ids.forEach(function(i){$(i).style.display=on?'':'none'})};
  show(['tA','tB','tC','spokes','aA','aB','aC'],!vec);show(['vec'],vec);
  var q=[p[0],p[1]];
  var st=words.stored+': u = wB = '+f(w[1])+', v = wC = '+f(w[2])+'   (wA = 1 - u - v = '+f(1-w[1]-w[2])+')';
  var stored=txt(words.stored+' :')+'<mspace width="0.5em"/>'+'<mi>u</mi>'+mo('=')+ws('B')+mo('=')+mn(f(w[1]))+mo(',')+'<mspace width="1em"/><mi>v</mi>'+mo('=')+ws('C')+mo('=')+mn(f(w[2]));
  var rest=ws('A')+mo('=')+mn(1)+mo('−')+ws('B')+mo('−')+ws('C')+mo('=')+mn(f(1-w[1]-w[2]));
  var corners='A = '+u(A)+', B = '+u(B)+', C = '+u(C)+'\n';
  var cornersMath=mi('A')+mo('=')+pair(u(A))+mo(',')+'<mspace width="1em"/>'+mi('B')+mo('=')+pair(u(B))+mo(',')+'<mspace width="1em"/>'+mi('C')+mo('=')+pair(u(C));
  // The code notation: the same computation as a short Python program, its values in comments.
  function arr(q){return '['+((q[0]-100)/U).toFixed(1)+', '+((360-q[1])/U).toFixed(1)+']'}
  function arr2(v){return '['+(v[0]/U).toFixed(1)+', '+(-v[1]/U).toFixed(1)+']'}
  function program(lines){var width=Math.max.apply(null,lines.filter(function(l){return l[2]}).map(function(l){return l[0].length}))+2;
    return lines.map(function(l){return l[2]?(l[0]+' '.repeat(Math.max(1,width-l[0].length))+l[2]):l[0]}).join('\n')}
  var head=[['A = np.array('+arr(A)+')'],['B = np.array('+arr(B)+')'],['C = np.array('+arr(C)+')'],
    ['u, v = '+f(w[1])+', '+f(w[2]),null,'# wB, wC ('+words.stored+')'],['']];
  if(vec){
    var AB=[B[0]-A[0],B[1]-A[1]],AC=[C[0]-A[0],C[1]-A[1]];
    $('calc').textContent=program(head.concat([
      ['AB = B - A',null,'# '+arr2(AB)],['AC = C - A',null,'# '+arr2(AC)],
      ['P = A + u * AB + v * AC',null,'# '+arr(p)],
      [''],
      ['# '+words.same],
      ['wA = 1 - u - v',null,'# '+f(1-w[1]-w[2])],
      ['P = wA * A + u * B + v * C',null,'# '+arr(p)]]));
    $('calcMath').innerHTML=rows([cornersMath,
      arrow('AB')+mo('=')+mi('B')+mo('−')+mi('A')+mo('=')+pair(u2(AB))+'<mspace width="2em"/>'+arrow('AC')+mo('=')+mi('C')+mo('−')+mi('A')+mo('=')+pair(u2(AC)),
      mi('P')+mo('=')+mi('A')+mo('+')+ws('B')+arrow('AB')+mo('+')+ws('C')+arrow('AC')+'</math></div><div style="margin:4px 0 4px 1.2em"><math>'+mo('=')+pair(u(A))+mo('+')+mn(f(w[1]))+pair(u2(AB))+mo('+')+mn(f(w[2]))+pair(u2(AC))+mo('=')+pair(u(p)),
      mi('P')+mo('=')+ws('A')+mi('A')+mo('+')+ws('B')+mi('B')+mo('+')+ws('C')+mi('C')+'<mspace width="1em"/>'+txt(words.with)+'<mspace width="0.5em"/>'+rest,
      stored]);
  }else{
    var ar=[0,1,2].map(function(i){return (area(opp[i][0],opp[i][1],opp[i][2])/(U*U)).toFixed(1)});
    $('calc').textContent=program([['A = np.array('+arr(A)+')'],['B = np.array('+arr(B)+')'],['C = np.array('+arr(C)+')'],[''],
      ['# '+words.areas.replace(/\s*:$/,'')],['area_A, area_B, area_C = '+ar.join(', ')],['total = area_A + area_B + area_C',null,'# '+tot.toFixed(1)],
      ['wA, wB, wC = area_A / total, area_B / total, area_C / total',null,'# '+[f(w[0]),f(w[1]),f(w[2])].join(', ')],
      ['P = wA * A + wB * B + wC * C',null,'# '+arr(p)],
      ['u, v = wB, wC',null,'# '+words.stored]]);
    $('calcMath').innerHTML=rows([cornersMath,
      txt(words.areas)+'<mspace width="0.5em"/>'+['A','B','C'].map(function(n,i){return mn((area(opp[i][0],opp[i][1],opp[i][2])/(U*U)).toFixed(1))}).join(mo(','))+'<mspace width="1em"/>'+txt('('+words.total+' '+tot.toFixed(1)+')'),
      mi('P')+mo('=')+mn(f(w[0]))+mi('A')+mo('+')+mn(f(w[1]))+mi('B')+mo('+')+mn(f(w[2]))+mi('C')+mo('=')+pair(u(p)),
      stored]);
  }
}
function setWeight(i,val){
  val=Math.min(1,Math.max(0,val));var rest=1-val,s=1-w[i],o=[0,1,2].filter(function(k){return k!==i});
  if(s>1e-9){o.forEach(function(k){w[k]=w[k]/s*rest})}else{o.forEach(function(k){w[k]=rest/2})}
  w[i]=val;
}
['A','B','C'].forEach(function(n,i){$('s'+n).addEventListener('input',function(e){setWeight(i,parseFloat(e.target.value));render()})});
function local(e){var r=svg.getBoundingClientRect();return [(e.clientX-r.left)*520/r.width,(e.clientY-r.top)*450/r.height-30]}
function bary(q){
  var A=V[0],B=V[1],C=V[2],d=(B[1]-C[1])*(A[0]-C[0])+(C[0]-B[0])*(A[1]-C[1]);
  if(Math.abs(d)<1e-9)return null;
  var a=((B[1]-C[1])*(q[0]-C[0])+(C[0]-B[0])*(q[1]-C[1]))/d,b=((C[1]-A[1])*(q[0]-C[0])+(A[0]-C[0])*(q[1]-C[1]))/d;
  var r=[a,b,1-a-b].map(function(x){return Math.max(0,x)}),s=r[0]+r[1]+r[2]||1;
  return r.map(function(x){return x/s});
}
var drag=null;
function mode(on){vec=on;$('mAreas').setAttribute('aria-pressed',!on);$('mVec').setAttribute('aria-pressed',on);$('mAreas').style.fontWeight=on?'400':'700';$('mVec').style.fontWeight=on?'700':'400';render()}
$('mAreas').addEventListener('click',function(){mode(false)});$('mVec').addEventListener('click',function(){mode(true)});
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
$('mVec').style.fontWeight='700';
$('reset').addEventListener('click',function(){V=START.map(function(v){return v.slice()});w=W0.slice();render()});
render();
})();
