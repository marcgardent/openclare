/* The interactive figure of docs/GEODESICS.md: a vertex of a mesh, cut open and
   laid flat. The angles of the faces around it add up to a total (less than a
   turn on a sphere, more on a saddle). Two points A and B sit on either side
   of it; between them there are two ways round the vertex, each unfolded as a
   wedge of the plane. A way is a straight line (a geodesic) while its wedge is
   less than a half turn; past it the straight line leaves the sheet and the
   shortest path bends at the vertex. Plain script, no dependency; the words
   come from the figure's data-words. */
(function(){
var root=document.getElementById('geo'),words=JSON.parse(root.getAttribute('data-words')),$=function(i){return document.getElementById(i)};
var RA=1,RB=1.2,S=90,CX=150,CY=130,R=120;
var total=300,phi=120;
function f(x,n){return x.toFixed(n==null?2:n)}
function rad(d){return d*Math.PI/180}
function at(r,a){return [CX+r*S*Math.cos(a),CY-r*S*Math.sin(a)]}
function wedge(a){
  var e=Math.min(a,359.5),end=[CX+R*Math.cos(rad(e)),CY-R*Math.sin(rad(e))];
  return 'M'+CX+','+CY+'L'+(CX+R)+','+CY+'A'+R+','+R+' 0 '+(e>180?1:0)+' 0 '+end[0].toFixed(1)+','+end[1].toFixed(1)+'Z';
}
function way(id,a){
  var A=at(RA,0),B=at(RB,rad(a)),V=[CX,CY];
  var straight=Math.sqrt(RA*RA+RB*RB-2*RA*RB*Math.cos(rad(a)));
  var ok=a<180,len=ok?straight:RA+RB;
  $(id+'W').setAttribute('d',wedge(a));
  $(id+'A').setAttribute('transform','translate('+A+')');
  $(id+'B').setAttribute('transform','translate('+B+')');
  $(id+'Path').setAttribute('points',ok?A+' '+B:A+' '+V+' '+B);
  var d=$(id+'Off');
  if(!ok&&a<360){d.setAttribute('points',A+' '+B);d.style.display=''}else d.style.display='none';
  $(id+'Ang').textContent=Math.round(a)+'°';
  var m=at(0.42,rad(Math.min(a,359))/2);$(id+'Ang').setAttribute('x',m[0].toFixed(1));$(id+'Ang').setAttribute('y',m[1].toFixed(1));
  return {len:len,ok:ok};
}
function render(){
  var a1=phi,a2=total-phi,w1=way('p',a1),w2=way('q',a2);
  var t=words.side+' 1: '+words.angle+' '+Math.round(a1)+'°, '+(w1.ok?words.straight:words.bent)+', '+words.length+' '+f(w1.len)+'\n'
       +words.side+' 2: '+words.angle+' '+Math.round(a2)+'°, '+(w2.ok?words.straight:words.bent)+', '+words.length+' '+f(w2.len)+'\n';
  var n=(w1.ok?1:0)+(w2.ok?1:0);
  t+=words.geodesics+': '+n;
  if(n===2&&Math.abs(w1.len-w2.len)>1e-9)t+='  ('+words.longer+')';
  if(n===0)t+='  ('+words.none+')';
  t+='\n'+words.total+': '+Math.round(total)+'°  '+(total<360?words.sphere:total>360?words.saddle:words.flat);
  $('gOut').textContent=t;
  $('gTotal').textContent=Math.round(total)+'°';$('gPhi').textContent=Math.round(phi)+'°';
  $('inPhi').min=20;$('inPhi').max=total-20;
  $('pShort').style.opacity=w1.len<=w2.len?1:.35;$('qShort').style.opacity=w2.len<w1.len?1:.35;
}
$('inTotal').addEventListener('input',function(e){total=parseFloat(e.target.value);phi=Math.min(phi,total-20);$('inPhi').value=phi;render()});
$('inPhi').addEventListener('input',function(e){phi=parseFloat(e.target.value);render()});
$('gReset').addEventListener('click',function(){total=300;phi=120;$('inTotal').value=total;$('inPhi').value=phi;render()});
['side1','side2'].forEach(function(k){var e=$('t_'+k);if(e)e.textContent=words[k]});
$('inTotal').value=total;$('inPhi').value=phi;
render();
})();
