/* ===== Data Behind Egypt: app.js ===== */
(function(){
    'use strict';
    var root=document.documentElement;
    var reduce=matchMedia('(prefers-reduced-motion: reduce)').matches;

    /* ---------- day / night ---------- */
    document.getElementById('theme').addEventListener('click',function(){
        var n=root.dataset.theme==='light'?'dark':'light';
        root.dataset.theme=n;
        try{localStorage.setItem('theme',n)}catch(e){}
    });

    /* ---------- reveal on scroll + counters ---------- */
    var io=new IntersectionObserver(function(es){
        es.forEach(function(e){
            if(!e.isIntersecting)return;
            var t=e.target;
            t.classList.add('in');
            t.querySelectorAll('[data-count]').forEach(function(el){
                var end=+el.dataset.count,t0=performance.now();
                (function f(n){
                    var p=Math.min((n-t0)/2000,1);
                    el.textContent=Math.floor(end*(1-Math.pow(1-p,4))).toLocaleString();
                    if(p<1)requestAnimationFrame(f);
                })(t0);
            });
            io.unobserve(t);
        });
    },{threshold:.12});
    document.querySelectorAll('.rv,.shot,.phone').forEach(function(el){io.observe(el)});

    /* ---------- nav scrollspy ---------- */
    var links=[].slice.call(document.querySelectorAll('nav a[href^="#"]'));
    var spy=new IntersectionObserver(function(es){
        es.forEach(function(e){
            if(e.isIntersecting)links.forEach(function(a){
                a.classList.toggle('active',a.getAttribute('href')==='#'+e.target.id);
            });
        });
    },{rootMargin:'-45% 0px -50% 0px'});
    document.querySelectorAll('header[id],section[id]').forEach(function(s){spy.observe(s)});

    /* ---------- 3D tilt + glow on images ---------- */
    document.querySelectorAll('.shot').forEach(function(s){
        var t=s.querySelector('.tilt'),g=s.querySelector('.gl');
        s.addEventListener('mousemove',function(e){
            var r=s.getBoundingClientRect(),x=(e.clientX-r.left)/r.width,y=(e.clientY-r.top)/r.height;
            t.style.transform='perspective(1200px) rotateY('+((x-.5)*7)+'deg) rotateX('+((.5-y)*7)+'deg) scale(1.01)';
            g.style.background='radial-gradient(520px circle at '+(x*100)+'% '+(y*100)+'%,rgba(255,240,200,.16),transparent 55%)';
        });
        s.addEventListener('mouseleave',function(){t.style.transform='';g.style.background='none'});
    });

    /* ---------- Tutankhamun parallax ---------- */
    var pharaoh=document.getElementById('pharaoh');
    addEventListener('mousemove',function(e){
        pharaoh.style.setProperty('--px',e.clientX/innerWidth-.5);
        pharaoh.style.setProperty('--py',e.clientY/innerHeight-.5);
    });

    /* ---------- Live dashboards / Screenshots switch ---------- */
    var tabLive=document.getElementById('tabLive'),tabImg=document.getElementById('tabImg');
    var paneLive=document.getElementById('paneLive'),paneImg=document.getElementById('paneImg');
    var liveBox=document.getElementById('liveWrap');
    var subTabs=[].slice.call(document.querySelectorAll('.sub-tab'));
    var boxes=[].slice.call(document.querySelectorAll('.livebox'));
    var curBox='boxEgypt';
    function okSrc(s){return !!s&&s.indexOf('YOUR_REPORT_KEY')===-1}
    function showBox(id){
        curBox=id;
        subTabs.forEach(function(b){b.classList.toggle('on',b.getAttribute('data-box')===id)});
        boxes.forEach(function(box){
            var on=box.id===id;
            box.style.display=on?'block':'none';
            if(!on)return;
            var f=box.querySelector('iframe'),msg=box.querySelector('.livemsg'),src=f.getAttribute('data-src')||'';
            if(!okSrc(src)){
                msg.textContent='This dashboard is not connected yet. Use the Screenshots tab.';
                box.classList.add('off');return;
            }
            if(!navigator.onLine){
                msg.textContent='No internet connection. Use the Screenshots tab.';
                box.classList.add('off');return;
            }
            box.classList.remove('off');
            if(!f.getAttribute('src'))f.setAttribute('src',src);
        });
    }
    function setMode(m){
        var live=m==='live';
        tabLive.classList.toggle('on',live);tabImg.classList.toggle('on',!live);
        paneLive.classList.toggle('on',live);paneImg.classList.toggle('on',!live);
        if(live)showBox(curBox);
    }
    tabLive.addEventListener('click',function(){setMode('live')});
    tabImg.addEventListener('click',function(){setMode('img')});
    subTabs.forEach(function(b){
        b.addEventListener('click',function(){showBox(b.getAttribute('data-box'))});
    });
    if(boxes.some(function(b){return okSrc(b.querySelector('iframe').getAttribute('data-src'))}))setMode('live');

    /* ======================= Bronze pyramids (canvas, no libraries) ======================= */
    var NOW=0;

    function makeTex(){
        var w=512,c=document.createElement('canvas');c.width=c.height=w;
        var x=c.getContext('2d');
        var g=x.createLinearGradient(0,0,w,w);
        g.addColorStop(0,'#f6d98a');g.addColorStop(.5,'#b98b2f');g.addColorStop(1,'#80601c');
        x.fillStyle=g;x.fillRect(0,0,w,w);
        for(var i=0;i<5000;i++){
            x.fillStyle=Math.random()<.5?'rgba(255,235,170,'+(Math.random()*.1)+')':'rgba(50,28,4,'+(Math.random()*.12)+')';
            x.fillRect(Math.random()*w,Math.random()*w,2,2);
        }
        x.lineCap=x.lineJoin='round';
        x.beginPath();x.moveTo(256,0);x.lineTo(0,512);x.lineTo(512,512);x.closePath();
        x.lineWidth=18;x.strokeStyle='rgba(40,22,0,.55)';x.stroke();

        function E(fn,a,b,s,lw){
            x.lineWidth=lw||3.4;
            x.strokeStyle=x.fillStyle='rgba(255,236,176,.55)';fn(a-1.6,b-1.6,s);
            x.strokeStyle=x.fillStyle='rgba(48,27,3,.88)';fn(a,b,s);
        }
        function ankh(a,b,s){x.beginPath();x.ellipse(a,b-s*.3,s*.2,s*.26,0,0,7);x.moveTo(a,b-s*.04);x.lineTo(a,b+s*.5);x.moveTo(a-s*.28,b+s*.12);x.lineTo(a+s*.28,b+s*.12);x.stroke()}
        function eye(a,b,s){x.beginPath();x.moveTo(a-s*.5,b);x.quadraticCurveTo(a,b-s*.45,a+s*.5,b);x.quadraticCurveTo(a,b+s*.35,a-s*.5,b);x.moveTo(a,b+s*.25);x.lineTo(a-s*.1,b+s*.5);x.stroke();x.beginPath();x.arc(a,b,s*.12,0,7);x.fill()}
        function wave(a,b,s){x.beginPath();for(var k=-1;k<=1;k++){x.moveTo(a-s*.5,b+k*s*.22);for(var j=1;j<=4;j++)x.lineTo(a-s*.5+j*s*.25,b+k*s*.22+(j%2?-1:1)*s*.1)}x.stroke()}
        function sun(a,b,s){x.beginPath();x.arc(a,b,s*.34,0,7);x.stroke();x.beginPath();x.arc(a,b,s*.08,0,7);x.fill()}
        function reed(a,b,s){x.beginPath();x.moveTo(a,b+s*.5);x.quadraticCurveTo(a-s*.32,b,a,b-s*.5);x.quadraticCurveTo(a+s*.32,b,a,b+s*.5);x.moveTo(a,b+s*.5);x.lineTo(a,b-s*.4);x.stroke()}
        function bird(a,b,s){x.beginPath();x.moveTo(a-s*.5,b+s*.15);x.quadraticCurveTo(a-s*.1,b-s*.4,a+s*.3,b-s*.1);x.lineTo(a+s*.5,b-s*.28);x.moveTo(a+s*.3,b-s*.1);x.quadraticCurveTo(a+s*.2,b+s*.3,a-s*.3,b+s*.28);x.moveTo(a-s*.05,b+s*.28);x.lineTo(a-s*.05,b+s*.5);x.moveTo(a-s*.2,b+s*.5);x.lineTo(a+s*.1,b+s*.5);x.stroke()}
        function bars(a,b,s){x.beginPath();for(var k=-1;k<=1;k++){x.moveTo(a+k*s*.22,b-s*.35);x.lineTo(a+k*s*.22,b+s*.35)}x.stroke()}
        function bowl(a,b,s){x.beginPath();x.arc(a,b-s*.1,s*.4,0,Math.PI);x.moveTo(a-s*.45,b-s*.1);x.lineTo(a+s*.45,b-s*.1);x.stroke()}
        function wing(a,b){
            [-1,1].forEach(function(sg){
                x.beginPath();x.moveTo(a+sg*14,b-12);x.quadraticCurveTo(a+sg*90,b-52,a+sg*150,b-8);
                for(var k=0;k<7;k++){x.moveTo(a+sg*14,b-4+k*5);x.quadraticCurveTo(a+sg*80,b-20+k*8,a+sg*(148-k*13),b+k*6.5)}
                x.stroke();
            });
            x.beginPath();x.arc(a,b-26,9,0,7);x.stroke();
            x.beginPath();x.moveTo(a,b-17);x.lineTo(a,b+34);x.moveTo(a-12,b+34);x.lineTo(a+12,b+34);x.moveTo(a-10,b);x.lineTo(a+10,b);x.stroke();
        }
        [[-1.6,'rgba(255,236,176,.55)'],[0,'rgba(48,27,3,.88)']].forEach(function(q){
            var o=q[0];
            x.beginPath();x.moveTo(256+o,40+o);x.lineTo(52+o,478+o);x.lineTo(460+o,478+o);x.closePath();
            x.lineWidth=4;x.strokeStyle=q[1];x.stroke();
            x.beginPath();x.moveTo(30+o,492+o);x.lineTo(482+o,492+o);x.lineWidth=3;x.stroke();
        });
        var G=[ankh,eye,wave,sun,reed,bird,bars,bowl],k2=0;
        for(var y=132;y<=372;y+=48){
            var hw=(y-40)/438*206-14,n=Math.max(1,Math.floor(hw*2/46));
            for(var i2=0;i2<n;i2++)E(G[(k2++*3+i2)%G.length],256+(i2-(n-1)/2)*46,y,28);
        }
        E(wing,256,432,1);
        return c;
    }
    function shrink(src,n){
        var c=document.createElement('canvas');c.width=c.height=n;
        var q=c.getContext('2d');q.imageSmoothingQuality='high';q.drawImage(src,0,0,n,n);
        return c;
    }
    var TB=makeTex(),TM=shrink(shrink(TB,384),256),TS=shrink(TM,128);

    var V=[[0,-1.1,0],[-1,.6,-1],[1,.6,-1],[1,.6,1],[-1,.6,1]];
    var F=[[0,1,2],[0,2,3],[0,3,4],[0,4,1],[1,2,3,4]];
    var L=(function(){var v=[-.4,-.55,-.75],l=Math.hypot(v[0],v[1],v[2]);return v.map(function(a){return a/l})})();

    function rot(p,a,b,c){
        var x=p[0],y=p[1],z=p[2],t;
        t=x*Math.cos(a)+z*Math.sin(a);z=-x*Math.sin(a)+z*Math.cos(a);x=t;
        t=y*Math.cos(b)-z*Math.sin(b);z=y*Math.sin(b)+z*Math.cos(b);y=t;
        t=x*Math.cos(c)-y*Math.sin(c);y=x*Math.sin(c)+y*Math.cos(c);x=t;
        return [x,y,z];
    }
    function pth(ctx,pts){
        ctx.beginPath();
        pts.forEach(function(p,i){i?ctx.lineTo(p[0],p[1]):ctx.moveTo(p[0],p[1])});
        ctx.closePath();
    }
    function sparkle(ctx,x,y,r,a){
        ctx.save();ctx.translate(x,y);ctx.fillStyle='rgba(255,248,214,'+a+')';
        [0,Math.PI/2].forEach(function(q){
            ctx.rotate(q);ctx.beginPath();
            ctx.moveTo(-r,0);ctx.quadraticCurveTo(0,0,0,-r*.16);
            ctx.quadraticCurveTo(0,0,r,0);ctx.quadraticCurveTo(0,0,0,r*.16);
            ctx.quadraticCurveTo(0,0,-r,0);ctx.fill();
        });
        ctx.restore();
    }

    /* solid, textured pyramid with gold capstone and star glint */
    function drawPyr(ctx,D,cx,cy,s,a,b,c,al,tint){
        var T=s>70?TB:s>28?TM:TS,w=T.width,h=T.height;
        var P=V.map(function(v){return rot(v,a,b,c)});
        var ctr=rot([0,-.25,0],a,b,c),faces=[];
        F.forEach(function(f){
            var A=P[f[0]],B=P[f[1]],C=P[f[2]];
            var nx=(B[1]-A[1])*(C[2]-A[2])-(B[2]-A[2])*(C[1]-A[1]),
                  ny=(B[2]-A[2])*(C[0]-A[0])-(B[0]-A[0])*(C[2]-A[2]),
                  nz=(B[0]-A[0])*(C[1]-A[1])-(B[1]-A[1])*(C[0]-A[0]);
                  var l=Math.hypot(nx,ny,nz)||1;nx/=l;ny/=l;nz/=l;
                  var mx=0,my=0,mz=0;
                  f.forEach(function(i){mx+=P[i][0];my+=P[i][1];mz+=P[i][2]});
                  mx/=f.length;my/=f.length;mz/=f.length;
                  if(nx*(mx-ctr[0])+ny*(my-ctr[1])+nz*(mz-ctr[2])<0){nx=-nx;ny=-ny;nz=-nz}
                  if(nz<-.001)faces.push({f:f,z:mz,nx:nx,ny:ny,nz:nz});
        });
        faces.sort(function(p,q){return q.z-p.z});
        ctx.globalAlpha=al;ctx.lineJoin='round';
        faces.forEach(function(o){
            var pts=o.f.map(function(i){return [cx+P[i][0]*s,cy+P[i][1]*s]});
            var br=.3+.7*Math.max(0,o.nx*L[0]+o.ny*L[1]+o.nz*L[2]);
            if(o.f.length===3){
                var p0=pts[0],p1=pts[1],p2=pts[2];
                var ax=(p2[0]-p1[0])/w,ay=(p2[1]-p1[1])/w;
                var bx=(ax*w/2-(p0[0]-p1[0]))/h,by=(ay*w/2-(p0[1]-p1[1]))/h;
                ctx.save();ctx.setTransform(D,0,0,D,0,0);pth(ctx,pts);ctx.clip();
                ctx.transform(ax,ay,bx,by,p1[0]-bx*h,p1[1]-by*h);ctx.drawImage(T,0,0);
                ctx.restore();
                if(s>14){
                    var q=.17,
                    t1=[p0[0]+(p1[0]-p0[0])*q,p0[1]+(p1[1]-p0[1])*q],
                      t2=[p0[0]+(p2[0]-p0[0])*q,p0[1]+(p2[1]-p0[1])*q];
                      var gg=ctx.createLinearGradient(p0[0],p0[1],(t1[0]+t2[0])/2,(t1[1]+t2[1])/2);
                      gg.addColorStop(0,'rgba(255,250,215,.97)');gg.addColorStop(1,'rgba(245,190,60,.9)');
                      pth(ctx,[p0,t1,t2]);ctx.fillStyle=gg;ctx.fill();
                }
            }else{
                pth(ctx,pts);ctx.fillStyle='#6b4c12';ctx.fill();
            }
            pth(ctx,pts);
            ctx.fillStyle='rgba(0,0,0,'+((1-br)*.8)+')';ctx.fill();
            if(br>.8){ctx.fillStyle='rgba(255,226,150,'+((br-.8)*.6)+')';ctx.fill()}
            if(tint){ctx.fillStyle=tint;ctx.fill()}
            ctx.strokeStyle='rgba(50,28,2,.9)';ctx.lineWidth=Math.max(.6,s*.012);ctx.stroke();
            if(o.f.length===3&&s>20){ /* lit edges */
                ctx.strokeStyle='rgba(255,232,170,'+(.12+.3*br)+')';ctx.lineWidth=Math.max(.6,s*.01);
                ctx.beginPath();ctx.moveTo(pts[1][0],pts[1][1]);ctx.lineTo(pts[0][0],pts[0][1]);ctx.lineTo(pts[2][0],pts[2][1]);ctx.stroke();
            }
        });
        if(s>20&&faces.length){
            var ax2=cx+P[0][0]*s,ay2=cy+P[0][1]*s;
            var pulse=.55+.45*Math.sin(NOW*2.2+s);
            sparkle(ctx,ax2,ay2,s*.34*(.7+.3*pulse),al*pulse);
        }
        ctx.globalAlpha=1;
    }
    function ringDraw(ctx,cx,cy,s,r,a,b,c,col,al){
        var pts=[];
        for(var k=0;k<=80;k++){var t=k/80*Math.PI*2;pts.push(rot([Math.cos(t)*r,0,Math.sin(t)*r],a,b,c))}
        ctx.lineWidth=1.3;
        for(var i=0;i<80;i++){
            var p=pts[i],q=pts[i+1],d=1-(p[2]+r)/(2*r);
            ctx.strokeStyle='rgba('+col+','+(al*(.08+.7*d))+')';
            ctx.beginPath();ctx.moveTo(cx+p[0]*s,cy+p[1]*s);ctx.lineTo(cx+q[0]*s,cy+q[1]*s);ctx.stroke();
        }
    }

    /* ---------- background scene ---------- */
    var cv=document.getElementById('bg'),ctx=cv.getContext('2d');
    var W,H,D,sy=scrollY,tx=0,ty=0,stx=0,sty=0,acc=0,acc2=0,sacc=0,sacc2=0,lmx=null,lmy=null;
    function size(){
        D=Math.min(devicePixelRatio||1,2);W=innerWidth;H=innerHeight;
        cv.width=W*D;cv.height=H*D;ctx.setTransform(D,0,0,D,0,0);
    }
    size();
    addEventListener('resize',size);
    addEventListener('scroll',function(){sy=scrollY},{passive:true});
    addEventListener('mousemove',function(e){
        tx=e.clientX/W-.5;ty=e.clientY/H-.5;
        if(lmx!==null){acc+=(e.clientX-lmx)*.006;acc2+=(e.clientY-lmy)*.004}
        lmx=e.clientX;lmy=e.clientY;
    });

    var N=innerWidth<700?8:16;
    var fl=[];
    for(var i=0;i<N;i++){
        var z=Math.random();
        fl.push({
            x:Math.random()*W,y:Math.random()*H,z:z,
                gx:Math.random()*W,gy:Math.random()*H,
                next:performance.now()+2000+Math.random()*5000,
                ease:.012,sp:0,
                a:Math.random()*6,b:Math.random()*6,c:(Math.random()-.5)*.6,
                va:(Math.random()-.5)*.006,vb:(Math.random()-.5)*.004,
                s:(16+Math.random()*34)*(.5+z*.9)
        });
    }
    function relocate(p,fast){
        p.gx=Math.random()*W;p.gy=Math.random()*H;
        p.next=performance.now()+(fast?7000:4000)+Math.random()*5000;
        if(fast){p.ease=.07;p.sp=(Math.random()-.5)*.3}
    }
    /* click on empty space: scatter pyramids to new places */
    addEventListener('click',function(e){
        if(reduce)return;
        if(e.target.closest&&e.target.closest('a,button,img,iframe,#lb'))return;
        fl.forEach(function(p){relocate(p,true)});
    });

    function frame(ms){
        ctx.clearRect(0,0,W,H);
        NOW=ms*.001;
        stx+=(tx-stx)*.05;sty+=(ty-sty)*.05;
        sacc+=(acc-sacc)*.07;sacc2+=(acc2-sacc2)*.07;
        var k=reduce?0:1,t=NOW,wide=W>900,now=performance.now();

        fl.forEach(function(p){
            if(k){
                if(now>p.next)relocate(p,false);
                p.x+=(p.gx-p.x)*p.ease;p.y+=(p.gy-p.y)*p.ease;
                p.ease+=(.012-p.ease)*.01;
                p.a+=p.va+p.sp;p.b+=p.vb;p.sp*=.97;
            }
            var wx=W+240,wy=H+240;
            var X=((p.x-stx*50*(p.z+.3))%wx+wx)%wx-120;
            var Y=(((p.y-sy*(.08+p.z*.3)-sty*50*(p.z+.3))%wy)+wy)%wy-120+Math.sin(t*.4+p.c*5)*10*k;
            drawPyr(ctx,D,X,Y,p.s,p.a+sacc*(.6+p.z)+stx*1.2,p.b+sacc2*(.4+p.z)+sty*.8,p.c,.3+.55*p.z);
        });

        /* hero pyramid */
        var hf=Math.max(0,1-sy/(H*.9));
        if(hf>.01){
            var hs=Math.min(W,H)*(wide?.25:.19),
 hx=wide?W*.75:W*.5,
 hy=(wide?H*.5:H*.24)-sy*.45+Math.sin(t*.8)*hs*.05*k;
 var g=ctx.createRadialGradient(hx,hy,0,hx,hy,hs*3.2);
 g.addColorStop(0,'rgba(245,184,46,'+(.2*hf)+')');g.addColorStop(1,'rgba(245,184,46,0)');
 ctx.fillStyle=g;ctx.fillRect(hx-hs*3.2,hy-hs*3.2,hs*6.4,hs*6.4);
 var ya=t*.22*k+sacc+stx*1.4,pb=.38+sty*.7+sacc2*.5;
 var orb=[0,1,2].map(function(i){
     var ang=t*.6*k+i*2.094,p=rot([Math.cos(ang)*2.5,0,Math.sin(ang)*2.5],0,.55,0);
     return {x:p[0],y:p[1],z:p[2],i:i};
 });
 ringDraw(ctx,hx,hy,hs,2.5,0,.55,0,'20,163,166',hf);
 ringDraw(ctx,hx,hy,hs,3.1,0,-.35+Math.sin(t*.3)*.1*k,.5,'245,184,46',hf*.7);
 var tint='rgba(20,163,166,.28)';
 orb.filter(function(o){return o.z>0}).forEach(function(o){
     drawPyr(ctx,D,hx+o.x*hs,hy+o.y*hs,hs*.17,t*k+o.i+sacc,t*.7*k+sacc2,0,hf,tint);
 });
 drawPyr(ctx,D,hx,hy,hs,ya,pb,Math.sin(t*.4)*.05*k,hf);
 orb.filter(function(o){return o.z<=0}).forEach(function(o){
     drawPyr(ctx,D,hx+o.x*hs,hy+o.y*hs,hs*.17,t*k+o.i+sacc,t*.7*k+sacc2,0,hf,tint);
 });
        }
        requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);

    /* ---------- pyramid mouse cursor (mouse devices only) ---------- */
    if(matchMedia('(pointer:fine)').matches&&!reduce){
        var cc=document.getElementById('cur'),dot=document.getElementById('dot'),cx=cc.getContext('2d');
        var S=84;cc.width=cc.height=S*D;cx.setTransform(D,0,0,D,0,0);
        var px=-200,py=-200,qx=-200,qy=-200,big=1,bigT=1,spin=0,vel=0,shown=false;
        root.classList.add('cur');
        addEventListener('mousemove',function(e){
            px=e.clientX;py=e.clientY;
            dot.style.transform='translate('+(px-3)+'px,'+(py-3)+'px)';
            if(!shown){shown=true;qx=px;qy=py;cc.style.opacity=1;dot.style.opacity=1}
            var el=e.target.closest&&e.target.closest('a,button,img,.btn,.cell,.step,.mem');
            bigT=el?1.4:1;
        });
        document.addEventListener('mouseleave',function(){cc.style.opacity=0;dot.style.opacity=0;shown=false});
        /* inside the Power BI iframes the normal cursor is used */
        liveBox.addEventListener('mouseenter',function(){root.classList.remove('cur');cc.style.opacity=0;dot.style.opacity=0});
        liveBox.addEventListener('mouseleave',function(){root.classList.add('cur');if(shown){cc.style.opacity=1;dot.style.opacity=1}});
        (function cur(ms){
            var dx=px-qx,dy=py-qy;
            qx+=dx*.18;qy+=dy*.18;big+=(bigT-big)*.12;
            vel+=(Math.hypot(dx,dy)*.01-vel)*.1;
            spin+=.025+vel;
            cc.style.transform='translate('+(qx-S/2)+'px,'+(qy-S/2)+'px)';
            cx.clearRect(0,0,S,S);
            drawPyr(cx,D,S/2,S/2+4,20*big,spin,.4+Math.sin(ms*.002)*.08,0,1);
            requestAnimationFrame(cur);
        })(0);
    }

    /* ---------- lightbox: Esc to close ---------- */
    addEventListener('keydown',function(e){
        if(e.key==='Escape')document.getElementById('lb').classList.remove('on');
    });
})();
// END OF app.js
